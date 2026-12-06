"""The administrative CLI.

```
python -m app.cli create-owner
python -m app.cli issue-reset-token <identifier>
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

    commands.add_parser(
        "expire-prescriptions",
        help="Mark the prescriptions that have passed their validity.",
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

    if args.command == "expire-prescriptions":
        from app.workers import prescription_expiry

        return prescription_expiry.main()

    # `argparse` has already rejected an unknown command by this point —
    # the subparser is `required=True`, so the branch is unreachable.
    parser.error(f"Unknown command {args.command!r}")
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())
