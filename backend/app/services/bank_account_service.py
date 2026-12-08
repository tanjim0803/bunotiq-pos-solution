"""The shop's bank accounts.

The account the shop's customers pay into, and the account printed on
an invoice. This module is the only thing that writes to the
`bank_accounts` table.

Four rules govern it, and each exists because the alternative loses
paper or loses money:

- **One default at a time.** The shop may hold several accounts — a
  current account and a savings account, or an account for
  collections — but exactly one of them is **the** account printed on
  the invoice. Setting a new default **demotes the old one in the same
  transaction**, so the printed default is never ambiguous. The table's
  partial unique index (`uq_bank_accounts_one_default`) makes the same
  promise in the database.

- **A deleted account is soft-deleted, never removed.** The bank
  details appear on an invoice, and an invoice is paper that has
  already been handed to a customer. A hard delete would leave that
  paper pointing at an account that no longer exists, and the shop
  would be unable to answer "which account did we print on that
  invoice?". So a delete sets `deleted_at` and the row survives.

- **A retired account releases the default.** The shop's printed
  default must be an account it can actually print, so a deleted or
  deactivated account cannot stay the default — the partial unique
  index only covers the live accounts, and the service keeps the two in
  step.

- **The account number is the account.** It is a **string**, because a
  bank account number may carry leading zeros, and a leading zero
  dropped by an integer round-trip is an account that no longer
  exists.

**Nothing is invented.** The table starts empty and the service never
seeds a row: the shop's banking details are the owner's to type in,
and a seeded account number would put a stranger's bank details on a
pharmacy's invoice.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.bank_accounts import BankAccount


class _Unset:
    """The marker for "this field was not sent".

    **Three states, not two.** A `PATCH` has to express "leave it
    alone", "change it to this" and "clear it". `None` cannot carry
    all three: it is the natural value for "clear it", so it cannot
    also mean "leave it alone" without a second marker.

    A browser sends `""` for a field the operator emptied, so `""` is
    the *wire* form of "clear it" — the schema keeps it as `""` and
    the service turns it into `NULL`.
    """

    def __repr__(self) -> str:  # pragma: no cover — debugging aid
        return "<unset>"


#: The value that means "this field was not sent".
UNSET = _Unset()


def bank_account_payload(account: BankAccount) -> dict[str, Any]:
    """One account, as the wire sees it.

    The account number and the routing number are carried **whole**:
    the owner typed them in and needs to read them back to check them
    against the bank's own paper. They are redacted from the **logs**
    (`REDACTED_KEYS`), not from the owner.
    """
    return account.as_dict()


async def list_bank_accounts(
    session: AsyncSession,
    *,
    include_inactive: bool = False,
) -> list[BankAccount]:
    """The shop's bank accounts, the default first.

    **Deleted accounts are never listed.** A retired account is not
    gone — it survives so that a printed invoice keeps its reference —
    but it is not one of the shop's accounts any more, and an operator
    looking at the list is looking at what they can use.

    An **inactive** account is a different case: it is still the
    shop's account, but it is not one they take payments into. It is
    listed only when the caller asks for it.
    """
    query = select(BankAccount).where(BankAccount.deleted_at.is_(None))

    if not include_inactive:
        query = query.where(BankAccount.is_active.is_(True))

    result = await session.execute(
        query.order_by(
            BankAccount.is_default.desc(),
            BankAccount.is_active.desc(),
            BankAccount.bank_name,
            BankAccount.account_name,
        )
    )
    return list(result.scalars().all())


async def get_bank_account(session: AsyncSession, account_id: uuid.UUID) -> BankAccount:
    """One bank account, or `404 bank_account.not_found`.

    A **deleted** account is not found: it survives for the paper that
    references it, but it is not one of the shop's accounts, and a
    `PATCH` that could reach it would be a `PATCH` that could revive a
    retired account by accident.
    """
    account = (
        await session.execute(
            select(BankAccount).where(
                BankAccount.id == account_id,
                BankAccount.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()

    if account is None:
        raise ApiError(
            "bank_account.not_found",
            "That bank account does not exist.",
            params={"bank_account_id": str(account_id)},
        )

    return account


async def create_bank_account(
    session: AsyncSession,
    *,
    bank_name: str,
    account_name: str,
    account_number: str,
    routing_number: str | None = None,
    branch: str | None = None,
    is_default: bool = False,
) -> BankAccount:
    """Add a bank account.

    **A new default demotes the previous one in the same transaction**,
    rather than refusing the create — the shop is changing which
    account is printed, and refusing would leave the old one in force
    while the operator believed they had changed it.
    """
    if is_default:
        await _clear_default(session)

    account = BankAccount(
        bank_name=bank_name.strip(),
        account_name=account_name.strip(),
        account_number=account_number.strip(),
        routing_number=routing_number.strip() if routing_number else None,
        branch=branch.strip() if branch else None,
        is_default=is_default,
        is_active=True,
    )
    session.add(account)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch
    # them.
    await session.refresh(account)
    return account


async def update_bank_account(
    session: AsyncSession,
    account: BankAccount,
    *,
    bank_name: str | _Unset | None = UNSET,
    account_name: str | _Unset | None = UNSET,
    account_number: str | _Unset | None = UNSET,
    routing_number: str | _Unset | None = UNSET,
    branch: str | _Unset | None = UNSET,
    is_default: bool | _Unset | None = UNSET,
    is_active: bool | _Unset | None = UNSET,
) -> BankAccount:
    """Change a bank account.

    **An omitted field is left alone.** A `PATCH` that sent `null` for
    everything would wipe the account number because somebody
    corrected the branch.

    **An empty string clears an optional field.** A browser sends `""`
    for a field the operator emptied, not `null`, so `""` is stored as
    `NULL` for `routing_number` and `branch`. The three required fields
    are refused at the edge rather than stored as `NULL` and blowing up
    on the `NOT NULL` constraint with a generic error.
    """
    if not isinstance(bank_name, _Unset):
        account.bank_name = (bank_name or "").strip()

    if not isinstance(account_name, _Unset):
        account.account_name = (account_name or "").strip()

    if not isinstance(account_number, _Unset):
        account.account_number = (account_number or "").strip()

    if not isinstance(routing_number, _Unset):
        account.routing_number = (routing_number or "").strip() or None

    if not isinstance(branch, _Unset):
        account.branch = (branch or "").strip() or None

    if not isinstance(is_active, _Unset) and is_active != account.is_active:
        account.is_active = bool(is_active)
        if not is_active:
            # A retired account releases the default — the shop's
            # printed default must be an account it can actually print.
            account.is_default = False

    if not isinstance(is_default, _Unset):
        if is_default:
            if not account.is_active:
                raise ApiError(
                    "bank_account.inactive",
                    "An account that is not in use cannot be the default. "
                    "Put it back in use first.",
                    params={"bank_account_id": str(account.id)},
                )
            # Demote the current default in the same transaction, so
            # there is never more than one.
            await _clear_default(session, exclude_id=account.id)
            account.is_default = True
        else:
            account.is_default = False

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on
    # the UPDATE and would lazy-load it later — outside the greenlet,
    # which raises `MissingGreenlet`. Refresh here, while the session
    # is still usable.
    await session.refresh(account)
    return account


async def delete_bank_account(session: AsyncSession, account: BankAccount) -> None:
    """Retire a bank account.

    **The row survives.** The account is soft-deleted: `deleted_at` is
    set, the account is deactivated, and it releases the default. The
    bank details appear on an invoice, and an invoice is paper that
    has already been handed to a customer — a hard delete would leave
    that paper pointing at an account that no longer exists.
    """
    account.deleted_at = datetime.now(UTC)
    account.is_active = False
    account.is_default = False

    await session.flush()


async def _clear_default(
    session: AsyncSession, *, exclude_id: uuid.UUID | None = None
) -> None:
    """Clear the default flag from every live account that holds it."""
    query = update(BankAccount).where(
        BankAccount.is_default.is_(True),
        BankAccount.deleted_at.is_(None),
    )
    if exclude_id is not None:
        query = query.where(BankAccount.id != exclude_id)

    await session.execute(query.values(is_default=False))
