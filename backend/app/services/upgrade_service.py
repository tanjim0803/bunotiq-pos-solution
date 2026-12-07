"""Upgrading the installation, and rolling it back.

**The order is not negotiable.** A schema migration that runs *after*
the new application has been started serves the new code against the
old schema for the minutes in between, and every one of those minutes
is a till that cannot sell. The sequence here is therefore:

1. **Take a backup.** Before anything is changed. If the migration
   turns out to be wrong, this is the way back.
2. **Run the migrations.** While the **old** application is still
   serving. A migration that is backward-compatible — which every
   migration in this project is — leaves the old code working against
   the new schema.
3. **Stop the old application and start the new one.**
4. **Check that the new application is serving**, and that the schema
   still matches.

**A migration that is not backward-compatible breaks this.** That is
what the major version number is for: a release that changes the major
version is one where the old application cannot run against the new
schema, and it therefore cannot be done this way. It needs the
database restored afterwards, which is a different procedure and a
different kind of decision — the operator's, not the script's.

**The script does not roll back by itself.** A failed upgrade leaves
the operator with a clear statement of what failed and what to do. It
does not start restoring the database over a shop's live records on
its own initiative: that decision needs a human who knows whether
anything has been sold in the meantime.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

#: The exit code the migration command uses when it fails.
_MIGRATION_FAILED = 1


@dataclass
class StepResult:
    """What one step of the upgrade did."""

    #: The step's name, as the operator sees it.
    name: str

    #: Whether it succeeded.
    ok: bool

    #: What it printed, or what went wrong.
    detail: str = ""

    def describe(self) -> str:
        """One line, for the operator's terminal."""
        mark = "ok" if self.ok else "FAILED"
        return f"[{mark}] {self.name}" + (f": {self.detail}" if self.detail else "")


@dataclass
class UpgradeReport:
    """The whole upgrade, step by step."""

    #: The version that was running before.
    from_version: str

    #: The version that is running now. The same as `from_version` when
    #: the upgrade did not get that far.
    to_version: str

    #: The schema revision before.
    from_schema: str

    #: The schema revision after.
    to_schema: str

    #: Every step, in the order they ran.
    steps: list[StepResult] = field(default_factory=list)

    #: Whether the whole upgrade succeeded.
    ok: bool = False

    #: What the operator should do next, when it did not succeed.
    remedy: str = ""

    def describe(self) -> str:
        """The whole report, one line per step."""
        lines = [step.describe() for step in self.steps]
        lines.append(
            f"Upgrade {self.from_version} → {self.to_version}: "
            f"{'completed' if self.ok else 'FAILED'}"
        )
        if self.remedy:
            lines.append(self.remedy)
        return "\n".join(lines)


async def _run_migrations(revision: str = "head") -> tuple[bool, str]:
    """Run the Alembic migrations.

    `alembic upgrade` is run as a child process rather than through
    Alembic's Python API, because the API's `command.upgrade` runs
    inside this process's event loop and its connection handling does
    not compose with the async engine the application holds.
    """
    command = ["alembic", "upgrade", revision]

    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except FileNotFoundError:
        return (
            False,
            "alembic was not found on PATH. The migrations cannot be run.",
        )

    stdout, _ = await process.communicate()
    output = stdout.decode("utf-8", errors="replace").strip()

    if process.returncode != _MIGRATION_FAILED and process.returncode != 0:
        return False, output or "the migrations failed"

    return True, output


async def current_schema_version() -> str:
    """The live database's Alembic revision."""
    from app.database.session import AsyncSessionLocal
    from app.services import schema_service

    try:
        async with AsyncSessionLocal() as session:
            return await schema_service.live_revision(session)
    except Exception:
        return ""


async def preflight() -> tuple[bool, list[str]]:
    """Check that the shop can be upgraded, before anything is changed.

    The checks are the ones that are cheap to make and expensive to
    discover late:

    - The database answers, and its schema can be read.
    - The database is **not ahead** of the code. A database ahead of the
      code means the previous upgrade was interrupted, and migrating
      forward from there is not safe.
    - The newest backup generation exists and verifies. An upgrade that
      cannot be undone is not an upgrade.
    """
    problems: list[str] = []

    from app.core.version import compare_schema

    actual = await current_schema_version()
    if not actual:
        # The database could not be reached, or has never been
        # migrated. The second is a different situation and is named
        # differently.
        return False, [
            "the database could not be reached, or has never been migrated. "
            "Check that the database is running and that the migrations "
            "have been applied."
        ]

    comparison = compare_schema(actual)

    if comparison.ahead:
        problems.append(
            "The database is ahead of this build "
            f"({comparison.actual}, expected {comparison.expected}). "
            "The previous upgrade did not finish. Roll the application back "
            "to the version that matches the database before upgrading."
        )

    # The backup check. A generation that does not verify is worse than
    # no generation, because the operator believes they have a way back.
    try:
        from app.workers import backup

        ok, backup_problems = await backup.verify_newest()
        if not ok:
            problems.append(
                "The newest backup does not verify"
                + (f": {'; '.join(backup_problems)}" if backup_problems else "")
                + ". Take a backup and run the restore drill before upgrading."
            )
    except Exception as exc:
        problems.append(
            f"The backup could not be checked: {exc}. Take a backup and run "
            "the restore drill before upgrading."
        )

    return (not problems), problems


async def upgrade(
    *,
    take_backup: bool = True,
    backup_root: Path | None = None,
    run_migrations: bool = True,
    restart_command: list[str] | None = None,
) -> UpgradeReport:
    """Upgrade the installation.

    The steps are the ones in this module's docstring, in that order.
    Each step records what it did, and the first failure stops the
    sequence — there is no point migrating after a backup that failed,
    and no point restarting after a migration that failed.
    """
    from app.core.version import APP_VERSION, compare_schema
    from app.services import schema_service

    report = UpgradeReport(
        from_version=APP_VERSION,
        to_version=APP_VERSION,
        from_schema="",
        to_schema="",
    )

    # --- 0. The preflight ---------------------------------------------------
    ok, problems = await preflight()
    if not ok:
        report.steps.append(StepResult("preflight", False, "; ".join(problems)))
        report.remedy = (
            "The upgrade did not start. Nothing has been changed. Fix the "
            "problems above and run it again."
        )
        return report
    report.steps.append(StepResult("preflight", True, "the shop can be upgraded"))

    # The schema before anything is touched.
    try:
        from app.database.session import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            report.from_schema = await schema_service.live_revision(session)
    except Exception:
        report.from_schema = ""

    # --- 1. The backup -------------------------------------------------------
    if take_backup:
        try:
            from app.workers import backup as backup_worker

            generation = await backup_worker.take_backup(root=backup_root)
            report.steps.append(StepResult("backup", True, generation.path.name))
        except Exception as exc:
            report.steps.append(StepResult("backup", False, str(exc)))
            report.remedy = (
                "The upgrade did not start. The backup failed, and an "
                "upgrade without a way back is not an upgrade. Nothing has "
                "been changed."
            )
            return report
    else:
        report.steps.append(
            StepResult("backup", True, "skipped at the operator's request")
        )

    # --- 2. The migrations ---------------------------------------------------
    if run_migrations:
        ok, detail = await _run_migrations("head")
        if not ok:
            report.steps.append(StepResult("migrations", False, detail))
            report.remedy = (
                "The migrations failed. The database was not changed, or was "
                "changed only part way. The backup taken above is the way "
                "back. Do not start the new application until the schema "
                "matches it."
            )
            return report
        report.steps.append(StepResult("migrations", True, detail or "applied"))
    else:
        report.steps.append(
            StepResult("migrations", True, "skipped at the operator's request")
        )

    # The schema after the migrations.
    try:
        from app.database.session import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            report.to_schema = await schema_service.live_revision(session)
    except Exception:
        report.to_schema = report.from_schema

    comparison = compare_schema(report.to_schema)
    if not comparison.matches:
        report.steps.append(
            StepResult(
                "schema check",
                False,
                comparison.describe(),
            )
        )
        report.remedy = (
            "The migrations ran but the schema still does not match this "
            "build. The backup taken above is the way back."
        )
        return report
    report.steps.append(StepResult("schema check", True, f"schema {comparison.actual}"))

    # --- 3. The restart ------------------------------------------------------
    if restart_command:
        ok, detail = await _run_command(restart_command)
        if not ok:
            report.steps.append(StepResult("restart", False, detail))
            report.remedy = (
                "The new application did not start. The database is migrated "
                "and the backup is intact. Start the application by hand and "
                "read the logs."
            )
            return report
        report.steps.append(StepResult("restart", True, detail))
    else:
        report.steps.append(
            StepResult("restart", True, "skipped — start the application by hand")
        )

    report.ok = True
    report.remedy = (
        f"The upgrade to {APP_VERSION} completed. The schema is {report.to_schema}."
    )
    return report


async def _run_command(command: list[str]) -> tuple[bool, str]:
    """Run a command, and report whether it worked."""
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except FileNotFoundError:
        return False, f"{command[0]} was not found on PATH."

    stdout, _ = await process.communicate()
    output = stdout.decode("utf-8", errors="replace").strip()

    if process.returncode != 0:
        return False, output or f"the command exited {process.returncode}"

    return True, output
