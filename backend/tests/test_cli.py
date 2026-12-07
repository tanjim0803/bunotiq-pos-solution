"""The administrative CLI.

The rules under test:

- the owner is created by the **CLI**, never by a migration — a
  migration would need a hardcoded password, and a hardcoded password in
  source control is a back door into a pharmacy's records (F-84),
- the owner is created **once** — a second owner is refused, because one
  owner is the whole point of the owner bypass,
- a weak password is refused,
- `issue-reset-token` prints the raw token **once**; only its hash is
  stored.

**There can only ever be one owner**, so the `no_existing_owner` fixture
demotes any owner before each test. Without it the owner-creating tests
would depend on whether the database already had one.

The owner is **demoted, not deleted**. A staff member who created a sale,
a purchase order or a prescription cannot be deleted: those foreign keys
are `RESTRICT`, deliberately, because a record of what happened must
never lose the person who did it — and the dispensing rows are
append-only, so they cannot be deleted either.
"""

import uuid

import pytest
from sqlalchemy import select, update

from app.core.passwords import hash_password, verify_password
from app.database.session import AsyncSessionLocal
from app.models.staff_members import StaffMember
from app.models.staff_password_resets import StaffPasswordReset

#: A password that satisfies the default policy.
STRONG_PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture

#: A password that does not.
WEAK_PASSWORD = "short"  # noqa: S105 — a test fixture


@pytest.fixture(autouse=True)
async def no_existing_owner() -> None:
    """Make sure there is no owner account, so the CLI starts known.

    There can only ever be one owner, so the owner-creating tests would
    otherwise depend on whether the database already had one — which is
    not something a test should depend on.

    **The owner is demoted, not deleted.** A staff member who created a
    sale, a purchase order or a prescription cannot be deleted: those
    foreign keys are `RESTRICT`, deliberately, because a record of what
    happened must never lose the person who did it — and the dispensing
    rows are **append-only**, so they cannot be deleted either.

    Demoting leaves the history intact and still gives the CLI the
    "there is no owner" state it needs.
    """
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(StaffMember)
            .where(StaffMember.is_owner.is_(True))
            .values(is_owner=False)
        )
        await session.commit()


async def _find_member(email: str) -> StaffMember | None:
    """The member with an email, if there is one."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(StaffMember).where(StaffMember.email == email.lower())
        )
        return result.scalar_one_or_none()


async def _create_owner(email: str, password: str = STRONG_PASSWORD) -> int:
    """Run `create-owner` for a unique address."""
    from app.cli import create_owner

    return await create_owner(
        staff_code=f"CLI-{uuid.uuid4().hex[:8]}",
        full_name="CLI Owner",
        email=email,
        username=None,
        password=password,
    )


async def test_creating_an_owner_makes_an_owner_account() -> None:
    """The CLI creates the owner."""
    email = f"cli-owner-{uuid.uuid4().hex[:12]}@bunotiq.test"

    code = await _create_owner(email)

    assert code == 0

    member = await _find_member(email)
    assert member is not None
    assert member.is_owner is True
    assert member.must_change_password is True
    assert member.status == "active"


async def test_the_owner_password_is_hashed() -> None:
    """The password is never stored in the clear."""
    email = f"cli-hash-{uuid.uuid4().hex[:12]}@bunotiq.test"

    await _create_owner(email)

    member = await _find_member(email)
    assert member is not None
    assert member.password_hash != STRONG_PASSWORD
    assert verify_password(member.password_hash, STRONG_PASSWORD)


async def test_a_second_owner_is_refused() -> None:
    """One owner is the whole point of the owner bypass."""
    first = f"cli-first-{uuid.uuid4().hex[:12]}@bunotiq.test"
    second = f"cli-second-{uuid.uuid4().hex[:12]}@bunotiq.test"

    assert await _create_owner(first) == 0
    assert await _find_member(first) is not None

    code = await _create_owner(second)

    # Either the run was refused outright, or it found the existing owner
    # and did nothing. Both are correct; creating a *second* owner is not.
    assert code in {0, 1}
    assert await _find_member(second) is None


async def test_a_weak_password_is_refused() -> None:
    """The password policy is enforced at creation, not at first sign-in."""
    email = f"cli-weak-{uuid.uuid4().hex[:12]}@bunotiq.test"

    code = await _create_owner(email, password=WEAK_PASSWORD)

    assert code == 1
    assert await _find_member(email) is None


async def test_the_owner_is_given_the_administrator_role() -> None:
    """The owner holds the administrator role as well as the bypass."""
    from app.models.roles import Role
    from app.models.staff_roles import StaffRole

    email = f"cli-role-{uuid.uuid4().hex[:12]}@bunotiq.test"

    await _create_owner(email)

    member = await _find_member(email)
    assert member is not None

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == "administrator"))
        ).scalar_one()
        assignment = (
            await session.execute(
                select(StaffRole).where(StaffRole.staff_member_id == member.id)
            )
        ).scalar_one()
        assert assignment.role_id == role.id


async def test_issuing_a_reset_token_prints_it_once(capsys) -> None:
    """The raw token is printed; only the hash is stored."""
    from app.cli import issue_reset_token

    email = f"cli-reset-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"CLI-{uuid.uuid4().hex[:8]}",
            full_name="Reset Staff",
            email=email,
            password_hash=hash_password(STRONG_PASSWORD),
            language="en",
            status="active",
            notification_preferences={},
        )
        session.add(member)
        await session.commit()
        member_id = member.id

    assert await issue_reset_token(email) == 0

    printed = capsys.readouterr().out
    assert email in printed

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(StaffPasswordReset).where(
                StaffPasswordReset.staff_member_id == member_id
            )
        )
        row = result.scalar_one()
        assert row.token_hash
        # The raw token is on the console, not in the database.
        assert row.token_hash not in printed


async def test_issuing_a_reset_token_for_an_unknown_identifier_fails() -> None:
    """An unknown identifier is an error, not a crash."""
    from app.cli import issue_reset_token

    identifier = f"cli-nobody-{uuid.uuid4().hex[:12]}@bunotiq.test"

    assert await issue_reset_token(identifier) == 1


async def test_the_parser_rejects_an_unknown_command() -> None:
    """An unknown command is a usage error."""
    from app.cli import main

    with pytest.raises(SystemExit) as error:
        main(["not-a-command"])

    assert error.value.code != 0


def test_the_password_can_come_from_the_environment() -> None:
    """Automation sets `BUNOTIQ_OWNER_PASSWORD` rather than passing it."""
    from app.cli import OWNER_PASSWORD_ENV

    assert OWNER_PASSWORD_ENV == "BUNOTIQ_OWNER_PASSWORD"  # noqa: S105 — a name


class TestTheBackupCommands:
    """The backup commands exist, and they refuse when they cannot work.

    The commands are how the shop's cron runs the backup, so the parser
    has to know about them. What is checked here is the **refusal**: a
    backup that cannot be encrypted must fail rather than write an
    unencrypted archive.
    """

    def test_the_parser_knows_the_backup_command(self) -> None:
        """`backup` is a command."""
        from app.cli import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["backup"])

        assert args.command == "backup"

    def test_the_parser_knows_the_restore_drill_command(self) -> None:
        """`restore-drill` is a command."""
        from app.cli import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["restore-drill"])

        assert args.command == "restore-drill"

    def test_the_parser_knows_the_verify_command(self) -> None:
        """`verify-backup` is a command."""
        from app.cli import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["verify-backup"])

        assert args.command == "verify-backup"

    async def test_the_backup_refuses_without_an_encryption_key(
        self, monkeypatch, tmp_path, capsys
    ) -> None:
        """No key means no backup.

        An unencrypted archive of patient records is not an acceptable
        resting place, so the command fails loudly rather than writing
        one.
        """
        from app.cli import take_backup
        from app.services import backup_service

        monkeypatch.setattr(
            backup_service.backup_settings, "BACKUP_ENCRYPTION_KEY", None
        )

        code = await take_backup(str(tmp_path))

        assert code == 1
        assert "BACKUP_ENCRYPTION_KEY" in capsys.readouterr().err

    async def test_the_verify_command_fails_with_no_generations(
        self, monkeypatch, tmp_path
    ) -> None:
        """Verifying nothing is a failure, not a success."""
        from app.cli import verify_backup

        code = await verify_backup(str(tmp_path))

        assert code == 1

    async def test_the_drill_command_fails_with_no_generations(
        self, monkeypatch, tmp_path
    ) -> None:
        """A drill with nothing to restore is a failure."""
        from app.cli import run_restore_drill

        code = await run_restore_drill(str(tmp_path))

        assert code == 1
