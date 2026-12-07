"""Restoring a generation over the live database.

This is the acceptance test for the one command that can destroy the
pharmacy's records. It is deliberately paranoid, and so are the tests:

- the restore is refused without the confirmation phrase,
- a generation that does not open is refused,
- a generation whose contents were altered after sealing is refused,
- the live database is left alone when any of those refusals happen,
- the safety generation is taken **before** the live database is
  touched, so the state being replaced is itself recoverable.
"""

import asyncio
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.services import backup_service

#: The passphrase the archives are sealed under.
TEST_KEY = "correct-horse-battery-staple"

#: The phrase the operator has to confirm a live restore with.
CONFIRM = "restore the live database"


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
    reason="pg_dump and pg_restore are needed for the restore",
)


async def test_the_restore_is_refused_without_the_confirmation(
    backup_key, tmp_path: Path
) -> None:
    """The confirmation phrase is required.

    The restore is the one command that can end the shop's records. A
    boolean flag is too easy to type by accident; naming the operation
    is not.
    """
    from app.services import restore_service

    outcome = await restore_service.restore_live(
        generation=str(tmp_path / "bunotiq-20261207T021500Z.bunotiqbak"),
        confirm=None,
    )

    assert not outcome.restored
    assert outcome.problems
    assert "not confirmed" in outcome.problems[0]


async def test_the_restore_is_refused_with_the_wrong_confirmation(
    backup_key, tmp_path: Path
) -> None:
    """Only the exact phrase confirms the restore."""
    from app.services import restore_service

    outcome = await restore_service.restore_live(
        generation=str(tmp_path / "bunotiq-20261207T021500Z.bunotiqbak"),
        confirm="yes",
    )

    assert not outcome.restored
    assert "not confirmed" in outcome.problems[0]


async def test_a_missing_generation_is_refused(backup_key, tmp_path: Path) -> None:
    """A generation that is not there is refused, not guessed at."""
    from app.services import restore_service

    outcome = await restore_service.restore_live(
        generation=str(tmp_path / "bunotiq-19700101T000000Z.bunotiqbak"),
        confirm=CONFIRM,
    )

    assert not outcome.restored
    assert any("does not exist" in problem for problem in outcome.problems)


async def test_a_generation_that_will_not_open_is_refused(
    backup_key, tmp_path: Path
) -> None:
    """A corrupt generation is refused.

    Restoring a corrupt archive over a working database would turn a
    recoverable situation into an unrecoverable one, so the refusal
    happens before anything is written.
    """
    from app.services import restore_service

    broken = tmp_path / "bunotiq-20261207T021500Z.bunotiqbak"
    broken.write_bytes(b"this is not a sealed archive")

    outcome = await restore_service.restore_live(
        generation=str(broken),
        confirm=CONFIRM,
    )

    assert not outcome.restored
    assert outcome.problems
    assert "could not be opened" in outcome.problems[0]


async def test_a_tampered_generation_is_refused(backup_key, tmp_path: Path) -> None:
    """A generation altered after sealing is refused.

    The seal is what protects the archive, but the manifest's digest is
    what proves the *contents* were not changed after it was written.
    """
    from app.services import restore_service
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    manifest, _members = backup_service.open_archive(generation.path.read_bytes())
    tampered = backup_service.build_archive(
        database_dump=b"not the dump that was taken",
        manifest=manifest,
    )
    generation.path.write_bytes(backup_service.seal(tampered))

    outcome = await restore_service.restore_live(
        generation=str(generation.path),
        confirm=CONFIRM,
    )

    assert not outcome.restored
    assert any("altered" in problem for problem in outcome.problems)


@needs_pg_tools
async def test_the_refusals_leave_the_live_database_alone(
    backup_key, tmp_path: Path
) -> None:
    """A refused restore does not touch the live database.

    The whole value of the verification is that it happens **before**
    the write. A refusal that had already dropped the tables would be
    worse than no verification at all.
    """
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import db_settings
    from app.services import restore_service
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            before = await connection.execute(text("SELECT count(*) FROM audit_logs"))
            before_count = int(before.scalar_one())
    finally:
        await engine.dispose()

    # Tamper with it, so the restore is refused.
    manifest, _members = backup_service.open_archive(generation.path.read_bytes())
    tampered = backup_service.build_archive(
        database_dump=b"not the dump that was taken",
        manifest=manifest,
    )
    generation.path.write_bytes(backup_service.seal(tampered))

    outcome = await restore_service.restore_live(
        generation=str(generation.path),
        confirm=CONFIRM,
    )
    assert not outcome.restored

    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            after = await connection.execute(text("SELECT count(*) FROM audit_logs"))
            after_count = int(after.scalar_one())
    finally:
        await engine.dispose()

    assert after_count == before_count


@needs_pg_tools
async def test_the_restore_takes_a_safety_generation_first(
    backup_key, tmp_path: Path
) -> None:
    """The state being replaced is itself recoverable.

    The safety generation is taken **before** the live database is
    touched, so a restore of the wrong generation is not the end of the
    road.
    """
    from app.services import restore_service
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    outcome = await restore_service.restore_live(
        generation=str(generation.path),
        root=tmp_path,
        confirm=CONFIRM,
        media_root=tmp_path / "media",
    )

    assert outcome.restored, outcome.problems
    assert outcome.safety_generation
    # The safety generation is written to its own directory, so it is
    # not among the generations the retention policy prunes and it
    # cannot collide with the generation being restored.
    safety_path = Path(outcome.safety_generation)
    # The `stat` is a blocking call, so it is run in a thread rather
    # than on the event loop.
    assert await asyncio.to_thread(safety_path.exists)
    assert safety_path.parent.name == "pre-restore"


@needs_pg_tools
async def test_the_safety_generation_is_not_the_one_being_restored(
    backup_key, tmp_path: Path
) -> None:
    """The safety generation is a separate file from the source.

    If the safety generation were the generation being restored, the
    restore would be restoring what it was already restoring, and the
    "way back" would be a copy of the way forward.
    """
    from app.services import restore_service
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    outcome = await restore_service.restore_live(
        generation=str(generation.path),
        root=tmp_path,
        confirm=CONFIRM,
        media_root=tmp_path / "media",
    )

    assert outcome.restored, outcome.problems
    assert Path(outcome.safety_generation) != generation.path


@needs_pg_tools
async def test_the_restore_replaces_the_live_database(
    backup_key, tmp_path: Path
) -> None:
    """The restore puts the generation's rows into the live database.

    This is the actual claim of the command, so it is asserted against
    the live database rather than a scratch one.
    """
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config import db_settings
    from app.services import restore_service
    from app.workers import backup

    generation = await backup.take_backup(root=tmp_path)

    outcome = await restore_service.restore_live(
        generation=str(generation.path),
        root=tmp_path,
        confirm=CONFIRM,
        media_root=tmp_path / "media",
    )

    assert outcome.restored, outcome.problems

    # The restore ends the connections to the database, because
    # `pg_restore` cannot replace a database that is still in use — so
    # the check connects **after** the restore, not on a connection that
    # was open before it.
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            row = await connection.execute(
                text("SELECT version_num FROM alembic_version")
            )
            assert row.scalar_one() == outcome.schema_version
    finally:
        await engine.dispose()


async def test_the_cli_exposes_the_restore_command() -> None:
    """The command is reachable from the CLI the runbook names.

    The runbook tells the operator to run
    `python -m app.cli restore --generation …`, so that command has to
    exist. It is the last missing piece of the operations story: the
    drill restores into a scratch database, and this is what restores
    the live one.
    """
    from app.cli import _build_parser

    parser = _build_parser()
    args = parser.parse_args(
        [
            "restore",
            "--generation",
            "/app/backups/bunotiq-20261207T021500Z.bunotiqbak",
            "--confirm",
            CONFIRM,
        ]
    )

    assert args.command == "restore"
    assert args.generation.endswith(".bunotiqbak")
    assert args.confirm == CONFIRM
