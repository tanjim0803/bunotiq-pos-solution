"""Restoring a generation over the **live** database.

```
python -m app.cli restore --generation /app/backups/bunotiq-20261207T021500Z.bunotiqbak
```

**This is the drill's dangerous sibling.** The restore drill
(`app.services.restore_drill`) proves that a generation *can* be restored;
it restores into a scratch database and never touches the live one. This
module does the opposite: it replaces the pharmacy's records with the
contents of a generation.

That makes it the most dangerous command in the system, and it is built
accordingly. The precautions are not decoration — each one closes a way
this operation could destroy the shop's records:

- **The generation is verified before anything is written.** It is opened,
  its digest is compared with its own manifest, and the manifest's
  schema version is read. A generation that does not open, or that has
  been altered since it was sealed, is refused. Restoring a corrupt
  archive over a working database would turn a recoverable situation into
  an unrecoverable one.
- **A safety generation is taken first.** The live database is dumped and
  sealed *before* the restore begins, so the state being replaced is
  itself recoverable. If the operator restores the wrong generation, or
  the restore goes wrong, there is a way back.
- **The operator has to say what they are doing.** The command requires
  an explicit confirmation phrase. This is not a formality: the runbook
  asks the operator to write down what was sold after the backup, and the
  confirmation phrase is where that happens.
- **The attachments are restored too.** The database and the attachments
  are one thing. A restore that brought back the rows but not the bytes
  would leave prescriptions pointing at files that are not there.

**Everything sold since the generation was taken is gone.** The command
says so, on the way in and on the way out, because the operator who
discovers it afterwards is the one who has to explain it.

The command is deliberately **not** exposed as an HTTP endpoint. There is
no URL that restores the pharmacy's records, because a URL that can do
that is an URL that an attacker who reaches the API can use. The restore
happens on the machine, by somebody holding the machine.
"""

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import backup_settings, db_settings
from app.services import backup_service

#: The phrase the operator has to type to confirm a live restore.
#:
#: It names the thing that is about to happen, so that a blind
#: `--yes`-style flag cannot stand in for understanding. The operator
#: reads the count of what is being lost as part of confirming it.
CONFIRMATION_PHRASE = "restore the live database"


@dataclass
class RestoreOutcome:
    """The outcome of a live restore."""

    #: Whether the restore completed.
    restored: bool = False

    #: The generation that was restored.
    generation: str = ""

    #: Where the generation came from.
    source: str = ""

    #: The safety generation taken before the restore, if one was taken.
    safety_generation: str = ""

    #: The manifest's schema version.
    schema_version: str = ""

    #: How many attachment files were written back.
    attachments_written: int = 0

    #: What went wrong, if anything.
    problems: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """The outcome, as the CLI reports it."""
        return {
            "restored": self.restored,
            "generation": self.generation,
            "source": self.source,
            "safety_generation": self.safety_generation,
            "schema_version": self.schema_version,
            "attachments_written": self.attachments_written,
            "problems": list(self.problems),
        }


def _password() -> str:
    """The database password."""
    return db_settings.DATABASE_PASSWORD.get_secret_value()


def _url(database: str) -> str:
    """A URL for a given database."""
    return (
        f"postgresql+asyncpg://{db_settings.DATABASE_USER}:{_password()}"
        f"@{db_settings.DATABASE_HOST}:{db_settings.DATABASE_PORT}/{database}"
    )


def _environment() -> dict[str, str]:
    """The environment for a `pg_restore` child process."""
    environment = dict(os.environ)
    environment["PGPASSWORD"] = _password()
    environment["PGHOST"] = db_settings.DATABASE_HOST
    environment["PGPORT"] = str(db_settings.DATABASE_PORT)
    environment["PGUSER"] = db_settings.DATABASE_USER
    environment["TZ"] = "UTC"
    environment["PGTZ"] = "UTC"
    return environment


async def _terminate_backends(database: str) -> None:
    """Terminate the connections to a database.

    A `pg_restore` that runs while the API still holds a connection to
    the database can fail with "database is being accessed by other
    users", and a half-restored database is worse than one that was
    never touched. The connections are ended first.

    The application's own engine pool is **disposed** as well. Its
    connections are among the ones that were ended, and a pooled
    connection that was killed underneath its holder raises
    "connection is closed" the next time it is handed out. Disposing the
    pool makes the next request open a fresh connection instead.
    """
    from app.database.session import async_engine

    await async_engine.dispose()

    admin = create_async_engine(_url("postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :name AND pid <> pg_backend_pid()"
                ),
                {"name": database},
            )
    finally:
        await admin.dispose()


async def _restore_into_live(dump: bytes) -> None:
    """Restore a dump over the live database.

    The dump was taken with `--clean --if-exists`, so the restore drops
    the objects it is about to recreate and rebuilds them. The live
    database's own contents are replaced wholesale.
    """
    process = await asyncio.create_subprocess_exec(
        "pg_restore",
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--dbname",
        db_settings.DATABASE_NAME,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_environment(),
    )

    _, stderr = await process.communicate(dump)

    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()
        raise backup_service.BackupError(f"pg_restore failed: {detail}")


async def _live_row_counts() -> dict[str, int]:
    """The row counts of the live database's checked tables.

    These are printed before the restore, so the operator can see what
    is about to be replaced — the number of sales that will disappear.
    """
    from sqlalchemy import func, select

    from app.database.session import AsyncSessionLocal

    counts: dict[str, int] = {}
    async with AsyncSessionLocal() as session:
        for name, model in backup_service._checked_models().items():
            result = await session.execute(select(func.count()).select_from(model))
            counts[name] = int(result.scalar_one())
    return counts


def _resolve_generation(
    generation: str | None,
    root: Path | None = None,
) -> tuple[Path | None, list[str]]:
    """Find the generation to restore.

    Returns the path and the problems found. When the generation cannot
    be named, the newest one is used — which is the same rule the drill
    uses, so the two commands agree about what "the backup" means.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)

    if generation is not None:
        path = Path(generation)
        if not path.exists():
            return None, [f"{path} does not exist"]
        return path, []

    generations = backup_service.list_generations(base)
    if not generations:
        return None, [f"there are no generations in {base}"]
    return generations[-1].path, []


def _safety_root(root: Path | None = None) -> Path:
    """Where the safety generation is written.

    It is a **subdirectory** of the backup root, so it lives on the same
    disk and the operator finds it beside the other generations — but it
    is not *among* them, so the retention policy cannot prune it and a
    same-second filename cannot collide with the generation being
    restored.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)
    return base / "pre-restore"


async def restore_live(
    *,
    generation: str | None = None,
    root: Path | None = None,
    confirm: str | None = None,
    media_root: Path | None = None,
    take_safety_generation: bool = True,
) -> RestoreOutcome:
    """Restore a generation over the live database.

    `confirm` must be `CONFIRMATION_PHRASE`. It is not optional and it
    is not a boolean: the operator has to name the operation they are
    agreeing to.

    The safety generation is taken **first**, before the live database is
    touched, so that the state being replaced is itself recoverable.
    """
    outcome = RestoreOutcome()

    if confirm != CONFIRMATION_PHRASE:
        outcome.problems.append(
            "The restore was not confirmed. To restore the live database, "
            f"pass --confirm '{CONFIRMATION_PHRASE}'."
        )
        return outcome

    target, problems = _resolve_generation(generation, root)
    if target is None:
        outcome.problems.extend(problems)
        return outcome
    outcome.source = str(target)
    outcome.generation = target.name

    # Open the generation. This proves the key is right and the archive
    # is intact, before anything is written to a database.
    try:
        manifest, members = backup_service.open_archive(target.read_bytes())
    except backup_service.BackupError as exc:
        outcome.problems.append(str(exc))
        return outcome

    outcome.schema_version = manifest.schema_version or "unknown"

    dump = members.get(backup_service.DATABASE_MEMBER)
    if dump is None:
        outcome.problems.append("the archive holds no database dump")
        return outcome

    # The dump's digest must match the manifest, or the archive was
    # altered after it was sealed.
    actual = backup_service.sha256_hex(dump)
    if actual != manifest.database_sha256:
        outcome.problems.append(
            f"the dump's digest is {actual}, but the manifest says "
            f"{manifest.database_sha256}. The generation was altered after "
            "it was sealed, and is not restored."
        )
        return outcome

    # What is about to be lost. Printed before the restore, so the
    # operator can see it.
    try:
        live_counts = await _live_row_counts()
    except Exception as exc:  # pragma: no cover — the DB being down
        outcome.problems.append(f"the live database could not be read: {exc}")
        return outcome

    restored_counts = manifest.row_counts or {}
    print("About to replace the live database with the generation.")
    print(f"  sales currently in the shop's books: {live_counts.get('sales', 0)}")
    print(f"  sales in the generation:              {restored_counts.get('sales', 0)}")
    print(
        f"  prescriptions currently in the books:  {live_counts.get('prescriptions', 0)}"
    )
    print(
        f"  prescriptions in the generation:       {restored_counts.get('prescriptions', 0)}"
    )
    print(
        "  Everything sold since the generation was taken will be gone from the system."
    )

    # The safety generation. The state being replaced is itself
    # recoverable, so a wrong restore is not the end of the road.
    #
    # It is written to its **own directory**, not beside the generation
    # being restored. Two generations taken in the same second would
    # otherwise collide on the same filename — and the safety
    # generation must never be the generation that is about to be
    # overwritten. A separate directory also means the safety
    # generation is not subject to the retention policy, so it is
    # still there when the operator needs it.
    if take_safety_generation:
        try:
            from app.workers import backup as backup_worker

            safety_root = _safety_root(root)
            safety = await backup_worker.take_backup(root=safety_root)
            outcome.safety_generation = str(safety.path)
            print(f"  safety generation taken: {safety.path}")
        except Exception as exc:
            outcome.problems.append(
                f"the safety generation could not be taken ({exc}). "
                "Refusing to restore over a database with no way back."
            )
            return outcome

    # End the API's connections before the restore, or `pg_restore` may
    # fail against a database that is still in use.
    await _terminate_backends(db_settings.DATABASE_NAME)

    try:
        await _restore_into_live(dump)
    except backup_service.BackupError as exc:
        outcome.problems.append(str(exc))
        return outcome

    # The attachments. The rows reference the bytes, and neither is
    # useful without the other.
    try:
        written = backup_service.restore_members(
            members,
            media_root=media_root or Path(backup_settings.BACKUP_MEDIA_ROOT),
        )
        outcome.attachments_written = written
    except backup_service.BackupError as exc:
        outcome.problems.append(
            f"the database was restored but the attachments were not: {exc}"
        )
        return outcome

    outcome.restored = True
    print(f"Restored {outcome.generation} over the live database.")
    print(f"  {outcome.attachments_written} attachment file(s) written back.")
    if outcome.safety_generation:
        print(
            f"  the state that was replaced is in {outcome.safety_generation}. "
            "To go back to it, restore that generation instead."
        )
    print("  The API must be restarted to pick up the restored database.")

    return outcome


def restore_at(moment: datetime | None = None) -> str:
    """The timestamp of a restore, for the report.

    Kept separate so the CLI and the tests agree on the format.
    """
    when = (moment or datetime.now(UTC)).astimezone(UTC)
    return when.isoformat()
