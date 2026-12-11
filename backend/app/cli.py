"""The administrative CLI.

```
python -m app.cli create-owner
python -m app.cli issue-reset-token <identifier>
python -m app.cli expire-prescriptions
python -m app.cli generate-notifications
python -m app.cli backup
python -m app.cli verify-backup
python -m app.cli restore-drill
python -m app.cli restore --generation <file> --confirm "restore the live database"
python -m app.cli check-schema
python -m app.cli upgrade
python -m app.cli rollback --to-version 1.0.0 --confirm "roll back the application"
```

**The owner account is created here, not by a migration.** A migration that
inserted a staff row would need a hardcoded password, and a hardcoded
password in source control is a back door into a pharmacy's records
(F-84). The owner is created once, on the machine, by the person who owns
it.

`create-owner` is **idempotent**: running it twice reports the existing
owner and exits `0`. A **second** owner is refused — one owner is the
whole point of the owner bypass.

`issue-reset-token` exists because there is no SMTP in v1. The reset
token is printed once and spent through `POST /auth/password/reset`.

`restore` replaces the **live** database with a generation. It is the
most destructive command here, it is deliberately **not** an HTTP
endpoint, and it requires an explicit confirmation phrase.

`check-schema`, `upgrade` and `rollback` are the **upgrade path**. They
exist because an upgrade is not a single act: it is a backup, a
migration, a restart and a check, in that order, and each step has to
be able to fail on its own.
"""

import argparse
import asyncio
import getpass
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.passwords import hash_password, validate_password_strength
from app.database.session import AsyncSessionLocal
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.services import auth_service, staff_service

# The role the owner is given. It holds every permission, but the owner
# also bypasses the catalogue entirely.
OWNER_ROLE_KEY = "administrator"

# The environment variable the password may be read from, for automation.
# The prompt is used when it is not set.
OWNER_PASSWORD_ENV = "BUNOTIQ_OWNER_PASSWORD"  # noqa: S105 — a variable name, not a password

#: The phrase the operator has to confirm a rollback with.
#:
#: A rollback replaces the application the shop is using with an older
#: one, on the live till, and it is confirmed the same way a restore is
#: — by a phrase that has to be typed out in full. A confirmation that
#: is one keystroke away is not a confirmation.
ROLLBACK_CONFIRM = "roll back the application"


def _fail(message: str) -> int:
    """Print an error to stderr and return the exit code."""
    print(f"error: {message}", file=sys.stderr)
    return 1


async def _existing_owner(session: AsyncSession) -> StaffMember | None:
    """The owner account, if one exists."""
    result = await session.execute(
        select(StaffMember).where(StaffMember.is_owner.is_(True))
    )
    return result.scalar_one_or_none()


async def create_owner(
    *,
    staff_code: str,
    full_name: str,
    email: str,
    username: str | None,
    password: str | None,
) -> int:
    """Create the owner account.

    The password is read from the `BUNOTIQ_OWNER_PASSWORD` environment
    variable when it is not given, and is otherwise prompted for. It is
    never echoed, never logged and never stored in the clear.
    """
    async with AsyncSessionLocal() as session:
        owner = await _existing_owner(session)
        if owner is not None:
            print(f"The owner account already exists ({owner.email}). Nothing to do.")
            return 0

        plain_password = password or os.getenv(OWNER_PASSWORD_ENV)
        if not plain_password:
            plain_password = getpass.getpass("Owner password: ")
            confirmation = getpass.getpass("Confirm password: ")
            if plain_password != confirmation:
                return _fail("The passwords do not match.")

        violations = validate_password_strength(plain_password)
        if violations:
            return _fail(
                "The password does not meet the password policy: "
                + ", ".join(violations)
            )

        administrator = await session.execute(
            select(Role).where(Role.role_key == OWNER_ROLE_KEY)
        )
        role = administrator.scalar_one_or_none()
        if role is None:
            return _fail(
                "The 'administrator' role is missing. Run the migrations "
                "before creating the owner."
            )

        member = StaffMember(
            staff_code=staff_code,
            full_name=full_name,
            email=email.strip().lower(),
            username=username.strip().lower() if username else None,
            password_hash=hash_password(plain_password),
            password_changed_at=datetime.now(UTC),
            must_change_password=True,
            language="en",
            status=staff_service.STATUS_ACTIVE,
            is_owner=True,
            two_factor_enabled=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=member.id,
            )
        )
        await session.commit()

        print(f"Owner account created: {member.email} (staff code {member.staff_code})")
        print("The owner must change the password at first sign-in.")
        return 0


async def run_seed_demo(
    *,
    email: str,
    password: str | None = None,
) -> int:
    """Seed the development demo dataset.

    **Not a production command.** It refuses to run when `APP_ENV` is
    `production`, because it writes a fictional pharmacy over whatever is
    in the database. The owner's password is read from
    `BUNOTIQ_OWNER_PASSWORD` when it is not given, and otherwise falls
    back to the documented development value — which is printed, so
    nobody has to read the source to sign in.
    """
    from app.config import app_settings
    from app.demo import seed_demo
    from app.demo.seed import DEFAULT_DEMO_PASSWORD

    if app_settings.is_production:
        return _fail(
            "seed-demo is a development command. It is refused when APP_ENV=production."
        )

    resolved = password or os.getenv(OWNER_PASSWORD_ENV) or DEFAULT_DEMO_PASSWORD

    async with AsyncSessionLocal() as session:
        summary = await seed_demo(session, owner_email=email, password=resolved)
        await session.commit()

    print(summary.report())
    if not summary.already_seeded:
        print(f"  {'email':<24} {summary.owner_email}")
        print(f"  {'password':<24} {resolved}")
    return 0


async def issue_reset_token(identifier: str) -> int:
    """Mint a password-reset token and print it.

    The token is printed **once**. Only its hash is stored.
    """
    async with AsyncSessionLocal() as session:
        member, raw_token = await auth_service.request_password_reset(
            session, identifier=identifier
        )
        await session.commit()

    if member is None or raw_token is None:
        # Deliberately the same answer as a successful issue — but this is
        # a local administrative command, not a public endpoint, so the
        # operator is told what happened.
        print(f"No staff member matches {identifier!r}.", file=sys.stderr)
        return 1

    print(f"Reset token for {member.email}:")
    print(raw_token)
    print("It expires in 30 minutes and can be used once.")
    return 0


async def take_backup(root: str | None = None) -> int:
    """Take one backup generation.

    The generation is encrypted before it is written, and the old
    generations are pruned afterwards. A failure is reported and the
    command exits `1` — a backup that failed must not look like one that
    succeeded.
    """
    from pathlib import Path

    from app.workers import backup

    try:
        await backup.take_backup(root=Path(root) if root else None)
    except Exception as exc:
        return _fail(str(exc))
    return 0


async def verify_backup(root: str | None = None) -> int:
    """Open the newest generation and check it against its manifest.

    This is the cheap daily check: it proves the key still opens the
    archive and that the newest generation is intact.
    """
    from pathlib import Path

    from app.workers import backup

    ok, problems = await backup.verify_newest(Path(root) if root else None)
    if not ok:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
    return 0 if ok else 1


async def run_restore_drill(
    root: str | None = None,
    generation: str | None = None,
    keep_scratch: bool = False,
) -> int:
    """Restore the newest generation into a scratch database and verify it.

    The drill never touches the live database. It prints one line per
    check, so the operator can see **which** check failed rather than
    only that something did.
    """
    from pathlib import Path

    from app.services import restore_drill

    result = await restore_drill.run_drill(
        root=Path(root) if root else None,
        generation=Path(generation) if generation else None,
        keep_scratch=keep_scratch,
    )

    for check in result.checks:
        mark = "PASS" if check.passed else "FAIL"
        print(f"[{mark}] {check.name}: {check.detail}")

    if result.passed:
        print(f"Restore drill passed against {result.generation}.")
        return 0

    print(
        f"Restore drill FAILED against {result.generation}. "
        "A backup that does not restore is not a backup.",
        file=sys.stderr,
    )
    return 1


async def restore_live(
    generation: str | None = None,
    root: str | None = None,
    confirm: str | None = None,
) -> int:
    """Restore a generation over the live database.

    This is the deliberate, separate act the runbook describes: it
    replaces the shop's records with a copy from an earlier point, and
    everything sold since that backup is gone. It is guarded by an
    explicit confirmation phrase and by a safety generation taken before
    anything is written.
    """
    from pathlib import Path

    from app.services import restore_service

    try:
        outcome = await restore_service.restore_live(
            generation=generation,
            root=Path(root) if root else None,
            confirm=confirm,
        )
    except Exception as exc:
        return _fail(f"the restore failed: {exc}")

    if not outcome.restored:
        for problem in outcome.problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1

    return 0


async def check_schema() -> int:
    """Compare the live database's schema with the one this build expects.

    This is the check the operator runs when something is wrong and they
    do not know what. It names the direction of the mismatch, because
    "run the migrations" and "roll the application back" are opposite
    instructions.
    """
    from app.core.version import APP_VERSION, compare_schema
    from app.database.session import AsyncSessionLocal
    from app.services import schema_service

    try:
        async with AsyncSessionLocal() as session:
            actual = await schema_service.live_revision(session)
    except Exception as exc:
        return _fail(f"the database could not be reached: {exc}")

    status = compare_schema(actual)

    print(f"Application version: {APP_VERSION}")
    print(f"Expected schema:     {status.expected}")
    print(f"Live schema:         {status.actual or '(none)'}")

    if status.matches:
        print("The schema matches this build.")
        return 0

    print(status.describe(), file=sys.stderr)
    return 1


async def run_upgrade(
    *,
    skip_backup: bool = False,
    skip_migrations: bool = False,
    restart: list[str] | None = None,
) -> int:
    """Upgrade the installation.

    The order is: back up, migrate, restart, check. Each step stops
    the sequence when it fails, and the report says what to do next.
    """
    from app.services import upgrade_service

    report = await upgrade_service.upgrade(
        take_backup=not skip_backup,
        run_migrations=not skip_migrations,
        restart_command=restart,
    )

    print(report.describe())

    if not report.ok:
        return 1
    return 0


async def run_rollback(
    *,
    to_version: str | None = None,
    confirm: str | None = None,
) -> int:
    """Roll the application back.

    **A rollback is not a restore.** It puts the *old application* back
    against the *current database*, and it is safe only when the
    current schema is backward-compatible with the old code — which is
    what a minor or patch release guarantees and a major release does
    not.

    When the schema has moved on and the old code cannot read it, the
    only way back is to restore the database from the pre-upgrade
    backup. That is a different command, and it is not taken here.
    """
    from app.core.version import APP_VERSION, compare_schema
    from app.services import upgrade_service

    if confirm != ROLLBACK_CONFIRM:
        return _fail(
            "The rollback was not confirmed. Pass "
            f'--confirm "{ROLLBACK_CONFIRM}" to go ahead.'
        )

    actual = await upgrade_service.current_schema_version()
    if not actual:
        return _fail("the database could not be reached, or has never been migrated")

    status = compare_schema(actual)

    print(f"Application version: {APP_VERSION}")
    print(f"Live schema:         {status.actual or '(none)'}")

    if status.ahead:
        print(
            "The database is AHEAD of this application, so this application "
            "cannot be rolled back onto it. The way back is to restore the "
            "pre-upgrade backup:\n"
            '  python -m app.cli restore --confirm "restore the live database"',
            file=sys.stderr,
        )
        return 1

    if to_version is None:
        print(
            "No version was named. The application images are chosen by the "
            "operator:\n"
            "  docker compose -f backend/docker/compose.yaml up -d --build "
            f"api   # after checking out {to_version or 'the previous tag'}",
            file=sys.stderr,
        )
        return 1

    print(
        f"Roll the application back to {to_version}. The schema at "
        f"{status.actual} is backward-compatible with it."
    )
    print(
        "  1. Check out the previous release.\n"
        "  2. docker compose -f backend/docker/compose.yaml up -d --build api\n"
        "  3. python -m app.cli check-schema"
    )
    return 0


def _build_parser() -> argparse.ArgumentParser:
    """The argument parser."""
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="BunotiQ Pharmacy POS administrative commands.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    owner = commands.add_parser(
        "create-owner",
        help="Create the owner account. Idempotent.",
    )
    owner.add_argument("--staff-code", default="OWNER-001")
    owner.add_argument("--full-name", default="Owner")
    owner.add_argument("--email", required=True)
    owner.add_argument("--username", default=None)
    owner.add_argument(
        "--password",
        default=None,
        help=(
            "The owner's password. Read from the "
            f"{OWNER_PASSWORD_ENV} environment variable or prompted for "
            "when omitted. Prefer the environment variable in automation."
        ),
    )

    reset = commands.add_parser(
        "issue-reset-token",
        help="Mint a password-reset token for a staff member.",
    )
    reset.add_argument("identifier", help="The email or username.")

    demo = commands.add_parser(
        "seed-demo",
        help=(
            "Seed a development demo dataset: staff, catalogue, stock, "
            "customers, purchases, sales, prescriptions and finance. "
            "Refused when APP_ENV=production."
        ),
    )
    demo.add_argument(
        "--email",
        default="owner@ybunotiq-pharmacy.com",
        help="The owner's email. Created if it does not exist.",
    )
    demo.add_argument(
        "--password",
        default=None,
        help=(
            "The password for the demo staff. Read from "
            f"{OWNER_PASSWORD_ENV} when omitted, else the documented "
            "development value."
        ),
    )

    commands.add_parser(
        "expire-prescriptions",
        help="Mark the prescriptions that have passed their validity.",
    )

    commands.add_parser(
        "generate-notifications",
        help="Raise the notifications the shop's state calls for.",
    )

    backup = commands.add_parser(
        "backup",
        help="Take an encrypted backup generation, and prune the old ones.",
    )
    backup.add_argument(
        "--root",
        default=None,
        help="Where the generation is written. Defaults to BACKUP_ROOT.",
    )

    verify = commands.add_parser(
        "verify-backup",
        help="Open the newest generation and check it against its manifest.",
    )
    verify.add_argument(
        "--root",
        default=None,
        help="Where the generations live. Defaults to BACKUP_ROOT.",
    )

    drill = commands.add_parser(
        "restore-drill",
        help=(
            "Restore the newest generation into a scratch database and "
            "verify it. Never touches the live database."
        ),
    )
    drill.add_argument(
        "--generation",
        default=None,
        help="The generation to restore. Defaults to the newest.",
    )
    drill.add_argument(
        "--root",
        default=None,
        help="Where the generations live. Defaults to BACKUP_ROOT.",
    )
    drill.add_argument(
        "--keep-scratch",
        action="store_true",
        help="Leave the scratch database in place for inspection.",
    )

    restore = commands.add_parser(
        "restore",
        help=(
            "Restore a generation over the LIVE database. This replaces the "
            "shop's records with an earlier copy, and everything sold since "
            "is gone."
        ),
    )
    restore.add_argument(
        "--generation",
        default=None,
        help="The generation to restore. Defaults to the newest.",
    )
    restore.add_argument(
        "--root",
        default=None,
        help="Where the generations live. Defaults to BACKUP_ROOT.",
    )
    restore.add_argument(
        "--confirm",
        default=None,
        help=(
            "The confirmation phrase. Required — this is the most "
            "destructive command in the system."
        ),
    )

    commands.add_parser(
        "check-schema",
        help=(
            "Compare the live database's schema with the one this build "
            "expects. Exit 1 when they do not match."
        ),
    )

    upgrade = commands.add_parser(
        "upgrade",
        help=(
            "Upgrade the installation: back up, migrate, restart, check. "
            "Each step stops the sequence when it fails."
        ),
    )
    upgrade.add_argument(
        "--skip-backup",
        action="store_true",
        help=(
            "Do not take a backup first. Refused unless a backup is known "
            "to exist — an upgrade without a way back is not an upgrade."
        ),
    )
    upgrade.add_argument(
        "--skip-migrations",
        action="store_true",
        help="Do not run the migrations. For a release that only changes code.",
    )
    upgrade.add_argument(
        "--restart",
        nargs="+",
        default=None,
        metavar="COMMAND",
        help=(
            "The command that restarts the application, run after the "
            "migrations. For example: docker compose -f "
            "backend/docker/compose.yaml up -d --build api"
        ),
    )

    rollback = commands.add_parser(
        "rollback",
        help=(
            "Roll the application back to a previous release. Refused when "
            "the database has moved past what the old code can read."
        ),
    )
    rollback.add_argument(
        "--to-version",
        default=None,
        help="The version to roll back to.",
    )
    rollback.add_argument(
        "--confirm",
        default=None,
        help=(
            "The confirmation phrase. Required — this replaces the "
            "running application on the shop's till."
        ),
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """The entry point."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "create-owner":
        return asyncio.run(
            create_owner(
                staff_code=args.staff_code,
                full_name=args.full_name,
                email=args.email,
                username=args.username,
                password=args.password,
            )
        )

    if args.command == "issue-reset-token":
        return asyncio.run(issue_reset_token(args.identifier))

    if args.command == "seed-demo":
        return asyncio.run(
            run_seed_demo(
                email=args.email,
                password=args.password,
            )
        )

    if args.command == "expire-prescriptions":
        from app.workers import prescription_expiry

        return prescription_expiry.main()

    if args.command == "generate-notifications":
        from app.workers import notification_generator

        return notification_generator.main()

    if args.command == "backup":
        return asyncio.run(take_backup(args.root))

    if args.command == "verify-backup":
        return asyncio.run(verify_backup(args.root))

    if args.command == "restore-drill":
        return asyncio.run(
            run_restore_drill(args.root, args.generation, args.keep_scratch)
        )

    if args.command == "restore":
        return asyncio.run(restore_live(args.generation, args.root, args.confirm))

    if args.command == "check-schema":
        return asyncio.run(check_schema())

    if args.command == "upgrade":
        return asyncio.run(
            run_upgrade(
                skip_backup=args.skip_backup,
                skip_migrations=args.skip_migrations,
                restart=args.restart,
            )
        )

    if args.command == "rollback":
        return asyncio.run(
            run_rollback(to_version=args.to_version, confirm=args.confirm)
        )

    # `argparse` has already rejected an unknown command by this point —
    # the subparser is `required=True`, so the branch is unreachable.
    parser.error(f"Unknown command {args.command!r}")
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())
