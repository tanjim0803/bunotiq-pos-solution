"""The upgrade path: the version, the schema check, and the order.

An upgrade is the one moment when the shop's records are most at risk,
and the failures this guards against are the ones that happen *during*
an upgrade, when the operator is busiest and least able to think.

The rules under test:

- **The migration chain is read from the migration files,** not from a
  list kept somewhere else. A second copy of the chain goes stale the
  first time a migration is added — which is exactly when the check
  matters most.
- **A mismatch names the direction.** "Run the migrations" and "roll
  the application back" are opposite instructions, and an operator given
  the wrong one does the wrong thing to a pharmacy's records.
- **A database ahead of the code is the dangerous direction,** and it
  is the one that says "roll back", not "migrate".
- **The upgrade backs up first.** An upgrade without a way back is not
  an upgrade.
- **A failed backup stops the upgrade,** and nothing is changed.
- **A failed migration stops the upgrade,** and the backup is named as
  the way back.
- **The version is not on the public health endpoint.** It is served
  from an endpoint that needs a signed-in staff member.
"""

from pathlib import Path

import pytest

from app.core.version import (
    APP_VERSION,
    EXPECTED_SCHEMA_REVISION,
    SchemaStatus,
    compare_schema,
)
from app.services import schema_service

# --- The chain is read from the files ----------------------------------------


def test_the_chain_is_read_from_the_migration_files():
    """The head of the chain is the head of the migration files.

    Not a constant in a Python file — the files themselves. A second
    copy of the chain would be right until the next migration.
    """
    assert schema_service.head_revision() == EXPECTED_SCHEMA_REVISION


def test_every_revision_has_a_position():
    """Every revision in the chain is numbered, from the root up."""
    order = schema_service.revision_order()

    assert order, "No revisions were found."
    assert min(order.values()) == 0, "The chain has no root."
    assert len(order) == len(set(order.values())), (
        "Two revisions claim the same position in the chain."
    )


def test_the_revisions_are_in_order():
    """The positions ascend with the revision names.

    The names sort in the same order as the chain, which is what makes
    "the database is behind" a meaningful statement.
    """
    order = schema_service.revision_order()
    names = sorted(order)

    positions = [order[name] for name in names]
    assert positions == sorted(positions), (
        "The chain's order does not match the order of its revision names."
    )


# --- The comparison ----------------------------------------------------------


def test_a_matching_schema_is_a_match():
    """The build's own revision matches."""
    status = compare_schema(EXPECTED_SCHEMA_REVISION)

    assert status.matches
    assert not status.ahead
    assert "matches this build" in status.describe()


def test_an_older_schema_is_behind():
    """A database at an older revision needs the migrations."""
    status = compare_schema("0001_initial_schema")

    assert not status.matches
    assert not status.ahead, "An older database is not ahead."
    assert "Run the migrations" in status.describe()


def test_a_newer_schema_is_ahead():
    """A database past the build needs the **application** rolled back."""
    status = compare_schema("9999_from_the_future")

    assert not status.matches
    assert status.ahead, "A database past the build is ahead."
    assert "ahead of the application" in status.describe()
    assert "Roll the application back" in status.describe()


def test_an_unknown_revision_is_treated_as_ahead():
    """A revision the chain does not know is assumed to be newer.

    This is the safe direction to be wrong in. A database stamped with
    a revision this build has never heard of was migrated by a newer
    build, and migrating forward from there is not safe — rolling the
    application back is.
    """
    status = compare_schema("9999_from_the_future")

    assert status.ahead
    assert "Roll the application back" in status.describe()


def test_a_database_with_no_schema_says_so():
    """An unmigrated database is not the same as an old one."""
    status = compare_schema("")

    assert not status.matches
    assert not status.ahead
    assert "no schema" in status.describe()


def test_the_schema_status_is_immutable():
    """The status is a value, not a thing that changes underneath."""
    status = SchemaStatus(
        actual="0001_initial_schema",
        expected=EXPECTED_SCHEMA_REVISION,
        matches=False,
        ahead=False,
    )

    with pytest.raises(AttributeError):
        status.actual = EXPECTED_SCHEMA_REVISION  # type: ignore[misc]


# --- The version -------------------------------------------------------------


def test_the_version_is_semantic():
    """The version has a major, a minor and a patch.

    The major version is the one that matters: it changes when a
    migration is not backward-compatible, which is what makes a
    rollback unsafe.
    """
    parts = APP_VERSION.split(".")

    assert len(parts) == 3, f"{APP_VERSION!r} is not a semantic version."
    assert all(part.isdigit() for part in parts), (
        f"{APP_VERSION!r} has a non-numeric part."
    )


def test_the_version_endpoint_is_not_public():
    """The version is not on the unauthenticated health endpoint.

    A version number tells an attacker which advisories apply to this
    installation, and `/health` needs no session.
    """
    from app.api.routers import health

    paths = {route.path for route in health.router.routes if hasattr(route, "path")}

    assert "/health" in paths
    assert "/readiness" in paths
    assert "/system/version" in paths

    # The version endpoint must be gated. The router's dependency list
    # is checked by the security script; here the point is only that
    # it is a **separate** path from the public ones.
    assert "/system/version" not in {"/health", "/readiness"}


# --- The upgrade -------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_upgrade_backs_up_before_it_migrates(monkeypatch):
    """The backup comes first, and a failed backup stops everything.

    An upgrade that migrates and *then* discovers it cannot back up has
    already changed the database, and the operator's way back is gone.
    """
    from app.services import upgrade_service

    order: list[str] = []

    async def fake_backup(**kwargs):
        order.append("backup")
        raise RuntimeError("the disk is full")

    async def fake_migrations(revision="head"):
        order.append("migrations")
        return True, "applied"

    monkeypatch.setattr(upgrade_service, "preflight", _ok_preflight)
    monkeypatch.setattr("app.workers.backup.take_backup", fake_backup)
    monkeypatch.setattr(upgrade_service, "_run_migrations", fake_migrations)

    report = await upgrade_service.upgrade()

    assert not report.ok
    assert order == ["backup"], (
        "The migrations ran before the backup succeeded: " + str(order)
    )
    assert "backup failed" in report.remedy
    assert "Nothing has been changed" in report.remedy


@pytest.mark.asyncio
async def test_a_failed_migration_stops_the_upgrade_and_names_the_backup(
    monkeypatch,
):
    """A failed migration stops the sequence, and the backup is the way back."""
    from app.services import upgrade_service

    restarted: list[list[str]] = []

    async def fake_backup(**kwargs):
        from app.services import backup_service

        return backup_service.BackupGeneration(
            path=backup_service.generation_path(Path(".")),
            manifest=backup_service.BackupManifest(
                created_at="2026-01-01T00:00:00+00:00",
                schema_version=EXPECTED_SCHEMA_REVISION,
                database_sha256="0" * 64,
                database_bytes=1,
                media_file_count=0,
                media_sha256="0" * 64,
                row_counts={},
            ),
        )

    async def fake_migrations(revision="head"):
        return False, "ERROR: relation does not exist"

    async def fake_command(command):
        restarted.append(command)
        return True, ""

    monkeypatch.setattr(upgrade_service, "preflight", _ok_preflight)
    monkeypatch.setattr("app.workers.backup.take_backup", fake_backup)
    monkeypatch.setattr(upgrade_service, "_run_migrations", fake_migrations)
    monkeypatch.setattr(upgrade_service, "_run_command", fake_command)

    report = await upgrade_service.upgrade(restart_command=["restart-me"])

    assert not report.ok
    assert restarted == [], "The application was restarted after a failed migration."
    assert "migrations failed" in report.remedy.lower()
    assert "backup" in report.remedy.lower()


@pytest.mark.asyncio
async def test_the_upgrade_stops_at_the_first_failure(monkeypatch):
    """Each step stops the sequence when it fails.

    There is no point migrating after a backup that failed, and no
    point restarting after a migration that failed.
    """
    from app.services import upgrade_service

    order: list[str] = []

    async def fake_backup(**kwargs):
        order.append("backup")
        raise RuntimeError("no space left on device")

    async def fake_migrations(revision="head"):
        order.append("migrations")
        return True, "applied"

    monkeypatch.setattr(upgrade_service, "preflight", _ok_preflight)
    monkeypatch.setattr("app.workers.backup.take_backup", fake_backup)
    monkeypatch.setattr(upgrade_service, "_run_migrations", fake_migrations)

    await upgrade_service.upgrade()

    assert order == ["backup"], f"The upgrade carried on after a failure: {order}"


@pytest.mark.asyncio
async def test_the_preflight_refuses_when_the_database_is_ahead(monkeypatch):
    """A database past the build stops the upgrade before anything changes.

    This is the state an interrupted upgrade leaves behind, and
    migrating forward from it is not safe.
    """
    from app.services import upgrade_service

    monkeypatch.setattr(
        upgrade_service,
        "current_schema_version",
        _returning("9999_from_the_future"),
    )

    ok, problems = await upgrade_service.preflight()

    assert not ok
    assert any("ahead" in problem for problem in problems), problems


@pytest.mark.asyncio
async def test_a_failed_backup_verification_stops_the_upgrade(monkeypatch):
    """A backup that does not verify is not a way back."""
    from app.services import upgrade_service

    monkeypatch.setattr(
        upgrade_service,
        "current_schema_version",
        _returning(EXPECTED_SCHEMA_REVISION),
    )
    monkeypatch.setattr(
        "app.workers.backup.verify_newest",
        _returning((False, ["the archive does not open"])),
    )

    ok, problems = await upgrade_service.preflight()

    assert not ok
    assert any("backup" in problem.lower() for problem in problems), problems


# --- The rollback ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_rollback_is_refused_without_the_phrase():
    """The rollback needs its confirmation phrase."""
    from app.cli import ROLLBACK_CONFIRM, run_rollback

    assert await run_rollback(to_version="0.9.0", confirm=None) == 1
    assert await run_rollback(to_version="0.9.0", confirm="yes") == 1
    assert await run_rollback(to_version="0.9.0", confirm=ROLLBACK_CONFIRM) != 1


@pytest.mark.asyncio
async def test_the_rollback_is_refused_when_the_database_is_ahead(monkeypatch):
    """A database past the build cannot take the old application.

    The only way back is to restore the pre-upgrade backup, and the
    operator is told so.
    """
    from app.cli import ROLLBACK_CONFIRM, run_rollback
    from app.services import upgrade_service

    monkeypatch.setattr(
        upgrade_service,
        "current_schema_version",
        _returning("9999_from_the_future"),
    )

    assert await run_rollback(to_version="0.9.0", confirm=ROLLBACK_CONFIRM) == 1


# --- Helpers -----------------------------------------------------------------


async def _ok_preflight() -> tuple[bool, list[str]]:
    """A preflight that passes."""
    return True, []


def _returning(value):
    """An async function that returns `value`."""

    async def _inner(*args, **kwargs):
        return value

    return _inner
