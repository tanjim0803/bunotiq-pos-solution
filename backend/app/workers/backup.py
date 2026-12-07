"""The scheduled backup job.

```
python -m app.cli backup
python -m app.cli backup --verify-only
```

**The job runs from cron, not from the request path.** A single shop
computer runs it nightly; the API request path never carries a scheduler
(DEC-3).

What one run does, in order:

1. **Dump the database.** `pg_dump` in custom format (`-Fc`), so the
   dump is compressed, restorable selectively, and restorable in
   parallel. The dump is taken **of the live database** — there is no
   downtime and no lock, because `pg_dump` reads a consistent snapshot.
2. **Collect the attachments.** The database and the filesystem are two
   separate things to back up: the rows reference the bytes, and
   neither is useful without the other (spec §14).
3. **Seal it.** The tar is encrypted with `BACKUP_ENCRYPTION_KEY` before
   it is written to disk. An unencrypted archive of patient records is
   not an acceptable resting place.
4. **Write the generation** to `BACKUP_ROOT`.
5. **Prune.** Generations beyond the retention policy are removed.
6. **Copy off-site**, if a destination is configured.

**The job is idempotent and safe to re-run.** A generation that already
exists is not overwritten — the run refuses and names the file, because
overwriting a good generation with a partial one is how a shop ends up
with no backup at all.

`--verify-only` opens the newest generation and checks it against its
own manifest. That is the cheap daily check — it proves the key still
opens the archive — and it is what runs after a restore drill.
"""

import asyncio
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from app.config import backup_settings, db_settings
from app.services import backup_service

#: The name of the PostgreSQL client binaries. They are found on `PATH`,
#: which is how they are present inside the `api` image (the
#: `postgresql-client` package) and on a developer machine.
PG_DUMP = "pg_dump"
PG_RESTORE = "pg_restore"


def _environment() -> dict[str, str]:
    """The environment for a `pg_dump` child process.

    The password goes in `PGPASSWORD` rather than on the command line,
    because a command line is visible in the process list to every user
    on the machine.
    """
    environment = dict(os.environ)
    environment["PGPASSWORD"] = db_settings.DATABASE_PASSWORD.get_secret_value()
    environment["PGHOST"] = db_settings.DATABASE_HOST
    environment["PGPORT"] = str(db_settings.DATABASE_PORT)
    environment["PGUSER"] = db_settings.DATABASE_USER
    # The dump's timestamps are UTC, so a generation taken in one
    # timezone restores identically in another.
    environment["TZ"] = "UTC"
    environment["PGTZ"] = "UTC"
    return environment


async def _dump_database() -> bytes:
    """Take the dump, and return it as bytes.

    `pg_dump` writes to stdout, so the dump never touches the disk as a
    plaintext file — not even briefly.
    """
    command = [
        PG_DUMP,
        "--format=custom",
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "--dbname",
        db_settings.DATABASE_NAME,
    ]

    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_environment(),
        )
    except FileNotFoundError as exc:
        raise backup_service.BackupError(
            f"{PG_DUMP} was not found on PATH. The PostgreSQL client tools are "
            "needed to take a backup."
        ) from exc

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()
        raise backup_service.BackupError(f"{PG_DUMP} failed: {detail}")

    if not stdout:
        raise backup_service.BackupError(
            f"{PG_DUMP} produced an empty dump. The backup was not written."
        )

    return stdout


async def _schema_version() -> str:
    """The Alembic revision of the live schema.

    Recorded in the manifest, so a restore can tell whether the dump
    matches the migration chain it is being restored into.
    """
    from sqlalchemy import text

    from app.database.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT version_num FROM alembic_version"))
        row = result.scalar_one_or_none()
    return row or ""


async def _row_counts() -> dict[str, int]:
    """The row counts of the tables a restore check looks at.

    These are the tables whose contents a restore must reproduce. They
    are recorded so that a drill can compare the restored database with
    the manifest rather than merely asserting that the restore exited
    zero.

    The counts are built with SQLAlchemy's own `func.count` over the
    mapped tables, so no table name is ever interpolated into SQL.
    """
    from sqlalchemy import func, select

    from app.database.session import AsyncSessionLocal

    counts: dict[str, int] = {}
    async with AsyncSessionLocal() as session:
        for name, model in backup_service._checked_models().items():
            result = await session.execute(select(func.count()).select_from(model))
            counts[name] = int(result.scalar_one())

    return counts


async def take_backup(
    *,
    root: Path | None = None,
    offsite_root: Path | None = None,
    now: datetime | None = None,
) -> backup_service.BackupGeneration:
    """Take one backup generation.

    The generation is written and sealed in one step: the plaintext tar
    exists only in memory, so there is never a window in which an
    unencrypted archive sits on the disk.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)
    base.mkdir(parents=True, exist_ok=True)

    moment = now or datetime.now(UTC)
    target = backup_service.generation_path(base, moment=moment)

    if target.exists():
        raise backup_service.BackupError(
            f"{target.name} already exists. Refusing to overwrite a generation."
        )

    print("Dumping the database…")
    dump = await _dump_database()

    media_root = Path(backup_settings.BACKUP_MEDIA_ROOT)
    media_digest, media_count = backup_service.media_tree_digest(media_root)

    manifest = backup_service.BackupManifest(
        created_at=moment.astimezone(UTC).isoformat(),
        schema_version=await _schema_version(),
        database_sha256=backup_service.sha256_hex(dump),
        database_bytes=len(dump),
        media_file_count=media_count,
        media_sha256=media_digest,
        row_counts=await _row_counts(),
    )

    print("Sealing the generation…")
    archive = backup_service.build_archive(
        database_dump=dump,
        manifest=manifest,
        media_root=media_root if await asyncio.to_thread(media_root.exists) else None,
    )
    sealed = backup_service.seal(archive)

    # Written to a temporary name and renamed into place, so an
    # interrupted write never leaves a truncated file that looks like a
    # valid generation.
    temporary = target.with_suffix(target.suffix + ".partial")
    try:
        temporary.write_bytes(sealed)
        # The generation is chmod'ed to 0600 before it is renamed into
        # place. `write_bytes` creates the file with the umask's default
        # — usually 0644, which is world-readable on a shop computer
        # that may have more than one pair of hands on it.
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise

    generation = backup_service.BackupGeneration(path=target, manifest=manifest)

    print(f"Backup written: {target}")
    print(
        f"  {manifest.database_bytes:,} bytes of database, "
        f"{manifest.media_file_count} attachment file(s), "
        f"schema {manifest.schema_version or 'unknown'}"
    )

    removed = backup_service.prune_generations(base, now=moment)
    for path in removed:
        print(f"  pruned {path.name}")

    destination = offsite_root
    if destination is None and backup_settings.BACKUP_OFFSITE_ROOT:
        destination = Path(backup_settings.BACKUP_OFFSITE_ROOT)

    if destination is not None:
        copied = backup_service.copy_offsite(generation, destination)
        if copied is not None:
            print(f"  copied off-site to {copied}")
    else:
        print(
            "  WARNING: no off-site destination is configured "
            "(BACKUP_OFFSITE_ROOT). A backup that only exists on this "
            "machine is not a backup against the loss of this machine."
        )

    return generation


async def verify_newest(
    root: Path | None = None,
) -> tuple[bool, list[str]]:
    """Open the newest generation and check it against its manifest."""
    base = root or Path(backup_settings.BACKUP_ROOT)
    generations = backup_service.list_generations(base)

    if not generations:
        return False, ["there are no generations to verify"]

    newest = generations[-1]
    ok, problems = backup_service.verify_generation(newest)

    if ok:
        print(f"Generation {newest.path.name} verified.")
    for problem in problems:
        print(f"  problem: {problem}")

    return ok, problems


def _free_space(path: Path) -> int:
    """The free bytes on the filesystem holding `path`."""
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return 0
    return usage.free


async def main() -> int:
    """The entry point.

    Returns `0` when a generation was taken and written, `1` otherwise.
    """
    try:
        await take_backup()
    except backup_service.BackupError as exc:
        print(f"error: {exc}")
        return 1
    except Exception as exc:
        print(f"error: the backup failed unexpectedly: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
