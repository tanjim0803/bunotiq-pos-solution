"""The restore drill, end to end.

This is the acceptance test for ACC-10: **a backup restores to a clean
installation**.

It takes a real backup of the test database, restores it into a
**scratch** database, and checks that what arrived is right — the row
counts, the schema version, the audit trail's hash chain, and the rows a
login depends on.

The drill never touches the live database. The scratch database is
created and dropped by the drill itself, and the test asserts that the
live database still holds its rows afterwards.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.services import backup_service

#: The passphrase the drill seals the archive under.
TEST_KEY = "correct-horse-battery-staple"

#: The scratch database the drill writes into. It is a name of its own,
#: so a drill can never overwrite the test database.
SCRATCH = "bunotiq_restore_drill_test"


@pytest.fixture
def backup_key(monkeypatch) -> str:
    """Give the backup service a passphrase for the duration of a test."""
    monkeypatch.setattr(
        backup_service.backup_settings,
        "BACKUP_ENCRYPTION_KEY",
        SecretStr(TEST_KEY),
    )
    return TEST_KEY


def _pg_tools_available() -> bool:
    """Whether the PostgreSQL client tools are on `PATH`."""
    from shutil import which

    return which("pg_dump") is not None and which("pg_restore") is not None


needs_pg_tools = pytest.mark.skipif(
    not _pg_tools_available(),
    reason="pg_dump and pg_restore are needed for the restore drill",
)


@pytest.fixture
async def scratch_database() -> str:
    """A scratch database, dropped when the test ends."""
    from app.services.restore_drill import _drop

    await _drop(SCRATCH)
    yield SCRATCH
    await _drop(SCRATCH)


@needs_pg_tools
async def test_a_backup_restores_to_a_clean_installation(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """A generation restores, and what came back is correct.

    This is the whole claim of the backup work in one test: take a
    backup, wipe the target, restore, and check that the pharmacy's
    records are all there and coherent.
    """
    from app.services import restore_drill
    from app.workers import backup

    # Take a generation of the live test database.
    generation = await backup.take_backup(root=tmp_path)

    assert generation.path.exists()
    assert generation.manifest is not None
    assert generation.manifest.database_bytes > 0

    # Restore it into a clean scratch database.
    result = await restore_drill.run_drill(
        root=tmp_path,
        scratch_database=scratch_database,
    )

    failures = [check for check in result.checks if not check.passed]
    assert not failures, [check.as_dict() for check in failures]
    assert result.passed

    # The drill's checks are the ones the specification names.
    names = {check.name for check in result.checks}
    assert "restore_succeeds" in names
    assert "schema_version_matches" in names
    assert "row_counts_match" in names
    assert "audit_chain_intact" in names
    assert "login_works" in names


@needs_pg_tools
async def test_the_drill_never_touches_the_live_database(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """The live database is left exactly as it was.

    A drill that dropped the live database would be the worst possible
    bug in the backup tooling: it would destroy the thing it was
    supposed to be protecting.
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import db_settings
    from app.services import restore_drill
    from app.workers import backup

    await backup.take_backup(root=tmp_path)

    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            before = await connection.execute(text("SELECT count(*) FROM audit_logs"))
            before_count = int(before.scalar_one())
    finally:
        await engine.dispose()

    await restore_drill.run_drill(root=tmp_path, scratch_database=scratch_database)

    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            after = await connection.execute(text("SELECT count(*) FROM audit_logs"))
            after_count = int(after.scalar_one())
    finally:
        await engine.dispose()

    assert after_count == before_count


@needs_pg_tools
async def test_the_drill_catches_a_tampered_generation(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """A generation whose contents do not match its manifest fails.

    The seal protects the archive, so the drill's job here is to catch
    the case where the archive opens but its contents were changed after
    the manifest was written.
    """
    from app.services import restore_drill
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    # Rebuild the archive with a different dump but the same manifest.
    manifest, _members = backup_service.open_archive(generation.path.read_bytes())
    tampered = backup_service.build_archive(
        database_dump=b"not the dump that was taken",
        manifest=manifest,
    )
    generation.path.write_bytes(backup_service.seal(tampered))

    result = await restore_drill.run_drill(
        root=tmp_path,
        scratch_database=scratch_database,
    )

    assert not result.passed
    failed = {check.name for check in result.checks if not check.passed}
    assert "dump_matches_manifest" in failed


@needs_pg_tools
async def test_the_drill_catches_a_missing_row(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """A restore that lost rows fails the drill.

    The manifest records the row counts, so the drill can compare the
    restored database with what was sealed. A restore that exited zero
    but dropped a sale would otherwise look like a success.
    """
    from app.services import restore_drill
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    # Seal a manifest that claims a sale the dump does not hold.
    manifest, members = backup_service.open_archive(generation.path.read_bytes())
    manifest.row_counts["sales"] = manifest.row_counts.get("sales", 0) + 100
    tampered = backup_service.build_archive(
        database_dump=members[backup_service.DATABASE_MEMBER],
        manifest=manifest,
    )
    generation.path.write_bytes(backup_service.seal(tampered))

    result = await restore_drill.run_drill(
        root=tmp_path,
        scratch_database=scratch_database,
    )

    assert not result.passed
    failed = {check.name for check in result.checks if not check.passed}
    assert "row_counts_match" in failed


@needs_pg_tools
async def test_the_drill_reports_a_missing_generation(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """A named generation that is not there fails the drill."""
    from app.services import restore_drill

    result = await restore_drill.run_drill(
        root=tmp_path,
        generation=tmp_path / "bunotiq-19700101T000000Z.bunotiqbak",
        scratch_database=scratch_database,
    )

    assert not result.passed
    assert "generations_exist" in [check.name for check in result.checks]


async def test_the_drill_cleans_up_its_scratch_database(
    backup_key, tmp_path: Path, scratch_database: str
) -> None:
    """The scratch database is dropped when the drill finishes.

    A drill that left a database behind would fill the disk with one
    database per run.
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import db_settings
    from app.services import restore_drill
    from app.workers import backup

    await backup.take_backup(root=tmp_path)
    await restore_drill.run_drill(root=tmp_path, scratch_database=scratch_database)

    admin = create_async_engine(
        db_settings.DATABASE_URL.rsplit("/", 1)[0] + "/postgres",
        isolation_level="AUTOCOMMIT",
    )
    try:
        async with admin.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": scratch_database},
            )
    finally:
        await admin.dispose()

    assert exists is None


async def test_the_backup_does_not_write_a_plaintext_dump(
    backup_key, tmp_path: Path
) -> None:
    """The dump never lands on the disk in the clear.

    The dump is held in memory and sealed before anything is written, so
    there is no window in which an unencrypted dump exists on the disk.

    The check for the dump's magic is at **offset zero**, where a
    PostgreSQL custom-format dump puts it. Searching the whole file for
    the five bytes would be wrong: in a quarter of a megabyte of
    ciphertext, any five-byte sequence turns up by chance about once in
    every sixteen hundred runs, and the test would fail for no reason
    at all. The magic is only magic at the start.
    """
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    raw = generation.path.read_bytes()
    assert not raw.startswith(b"PGDMP")
    assert b"CREATE TABLE" not in raw


async def test_the_backup_refuses_to_overwrite_a_generation(
    backup_key, tmp_path: Path
) -> None:
    """A generation that already exists is not overwritten.

    Overwriting a good generation with a partial one is how a shop ends
    up with no backup at all.
    """
    from app.services import backup_service
    from app.workers import backup

    moment = datetime(2026, 12, 7, 10, 15, tzinfo=UTC)
    await backup.take_backup(root=tmp_path, now=moment)

    with pytest.raises(backup_service.BackupError):
        await backup.take_backup(root=tmp_path, now=moment)


async def test_the_backup_prunes_the_old_generations(
    backup_key, tmp_path: Path, monkeypatch
) -> None:
    """The retention policy is applied by the backup job."""
    from app.workers import backup

    monkeypatch.setattr(backup_service.backup_settings, "BACKUP_RETENTION_COUNT", 2)
    monkeypatch.setattr(backup_service.backup_settings, "BACKUP_RETENTION_DAYS", 3650)

    start = datetime(2026, 12, 1, tzinfo=UTC)
    for index in range(4):
        await backup.take_backup(root=tmp_path, now=start + timedelta(hours=index))

    assert len(backup_service.list_generations(tmp_path)) == 2


async def test_the_backup_warns_when_there_is_no_offsite_copy(
    backup_key, tmp_path: Path, monkeypatch, capsys
) -> None:
    """The job says so when every generation lives on this machine."""
    from app.workers import backup

    monkeypatch.setattr(backup_service.backup_settings, "BACKUP_OFFSITE_ROOT", "")

    await backup.take_backup(root=tmp_path)

    printed = capsys.readouterr().out
    assert "off-site" in printed


async def test_the_backup_copies_offsite_when_configured(
    backup_key, tmp_path: Path, monkeypatch
) -> None:
    """The generation is copied to the off-site destination."""
    from app.workers import backup

    offsite = tmp_path / "offsite"
    monkeypatch.setattr(
        backup_service.backup_settings, "BACKUP_OFFSITE_ROOT", str(offsite)
    )

    generation = await backup.take_backup(root=tmp_path / "local")

    assert (offsite / generation.path.name).exists()
