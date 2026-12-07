"""The restore drill.

```
python -m app.cli restore-drill
```

**A backup that has never been restored is not a verified backup.** This
drill is what turns a file on a disk into evidence that the pharmacy's
records can be recovered (ACC-10, spec §11 and §14).

The drill never touches the live database. It:

1. Creates a **scratch** database, `BACKUP_DRILL_DATABASE`.
2. Restores the newest generation into it.
3. **Verifies** the result against the generation's own manifest.
4. Runs the checks that a restored pharmacy would actually depend on:
   the row counts, the schema version, the audit trail's hash chain, and
   a login.
5. Drops the scratch database.

The checks are the point. A `pg_restore` that exits `0` has restored
*something*; it has not proved that the something is right. So the drill
compares the restored database with the manifest it was sealed with, and
it checks the audit chain, because a restore that quietly lost the audit
trail has lost the evidence that the pharmacy's money was handled
correctly.

The drill is a **read** of the live database for its baseline (the row
counts of the source) and a **write** to the scratch database. The live
database is never modified.
"""

import asyncio
import os
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import backup_settings, db_settings
from app.services import backup_service

#: The tables the drill compares between the manifest and the restored
#: database.
#:
#: These are the tables whose loss would change what the pharmacy knows
#: or owes. The list lives in `backup_service`, so the backup that
#: records the counts and the drill that checks them cannot drift.
CHECKED_TABLES = backup_service.CHECKED_TABLES

#: The mapped models for those tables.
CHECKED_MODELS = backup_service._checked_models()

#: What a scratch database's name is allowed to be.
#:
#: PostgreSQL cannot bind an identifier as a parameter, so the name has
#: to be validated rather than parameterised. The name reaches
#: `DROP DATABASE` and `CREATE DATABASE` as an identifier, so a name
#: carrying a quote would break out of it.
_SCRATCH_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def _validate_scratch_name(name: str) -> str:
    """Check that a scratch database's name is safe to act on.

    Two things are refused:

    - a name that is not a plain identifier, because it would be
      interpolated into `DROP DATABASE` and `CREATE DATABASE` where a
      quote would break out of the quoted identifier,
    - **the live database's own name**, because the drill drops the
      scratch database before creating it. A mistyped
      `BACKUP_DRILL_DATABASE` would otherwise drop the pharmacy's
      records and then restore an old copy over them, and the operator
      would have no way back.
    """
    if not _SCRATCH_NAME.match(name):
        raise backup_service.BackupError(
            "Refusing to use that scratch database name: it is not a plain identifier."
        )

    live = db_settings.DATABASE_NAME
    if live and name == live:
        raise backup_service.BackupError(
            "Refusing to use the live database as the scratch database. "
            "Set BACKUP_DRILL_DATABASE to a different name."
        )

    return name


@dataclass
class DrillCheck:
    """One check the drill ran."""

    #: The check's name.
    name: str

    #: Whether it passed.
    passed: bool

    #: What the drill saw.
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        """The check, as the CLI reports it."""
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


@dataclass
class DrillResult:
    """The outcome of a drill."""

    #: Whether every check passed.
    passed: bool = False

    #: The generation the drill restored.
    generation: str = ""

    #: The scratch database the drill wrote into.
    scratch_database: str = ""

    #: When the drill ran.
    started_at: str = ""

    #: Every check, in the order they ran.
    checks: list[DrillCheck] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """The result, as the CLI reports it."""
        return {
            "passed": self.passed,
            "generation": self.generation,
            "scratch_database": self.scratch_database,
            "started_at": self.started_at,
            "checks": [check.as_dict() for check in self.checks],
        }

    def add(self, name: str, passed: bool, detail: str = "") -> None:
        """Record one check."""
        self.checks.append(DrillCheck(name=name, passed=passed, detail=detail))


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


async def _drop_and_create(database: str) -> None:
    """Drop the scratch database if it exists and create it empty."""
    _validate_scratch_name(database)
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
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{database}"'))
            await connection.execute(text(f'CREATE DATABASE "{database}"'))
    finally:
        await admin.dispose()


async def _drop(database: str) -> None:
    """Drop the scratch database."""
    _validate_scratch_name(database)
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
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{database}"'))
    finally:
        await admin.dispose()


async def _restore(database: str, dump: bytes) -> None:
    """Restore a dump into the scratch database."""
    process = await asyncio.create_subprocess_exec(
        "pg_restore",
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--dbname",
        database,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_environment(),
    )

    _, stderr = await process.communicate(dump)

    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()
        raise backup_service.BackupError(f"pg_restore failed: {detail}")


async def _count(database: str, table: str) -> int:
    """The row count of one table in the scratch database.

    The table name comes from `CHECKED_TABLES`, which is a literal in
    this module — never from user input. The count is built with
    SQLAlchemy's own `func.count` over the mapped table, so no name is
    ever interpolated into SQL.
    """
    model = CHECKED_MODELS.get(table)
    if model is None:
        raise ValueError(f"{table!r} is not a table the drill checks.")

    engine = create_async_engine(_url(database))
    try:
        async with engine.connect() as connection:
            result = await connection.execute(select(func.count()).select_from(model))
            return int(result.scalar_one())
    finally:
        await engine.dispose()


async def _schema_version(database: str) -> str:
    """The Alembic revision recorded in the scratch database."""
    engine = create_async_engine(_url(database))
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT version_num FROM alembic_version")
            )
            row = result.scalar_one_or_none()
        return row or ""
    finally:
        await engine.dispose()


async def _audit_chain_is_intact(database: str) -> tuple[bool, str]:
    """Whether the restored audit trail's hash chain verifies.

    This is the check that matters most. A restore that lost the audit
    trail, or restored it without its hashes, has lost the evidence that
    the pharmacy's money was handled correctly — and the chain is what
    proves the trail was not edited in transit.

    The verification runs against the **restored** database, using the
    same canonical payload the trigger used, so it proves the archive
    carried a chain that still verifies rather than merely that some
    rows arrived.
    """
    from app.services.audit_integrity_service import verify_chain

    engine = create_async_engine(_url(database))
    try:
        from sqlalchemy.ext.asyncio import AsyncSession

        async with AsyncSession(engine, expire_on_commit=False) as session:
            result = await verify_chain(session)
        return (
            result.intact,
            f"{result.rows_checked} row(s) checked, "
            f"{result.break_count} break(s) found",
        )
    finally:
        await engine.dispose()


async def _login_works(database: str, expected_staff: int | None) -> tuple[bool, str]:
    """Whether the rows a login depends on are present and coherent.

    The drill does not log in — it has no password, and it must not mint
    one. What it proves is that the rows a login depends on are present:
    the staff member, their password hash, and their role assignment. A
    restore that lost the roles would leave a database where nobody can
    do anything, and that is exactly the kind of failure a drill exists
    to catch.

    `expected_staff` is the count the manifest recorded. When it is
    `None` the check falls back to requiring at least one staff member,
    which is right for an installation that has accounts. A **fresh**
    installation — one where the owner has not been created yet — has
    none, and the drill reports that as what it is rather than as a
    failure to restore.
    """
    engine = create_async_engine(_url(database))
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text(
                    """
                    SELECT
                        count(DISTINCT sm.id),
                        count(DISTINCT sm.id) FILTER (
                            WHERE sm.password_hash IS NOT NULL
                        ),
                        count(DISTINCT sr.id)
                    FROM staff_members sm
                    LEFT JOIN staff_roles sr ON sr.staff_member_id = sm.id
                    """
                )
            )
            members, hashed, assignments = result.one()
    finally:
        await engine.dispose()

    if expected_staff == 0:
        # The source database had no staff, so the restored one having
        # none is the correct outcome.
        return True, "the source had no staff accounts, and neither does the restore"

    if expected_staff is not None and members != expected_staff:
        return (
            False,
            f"the restore has {members} staff member(s), "
            f"the manifest says {expected_staff}",
        )

    if not members:
        return False, "the restored database has no staff members"

    if not hashed:
        return False, "the restored staff members have no password hash"

    if not assignments:
        return False, "the restored staff members have no role assignment"

    return (
        True,
        f"{members} staff member(s), {assignments} role assignment(s) present",
    )


async def run_drill(
    *,
    root: Path | None = None,
    generation: Path | None = None,
    scratch_database: str | None = None,
    keep_scratch: bool = False,
    media_root: Path | None = None,
) -> DrillResult:
    """Run the drill end to end.

    `generation` names the generation to restore; the newest one is used
    when it is not given. `keep_scratch` leaves the scratch database in
    place for inspection — useful when a drill fails and somebody needs
    to look at what actually arrived.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)
    scratch = scratch_database or backup_settings.BACKUP_DRILL_DATABASE

    result = DrillResult(
        scratch_database=scratch,
        started_at=datetime.now(UTC).isoformat(),
    )

    # The scratch database's name is checked before anything is read,
    # because the drill drops that database before creating it. A
    # mistyped name that pointed at the live database would destroy the
    # pharmacy's records, and the operator would have no way back.
    try:
        _validate_scratch_name(scratch)
    except backup_service.BackupError as exc:
        result.add("scratch_database_is_safe", False, str(exc))
        return result
    result.add("scratch_database_is_safe", True, scratch)

    generations = backup_service.list_generations(base)
    if not generations:
        result.add("generations_exist", False, f"there are no generations in {base}")
        return result

    if generation is not None:
        target = Path(generation)
        if not await asyncio.to_thread(target.exists):
            result.add("generations_exist", False, f"{target} does not exist")
            return result
    else:
        target = generations[-1].path

    result.generation = target.name
    result.add("generations_exist", True, f"restoring {target.name}")

    # Open the generation. This proves the key is right and the archive
    # is intact, before anything is written to a database.
    try:
        manifest, members = backup_service.open_archive(target.read_bytes())
    except backup_service.BackupError as exc:
        result.add("generation_opens", False, str(exc))
        return result

    result.add(
        "generation_opens",
        True,
        f"schema {manifest.schema_version or 'unknown'}, "
        f"{manifest.database_bytes:,} bytes of database",
    )

    dump = members.get(backup_service.DATABASE_MEMBER)
    if dump is None:
        result.add("generation_has_dump", False, "the archive holds no database dump")
        return result
    result.add("generation_has_dump", True, f"{len(dump):,} bytes")

    # The dump's digest must match the manifest, or the archive was
    # altered after it was sealed.
    actual = backup_service.sha256_hex(dump)
    if actual != manifest.database_sha256:
        result.add(
            "dump_matches_manifest",
            False,
            f"the digest is {actual}, the manifest says {manifest.database_sha256}",
        )
        return result
    result.add("dump_matches_manifest", True, actual)

    # Restore into the scratch database.
    print(f"Restoring into the scratch database {scratch}…")
    try:
        await _drop_and_create(scratch)
        await _restore(scratch, dump)
        result.add("restore_succeeds", True, f"restored into {scratch}")
    except backup_service.BackupError as exc:
        result.add("restore_succeeds", False, str(exc))
        return result
    except Exception as exc:
        result.add("restore_succeeds", False, f"the restore failed: {exc}")
        return result

    try:
        # The schema version must match what the manifest recorded, or
        # the dump and the migration chain disagree.
        restored_schema = await _schema_version(scratch)
        result.add(
            "schema_version_matches",
            restored_schema == manifest.schema_version,
            f"the restore says {restored_schema or 'unknown'}, "
            f"the manifest says {manifest.schema_version or 'unknown'}",
        )

        # The row counts must match the manifest's, table by table.
        mismatches: list[str] = []
        for table in CHECKED_TABLES:
            expected = manifest.row_counts.get(table)
            if expected is None:
                continue
            actual_count = await _count(scratch, table)
            if actual_count != expected:
                mismatches.append(
                    f"{table}: {actual_count} restored, {expected} expected"
                )

        result.add(
            "row_counts_match",
            not mismatches,
            "; ".join(mismatches)
            if mismatches
            else f"{len(CHECKED_TABLES)} table(s) checked",
        )

        # The audit chain must still verify after the restore.
        intact, detail = await _audit_chain_is_intact(scratch)
        result.add("audit_chain_intact", intact, detail)

        # A login must be possible: the staff rows and their roles must
        # have arrived.
        login_ok, login_detail = await _login_works(
            scratch, manifest.row_counts.get("staff_members")
        )
        result.add("login_works", login_ok, login_detail)

        # The attachments must have arrived too.
        written = backup_service.restore_members(
            members,
            media_root=media_root or Path(backup_settings.BACKUP_MEDIA_ROOT),
        )
        result.add(
            "attachments_restored",
            written == manifest.media_file_count,
            f"{written} file(s) written, {manifest.media_file_count} expected",
        )
    finally:
        if not keep_scratch:
            await _drop(scratch)

    result.passed = all(check.passed for check in result.checks)
    return result
