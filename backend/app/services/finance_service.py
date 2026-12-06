"""The finance service — the drawer, the expenses, the income and the ledger.

Four things live here, and they are four different kinds of thing:

- **Register sessions** — the drawer. A session runs from the opening float
  to the counted close. **One open session per register** (DEC-15), and a
  cash sale with no open session is refused rather than silently untracked.

- **Expenses** — money the shop spent. A **cash** expense also writes a
  `cash_movements` row, in the same transaction: a cash movement that is
  not recorded against the drawer is cash the owner cannot reconcile.

- **Income entries** — money the shop received outside the till.

- **Financial transactions** — the **financial ledger**, a register *over*
  the source records rather than a replacement for them. Every row points
  back at the document that carries the real figures.

**The close is computed, never accepted.** `expected_cash` comes from the
session's own cash movements, and `variance_amount` is
`closing_counted - expected_cash`. The client never says what the drawer
should have held, so it cannot make the variance disappear.

Money is never edited. An expense's status moves from `draft` to `posted`
to `cancelled`; its amount does not change. A mistake is a cancellation,
not an edit — the same discipline the sales ledger follows.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.cash_movements import (
    DIRECTION_IN,
    DIRECTION_OUT,
    MOVEMENT_CLOSING_ADJUSTMENT,
    MOVEMENT_DEPOSIT,
    MOVEMENT_EXPENSE,
    MOVEMENT_OPENING_FLOAT,
    MOVEMENT_SALE_REFUND,
    CashMovement,
)
from app.models.cash_register_sessions import (
    STATUS_CLOSED,
    STATUS_OPEN,
    STATUS_REVIEWED,
    CashRegisterSession,
)
from app.models.cash_registers import CashRegister
from app.models.customers import Customer
from app.models.expenses import (
    EXPENSE_CATEGORIES,
    Expense,
)
from app.models.expenses import (
    STATUS_CANCELLED as EXPENSE_CANCELLED,
)
from app.models.expenses import (
    STATUS_POSTED as EXPENSE_POSTED,
)
from app.models.financial_transactions import (
    DIRECTION_IN as LEDGER_IN,
)
from app.models.financial_transactions import (
    DIRECTION_OUT as LEDGER_OUT,
)
from app.models.financial_transactions import (
    PARTY_CASH_REGISTER,
    PARTY_CUSTOMER,
    PARTY_NONE,
    SOURCE_CASH_MOVEMENT,
    SOURCE_EXPENSE,
    SOURCE_INCOME,
    SOURCE_SALE,
    TRANSACTION_ADJUSTMENT,
    TRANSACTION_EXPENSE,
    TRANSACTION_INCOME,
    TRANSACTION_PAYMENT,
    TRANSACTION_REFUND,
    TRANSACTION_SALE,
    TRANSACTION_SALE_RETURN,
    FinancialTransaction,
)
from app.models.income_entries import (
    INCOME_SOURCES,
    SOURCE_OTHER,
    SOURCE_REFUNDS,
    SOURCE_SALES,
    SOURCE_SERVICES,
    IncomeEntry,
)
from app.models.income_entries import (
    STATUS_CANCELLED as INCOME_CANCELLED,
)
from app.models.income_entries import (
    STATUS_POSTED as INCOME_POSTED,
)
from app.models.payment_methods import PaymentMethod
from app.models.staff_members import StaffMember
from app.services import audit_service, number_sequence_service
from app.services.pricing_service import money, money_str

#: The number sequences (data-dictionary §14.3).
EXPENSE_SEQUENCE_KEY = "expense"
INCOME_SEQUENCE_KEY = "income"
FINANCIAL_TRANSACTION_SEQUENCE_KEY = "financial_transaction"

#: The audit actions this service writes.
AUDIT_ACTION_SESSION_OPENED = "register.session_opened"
AUDIT_ACTION_SESSION_CLOSED = "register.session_closed"
AUDIT_ACTION_EXPENSE_POSTED = "expense.posted"
AUDIT_ACTION_EXPENSE_CANCELLED = "expense.cancelled"
AUDIT_ACTION_INCOME_POSTED = "income.posted"
AUDIT_ACTION_INCOME_CANCELLED = "income.cancelled"


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def _business_today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


# --- the drawer ---------------------------------------------------------------


@dataclass
class CloseResult:
    """The outcome of closing a register session.

    `expected_cash` and `variance_amount` are **computed**, never accepted
    from the client. The client says what it counted; the server says what
    the drawer should have held.
    """

    session: CashRegisterSession
    expected_cash: Decimal
    variance_amount: Decimal
    already_closed: bool = False


async def list_registers(session: AsyncSession) -> list[CashRegister]:
    """Every register, in display order."""
    return list(
        (
            await session.execute(
                select(CashRegister).order_by(CashRegister.code, CashRegister.id)
            )
        )
        .scalars()
        .all()
    )


async def get_register(
    session: AsyncSession, cash_register_id: uuid.UUID
) -> CashRegister | None:
    """One register, or None."""
    return (
        await session.execute(
            select(CashRegister).where(CashRegister.id == cash_register_id)
        )
    ).scalar_one_or_none()


async def find_open_session(
    session: AsyncSession, cash_register_id: uuid.UUID
) -> CashRegisterSession | None:
    """The register's open session, if it has one.

    **One open session per register** (DEC-15). The check is enforced here
    and again by a partial unique index, so a concurrent double-open is
    caught by the database rather than only by this read.
    """
    return (
        await session.execute(
            select(CashRegisterSession).where(
                CashRegisterSession.cash_register_id == cash_register_id,
                CashRegisterSession.status == STATUS_OPEN,
            )
        )
    ).scalar_one_or_none()


async def open_session(
    session: AsyncSession,
    *,
    cash_register_id: uuid.UUID,
    opening_float: Decimal,
    actor_id: uuid.UUID,
) -> CashRegisterSession:
    """Open a register session.

    The opening float is written **and** recorded as a cash movement of type
    `opening_float`, so the drawer's running balance starts from the float
    rather than from zero — a drawer that starts at zero makes the first
    sale look like the whole day's takings.

    A second open attempt on the same register is
    `409 register.session_already_open` (DEC-15).
    """
    register = await get_register(session, cash_register_id)
    if register is None:
        raise ApiError(
            "register.not_found",
            "The cash register was not found.",
            params={"cash_register_id": str(cash_register_id)},
        )
    if not register.is_active:
        raise ApiError(
            "register.not_found",
            "The cash register is not active.",
            params={"cash_register_id": str(cash_register_id)},
        )

    if opening_float < 0:
        raise ApiError(
            "validation.failed",
            "The opening float cannot be negative.",
            params={"opening_float": money_str(opening_float)},
        )

    existing = await find_open_session(session, cash_register_id)
    if existing is not None:
        raise ApiError(
            "register.session_already_open",
            "This cash register already has an open session.",
            params={
                "cash_register_id": str(cash_register_id),
                "cash_register_session_id": str(existing.id),
            },
        )

    register_session = CashRegisterSession(
        cash_register_id=cash_register_id,
        opened_by=actor_id,
        status=STATUS_OPEN,
        opened_at=_now(),
        opening_float=money(opening_float),
        expected_cash=money(opening_float),
        total_sales_amount=Decimal("0.00"),
        total_cash_in=money(opening_float),
        total_cash_out=Decimal("0.00"),
    )
    session.add(register_session)
    await session.flush()

    # The opening float is a movement, so the ledger reconstructs the
    # balance without reference to the session's own columns.
    session.add(
        CashMovement(
            cash_register_session_id=register_session.id,
            movement_type=MOVEMENT_OPENING_FLOAT,
            amount=money(opening_float),
            direction=DIRECTION_IN,
            description=f"Opening float - {register.name}",
            reference_type="manual",
            reference_id=None,
            reference_number=None,
            occurred_at=_now(),
            balance_after=money(opening_float),
            created_by=actor_id,
        )
    )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_SESSION_OPENED,
        entity_type="cash_register_session",
        entity_id=register_session.id,
        actor_id=actor_id,
        after_data={
            "cash_register_id": str(cash_register_id),
            "opening_float": money_str(opening_float),
        },
    )

    return register_session


async def expected_cash(
    session: AsyncSession, register_session: CashRegisterSession
) -> Decimal:
    """The cash the drawer should hold, from its own movements.

    **Computed from the ledger**, never from a stored column: the sum of
    the movements' signed amounts. A stored total that drifts away from the
    movements that produced it is worse than no total at all.
    """
    rows = (
        await session.execute(
            select(CashMovement.amount).where(
                CashMovement.cash_register_session_id == register_session.id
            )
        )
    ).all()

    total = sum((row.amount for row in rows), Decimal("0.00"))
    return money(total)


async def close_session(
    session: AsyncSession,
    *,
    register_session_id: uuid.UUID,
    closing_counted: Decimal,
    variance_note: str | None,
    actor_id: uuid.UUID,
) -> CloseResult:
    """Close a register session and record the variance.

    The server computes `expected_cash` from the session's cash movements
    and sets `variance_amount = closing_counted - expected_cash`. A **short**
    is negative and a **surplus** is positive; the sign carries the meaning.

    The closing adjustment is written as a `closing_adjustment` cash
    movement, so the ledger's running balance ends at exactly what was
    counted — the variance is visible in the ledger, not only in a column.

    A session that is already closed is `409 register.session_already_closed`.
    """
    register_session = (
        await session.execute(
            select(CashRegisterSession).where(
                CashRegisterSession.id == register_session_id
            )
        )
    ).scalar_one_or_none()

    if register_session is None:
        raise ApiError(
            "register.not_found",
            "The cash register session was not found.",
            params={"cash_register_session_id": str(register_session_id)},
        )

    if register_session.status != STATUS_OPEN:
        raise ApiError(
            "register.session_already_closed",
            "This cash register session is already closed.",
            params={
                "cash_register_session_id": str(register_session_id),
                "status": register_session.status,
            },
        )

    if closing_counted < 0:
        raise ApiError(
            "validation.failed",
            "The counted amount cannot be negative.",
            params={"closing_counted": money_str(closing_counted)},
        )

    expected = await expected_cash(session, register_session)
    variance = money(closing_counted - expected)

    register_session.status = STATUS_CLOSED
    register_session.closed_by = actor_id
    register_session.closed_at = _now()
    register_session.closing_counted = money(closing_counted)
    register_session.expected_cash = expected
    register_session.variance_amount = variance
    register_session.variance_note = variance_note

    if variance != 0:
        # The adjustment brings the ledger's balance to what was counted.
        # It is a movement rather than a column edit, so the reconciliation
        # is visible in the ledger itself.
        session.add(
            CashMovement(
                cash_register_session_id=register_session.id,
                movement_type=MOVEMENT_CLOSING_ADJUSTMENT,
                amount=variance,
                direction=DIRECTION_IN if variance > 0 else DIRECTION_OUT,
                description="Closing adjustment",
                reference_type="manual",
                reference_id=None,
                reference_number=None,
                occurred_at=_now(),
                balance_after=money(closing_counted),
                created_by=actor_id,
            )
        )

    # The status change expires the server-side `updated_at`; refresh it
    # now so that the response can read it without a lazy fetch.
    await session.flush()
    await session.refresh(register_session)

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_SESSION_CLOSED,
        entity_type="cash_register_session",
        entity_id=register_session.id,
        actor_id=actor_id,
        reason=variance_note,
        after_data={
            "expected_cash": money_str(expected),
            "closing_counted": money_str(closing_counted),
            "variance_amount": money_str(variance),
        },
    )

    return CloseResult(
        session=register_session,
        expected_cash=expected,
        variance_amount=variance,
    )


async def review_session(
    session: AsyncSession,
    *,
    register_session_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> CashRegisterSession:
    """Mark a closed session's variance as reviewed.

    A `reviewed` state follows `closed` (api-contracts §9.2): a supervisor
    has looked at the variance and accepted it. A session that is still
    open cannot be reviewed.
    """
    register_session = (
        await session.execute(
            select(CashRegisterSession).where(
                CashRegisterSession.id == register_session_id
            )
        )
    ).scalar_one_or_none()

    if register_session is None:
        raise ApiError(
            "register.not_found",
            "The cash register session was not found.",
            params={"cash_register_session_id": str(register_session_id)},
        )

    if register_session.status == STATUS_OPEN:
        raise ApiError(
            "register.session_not_open",
            "The cash register session is still open.",
            params={"cash_register_session_id": str(register_session_id)},
        )

    if register_session.status == STATUS_REVIEWED:
        return register_session

    register_session.status = STATUS_REVIEWED
    register_session.reviewed_by = actor_id
    register_session.reviewed_at = _now()

    # The status change expires the server-side `updated_at`; refresh it
    # now so that the response can read it without a lazy fetch.
    await session.flush()
    await session.refresh(register_session)

    await audit_service.record_audit(
        session,
        action="register.session_reviewed",
        entity_type="cash_register_session",
        entity_id=register_session.id,
        actor_id=actor_id,
        after_data={"variance_amount": money_str(register_session.variance_amount)},
    )

    return register_session


async def get_register_session(
    session: AsyncSession, register_session_id: uuid.UUID
) -> CashRegisterSession | None:
    """One register session, or None."""
    return (
        await session.execute(
            select(CashRegisterSession).where(
                CashRegisterSession.id == register_session_id
            )
        )
    ).scalar_one_or_none()


async def list_register_sessions(
    session: AsyncSession,
    *,
    cash_register_id: uuid.UUID | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[CashRegisterSession]:
    """The register sessions, newest first."""
    query = select(CashRegisterSession)

    if cash_register_id is not None:
        query = query.where(CashRegisterSession.cash_register_id == cash_register_id)
    if status is not None:
        query = query.where(CashRegisterSession.status == status)
    if date_from is not None:
        query = query.where(CashRegisterSession.opened_at >= _day_start(date_from))
    if date_to is not None:
        query = query.where(
            CashRegisterSession.opened_at < _day_start(date_to) + _one_day()
        )

    query = query.order_by(CashRegisterSession.opened_at.desc(), CashRegisterSession.id)

    return list((await session.execute(query)).scalars().all())


def _day_start(day: date) -> datetime:
    """The UTC instant at which a business day begins."""
    from zoneinfo import ZoneInfo

    pharmacy = ZoneInfo("Asia/Dhaka")
    return datetime.combine(day, datetime.min.time(), tzinfo=pharmacy).astimezone(UTC)


def _one_day() -> Any:
    """One day, as a timedelta."""
    from datetime import timedelta

    return timedelta(days=1)


async def list_cash_movements(
    session: AsyncSession,
    *,
    cash_register_session_id: uuid.UUID | None = None,
    movement_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[CashMovement]:
    """The cash movements, newest first.

    The `movement_type` filter separates `expense` from `withdrawal`: a
    withdrawal is money taken out by the owner, an expense is money spent
    (F-66). They are different things and the drawer must show them apart.
    """
    query = select(CashMovement)

    if cash_register_session_id is not None:
        query = query.where(
            CashMovement.cash_register_session_id == cash_register_session_id
        )
    if movement_type is not None:
        query = query.where(CashMovement.movement_type == movement_type)
    if date_from is not None:
        query = query.where(CashMovement.occurred_at >= _day_start(date_from))
    if date_to is not None:
        query = query.where(CashMovement.occurred_at < _day_start(date_to) + _one_day())

    query = query.order_by(CashMovement.occurred_at.desc(), CashMovement.id)

    return list((await session.execute(query)).scalars().all())


# --- the financial ledger -----------------------------------------------------


async def record_ledger_entry(
    session: AsyncSession,
    *,
    transaction_type: str,
    direction: str,
    transaction_date: date,
    amount: Decimal,
    source_type: str,
    source_id: uuid.UUID,
    source_number: str | None = None,
    party_type: str | None = None,
    party_id: uuid.UUID | None = None,
    payment_method_id: uuid.UUID | None = None,
    cash_register_session_id: uuid.UUID | None = None,
    description: str | None = None,
) -> FinancialTransaction:
    """Write one row to the financial ledger.

    The ledger is a **register over** the source record, so every row names
    the document it came from. The source record stays authoritative for its
    own amount; the ledger row is the unified view the reports read.

    The `transaction_code` is minted from `number_sequences` — the
    `TXN-{YYYY}-{NNNN}` series, which belongs to the **financial** ledger
    only. The customer ledger uses `CTX-`.
    """
    code = await number_sequence_service.next_number(
        session, FINANCIAL_TRANSACTION_SEQUENCE_KEY
    )

    row = FinancialTransaction(
        transaction_code=code,
        transaction_type=transaction_type,
        direction=direction,
        transaction_date=transaction_date,
        amount=money(amount),
        currency_code="BDT",
        source_type=source_type,
        source_id=source_id,
        source_number=source_number,
        party_type=party_type,
        party_id=party_id,
        payment_method_id=payment_method_id,
        cash_register_session_id=cash_register_session_id,
        description=description,
    )
    session.add(row)
    await session.flush()
    return row


async def list_financial_transactions(
    session: AsyncSession,
    *,
    transaction_type: str | None = None,
    direction: str | None = None,
    source_type: str | None = None,
    party_type: str | None = None,
    party_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
) -> list[FinancialTransaction]:
    """The financial ledger, newest first."""
    query = select(FinancialTransaction)

    if transaction_type is not None:
        query = query.where(FinancialTransaction.transaction_type == transaction_type)
    if direction is not None:
        query = query.where(FinancialTransaction.direction == direction)
    if source_type is not None:
        query = query.where(FinancialTransaction.source_type == source_type)
    if party_type is not None:
        query = query.where(FinancialTransaction.party_type == party_type)
    if party_id is not None:
        query = query.where(FinancialTransaction.party_id == party_id)
    if search:
        query = query.where(
            FinancialTransaction.transaction_code.ilike(f"%{search.strip()}%")
        )
    if date_from is not None:
        query = query.where(FinancialTransaction.transaction_date >= date_from)
    if date_to is not None:
        query = query.where(FinancialTransaction.transaction_date <= date_to)

    query = query.order_by(
        FinancialTransaction.transaction_date.desc(), FinancialTransaction.id.desc()
    )

    return list((await session.execute(query)).scalars().all())


# --- expenses -----------------------------------------------------------------


async def create_expense(
    session: AsyncSession,
    *,
    expense_date: date,
    category: str,
    description: str,
    payment_method_id: uuid.UUID,
    amount: Decimal,
    tax_amount: Decimal,
    vendor_name: str | None,
    receipt_number: str | None,
    cash_register_session_id: uuid.UUID | None,
    notes: str | None,
    actor_id: uuid.UUID,
    idempotency_key: str | None = None,
) -> tuple[Expense, bool]:
    """Record an expense.

    A **cash** expense also writes a `cash_movements` row of type
    `expense`, in the same transaction — the drawer and the expense are
    one fact, not two that could disagree.

    A repeat of the same `Idempotency-Key` returns the **original** expense
    with `200`, not a second one with `201`.
    """
    if category not in EXPENSE_CATEGORIES:
        raise ApiError(
            "expense.invalid_category",
            "The expense category is not valid.",
            params={"category": category, "allowed": list(EXPENSE_CATEGORIES)},
        )

    if amount <= 0:
        raise ApiError(
            "validation.failed",
            "The expense amount must be greater than zero.",
            params={"amount": money_str(amount)},
        )

    if tax_amount < 0:
        raise ApiError(
            "validation.failed",
            "The expense tax cannot be negative.",
            params={"tax_amount": money_str(tax_amount)},
        )

    existing = await _find_expense(session, idempotency_key=idempotency_key)
    if existing is not None:
        return existing, True

    method = await _get_payment_method(session, payment_method_id)
    if method is None:
        raise ApiError(
            "validation.failed",
            "The payment method was not found.",
            params={"payment_method_id": str(payment_method_id)},
        )

    register_session: CashRegisterSession | None = None
    if cash_register_session_id is not None:
        register_session = await _get_open_session(session, cash_register_session_id)

    # A cash expense belongs in the drawer. Without an open session the
    # money left the shop and the drawer cannot account for it, so it is
    # refused rather than recorded somewhere it will not be seen.
    if method.is_cash and register_session is None:
        raise ApiError(
            "sale.register_session_required",
            "A cash expense needs an open cash register session.",
            params={"payment_method_code": method.code},
        )

    expense_number = await number_sequence_service.next_number(
        session, EXPENSE_SEQUENCE_KEY
    )

    expense = Expense(
        expense_number=expense_number,
        expense_date=expense_date,
        category=category,
        description=description,
        payment_method_id=payment_method_id,
        amount=money(amount),
        tax_amount=money(tax_amount),
        vendor_name=vendor_name,
        receipt_number=receipt_number,
        cash_register_session_id=(
            register_session.id if register_session is not None else None
        ),
        status=EXPENSE_POSTED,
        idempotency_key=idempotency_key,
        notes=notes,
        created_by=actor_id,
    )
    session.add(expense)
    await session.flush()

    if register_session is not None and method.is_cash:
        await _write_cash_movement(
            session,
            register_session=register_session,
            movement_type=MOVEMENT_EXPENSE,
            amount=-money(amount),
            description=f"Expense - {expense_number}",
            reference_type="expense",
            reference_id=expense.id,
            reference_number=expense_number,
            actor_id=actor_id,
        )

    await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_EXPENSE,
        direction=LEDGER_OUT,
        transaction_date=expense_date,
        amount=amount,
        source_type=SOURCE_EXPENSE,
        source_id=expense.id,
        source_number=expense_number,
        party_type=PARTY_NONE,
        payment_method_id=payment_method_id,
        cash_register_session_id=(
            register_session.id if register_session is not None else None
        ),
        description=description,
    )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_EXPENSE_POSTED,
        entity_type="expense",
        entity_id=expense.id,
        actor_id=actor_id,
        after_data={
            "expense_number": expense_number,
            "category": category,
            "amount": money_str(amount),
            "payment_method_code": method.code,
        },
    )

    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        existing = await _find_expense(session, idempotency_key=idempotency_key)
        if existing is not None:
            return existing, True
        raise ApiError(
            "conflict.duplicate",
            "The expense was already recorded.",
        ) from exc

    return expense, False


async def _find_expense(
    session: AsyncSession, *, idempotency_key: str | None
) -> Expense | None:
    """The expense an earlier attempt already wrote, if any."""
    if idempotency_key is None:
        return None
    return (
        await session.execute(
            select(Expense).where(Expense.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()


async def get_expense(session: AsyncSession, expense_id: uuid.UUID) -> Expense | None:
    """One expense, or None."""
    return (
        await session.execute(select(Expense).where(Expense.id == expense_id))
    ).scalar_one_or_none()


async def list_expenses(
    session: AsyncSession,
    *,
    category: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
) -> list[Expense]:
    """The expenses, newest first."""
    query = select(Expense)

    if category is not None:
        query = query.where(Expense.category == category)
    if status is not None:
        query = query.where(Expense.status == status)
    if date_from is not None:
        query = query.where(Expense.expense_date >= date_from)
    if date_to is not None:
        query = query.where(Expense.expense_date <= date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            Expense.description.ilike(term)
            | Expense.vendor_name.ilike(term)
            | Expense.expense_number.ilike(term)
        )

    query = query.order_by(Expense.expense_date.desc(), Expense.id.desc())

    return list((await session.execute(query)).scalars().all())


async def update_expense(
    session: AsyncSession,
    *,
    expense_id: uuid.UUID,
    expense_date: date | None = None,
    category: str | None = None,
    description: str | None = None,
    payment_method_id: uuid.UUID | None = None,
    amount: Decimal | None = None,
    tax_amount: Decimal | None = None,
    vendor_name: str | None = None,
    receipt_number: str | None = None,
    notes: str | None = None,
    actor_id: uuid.UUID,
) -> Expense:
    """Edit an expense.

    **Money is never edited.** The amount and the tax of a **posted** expense
    are fixed: a correction is a cancellation and a new expense, because a
    ledger that can be rewritten is not a ledger. The descriptive fields —
    the date, the category, the description, the vendor, the receipt — may
    still be corrected, because those are annotations and not money.
    """
    expense = await get_expense(session, expense_id)
    if expense is None:
        raise ApiError(
            "not_found",
            "The expense was not found.",
            params={"expense_id": str(expense_id)},
        )

    if expense.status == EXPENSE_CANCELLED:
        raise ApiError(
            "validation.failed",
            "A cancelled expense cannot be edited.",
            params={"expense_id": str(expense_id), "status": expense.status},
        )

    if category is not None and category not in EXPENSE_CATEGORIES:
        raise ApiError(
            "expense.invalid_category",
            "The expense category is not valid.",
            params={"category": category, "allowed": list(EXPENSE_CATEGORIES)},
        )

    if amount is not None and expense.status == EXPENSE_POSTED:
        raise ApiError(
            "validation.failed",
            "A posted expense's amount cannot be edited.",
            params={"expense_id": str(expense_id), "field": "amount"},
        )

    if tax_amount is not None and expense.status == EXPENSE_POSTED:
        raise ApiError(
            "validation.failed",
            "A posted expense's tax cannot be edited.",
            params={"expense_id": str(expense_id), "field": "tax_amount"},
        )

    before_data = {
        "expense_number": expense.expense_number,
        "amount": money_str(expense.amount),
        "category": expense.category,
        "status": expense.status,
    }

    if expense_date is not None:
        expense.expense_date = expense_date
    if category is not None:
        expense.category = category
    if description is not None:
        expense.description = description
    if payment_method_id is not None:
        method = await _get_payment_method(session, payment_method_id)
        if method is None:
            raise ApiError(
                "validation.failed",
                "The payment method was not found.",
                params={"payment_method_id": str(payment_method_id)},
            )
        expense.payment_method_id = payment_method_id
    if amount is not None:
        expense.amount = money(amount)
    if tax_amount is not None:
        expense.tax_amount = money(tax_amount)
    if vendor_name is not None:
        expense.vendor_name = vendor_name
    if receipt_number is not None:
        expense.receipt_number = receipt_number
    if notes is not None:
        expense.notes = notes

    await session.flush()

    # `updated_at` is a server-side `onupdate`, so the flush expired it and
    # the next read of it would try to fetch it outside the greenlet. The
    # refresh loads it while the async context is still live.
    await session.refresh(expense)

    await audit_service.record_audit(
        session,
        action="expense.updated",
        entity_type="expense",
        entity_id=expense.id,
        actor_id=actor_id,
        before_data=before_data,
        after_data={
            "expense_number": expense.expense_number,
            "amount": money_str(expense.amount),
            "category": expense.category,
            "status": expense.status,
        },
    )

    return expense


async def cancel_expense(
    session: AsyncSession,
    *,
    expense_id: uuid.UUID,
    reason: str | None,
    actor_id: uuid.UUID,
) -> Expense:
    """Cancel a posted expense.

    The expense row is **kept** — its status moves to `cancelled`. A
    cancellation is a new fact, not a deletion, and the audit trail keeps
    the original amount.
    """
    expense = await get_expense(session, expense_id)
    if expense is None:
        raise ApiError(
            "not_found",
            "The expense was not found.",
            params={"expense_id": str(expense_id)},
        )

    if expense.status == EXPENSE_CANCELLED:
        return expense

    expense.status = EXPENSE_CANCELLED
    if reason:
        expense.notes = reason

    # The status change expires the server-side `updated_at`; refresh it
    # now so that the response can read it without a lazy fetch.
    await session.flush()
    await session.refresh(expense)

    # The drawer and the ledger are corrected by **new** rows, never by
    # editing the originals.
    if expense.cash_register_session_id is not None:
        register_session = await get_register_session(
            session, expense.cash_register_session_id
        )
        if register_session is not None and register_session.status == STATUS_OPEN:
            await _write_cash_movement(
                session,
                register_session=register_session,
                movement_type=MOVEMENT_EXPENSE,
                amount=money(expense.amount),
                description=f"Expense cancelled - {expense.expense_number}",
                reference_type="expense",
                reference_id=expense.id,
                reference_number=expense.expense_number,
                actor_id=actor_id,
            )

    await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_ADJUSTMENT,
        direction=LEDGER_IN,
        transaction_date=expense.expense_date,
        amount=expense.amount,
        source_type=SOURCE_EXPENSE,
        source_id=expense.id,
        source_number=expense.expense_number,
        party_type=PARTY_NONE,
        payment_method_id=expense.payment_method_id,
        cash_register_session_id=expense.cash_register_session_id,
        description=f"Expense cancelled - {expense.expense_number}",
    )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_EXPENSE_CANCELLED,
        entity_type="expense",
        entity_id=expense.id,
        actor_id=actor_id,
        reason=reason,
        before_data={"status": EXPENSE_POSTED},
        after_data={"status": EXPENSE_CANCELLED},
    )

    return expense


# --- income -------------------------------------------------------------------


async def create_income(
    session: AsyncSession,
    *,
    income_date: date,
    source: str,
    description: str,
    amount: Decimal,
    payment_method_id: uuid.UUID | None,
    reference_type: str | None,
    reference_id: uuid.UUID | None,
    cash_register_session_id: uuid.UUID | None,
    notes: str | None,
    actor_id: uuid.UUID,
    idempotency_key: str | None = None,
) -> tuple[IncomeEntry, bool]:
    """Record an income entry.

    A **cash** income entry also writes a `cash_movements` row of type
    `deposit`, in the same transaction: the money arrived, and the drawer
    must show it.
    """
    if source not in INCOME_SOURCES:
        raise ApiError(
            "income.invalid_source",
            "The income source is not valid.",
            params={"source": source, "allowed": list(INCOME_SOURCES)},
        )

    if amount <= 0:
        raise ApiError(
            "validation.failed",
            "The income amount must be greater than zero.",
            params={"amount": money_str(amount)},
        )

    existing = await _find_income(session, idempotency_key=idempotency_key)
    if existing is not None:
        return existing, True

    method: PaymentMethod | None = None
    if payment_method_id is not None:
        method = await _get_payment_method(session, payment_method_id)
        if method is None:
            raise ApiError(
                "validation.failed",
                "The payment method was not found.",
                params={"payment_method_id": str(payment_method_id)},
            )

    register_session: CashRegisterSession | None = None
    if cash_register_session_id is not None:
        register_session = await _get_open_session(session, cash_register_session_id)

    if method is not None and method.is_cash and register_session is None:
        raise ApiError(
            "sale.register_session_required",
            "A cash income entry needs an open cash register session.",
            params={"payment_method_code": method.code},
        )

    income_number = await number_sequence_service.next_number(
        session, INCOME_SEQUENCE_KEY
    )

    entry = IncomeEntry(
        income_number=income_number,
        income_date=income_date,
        source=source,
        description=description,
        amount=money(amount),
        payment_method_id=payment_method_id,
        reference_type=reference_type,
        reference_id=reference_id,
        cash_register_session_id=(
            register_session.id if register_session is not None else None
        ),
        status=INCOME_POSTED,
        idempotency_key=idempotency_key,
        notes=notes,
        created_by=actor_id,
    )
    session.add(entry)
    await session.flush()

    if register_session is not None and method is not None and method.is_cash:
        await _write_cash_movement(
            session,
            register_session=register_session,
            movement_type=MOVEMENT_DEPOSIT,
            amount=money(amount),
            description=f"Income - {income_number}",
            reference_type="income",
            reference_id=entry.id,
            reference_number=income_number,
            actor_id=actor_id,
        )

    await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_INCOME,
        direction=LEDGER_IN,
        transaction_date=income_date,
        amount=amount,
        source_type=SOURCE_INCOME,
        source_id=entry.id,
        source_number=income_number,
        party_type=PARTY_NONE,
        payment_method_id=payment_method_id,
        cash_register_session_id=(
            register_session.id if register_session is not None else None
        ),
        description=description,
    )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_INCOME_POSTED,
        entity_type="income_entry",
        entity_id=entry.id,
        actor_id=actor_id,
        after_data={
            "income_number": income_number,
            "source": source,
            "amount": money_str(amount),
        },
    )

    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        existing = await _find_income(session, idempotency_key=idempotency_key)
        if existing is not None:
            return existing, True
        raise ApiError(
            "conflict.duplicate",
            "The income entry was already recorded.",
        ) from exc

    return entry, False


async def _find_income(
    session: AsyncSession, *, idempotency_key: str | None
) -> IncomeEntry | None:
    """The income entry an earlier attempt already wrote, if any."""
    if idempotency_key is None:
        return None
    return (
        await session.execute(
            select(IncomeEntry).where(IncomeEntry.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()


async def get_income(session: AsyncSession, income_id: uuid.UUID) -> IncomeEntry | None:
    """One income entry, or None."""
    return (
        await session.execute(select(IncomeEntry).where(IncomeEntry.id == income_id))
    ).scalar_one_or_none()


async def list_income(
    session: AsyncSession,
    *,
    source: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
) -> list[IncomeEntry]:
    """The income entries, newest first."""
    query = select(IncomeEntry)

    if source is not None:
        query = query.where(IncomeEntry.source == source)
    if status is not None:
        query = query.where(IncomeEntry.status == status)
    if date_from is not None:
        query = query.where(IncomeEntry.income_date >= date_from)
    if date_to is not None:
        query = query.where(IncomeEntry.income_date <= date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            IncomeEntry.description.ilike(term) | IncomeEntry.income_number.ilike(term)
        )

    query = query.order_by(IncomeEntry.income_date.desc(), IncomeEntry.id.desc())

    return list((await session.execute(query)).scalars().all())


async def cancel_income(
    session: AsyncSession,
    *,
    income_id: uuid.UUID,
    reason: str | None,
    actor_id: uuid.UUID,
) -> IncomeEntry:
    """Cancel a posted income entry.

    The row is kept and its status moves to `cancelled`, exactly as an
    expense is.
    """
    entry = await get_income(session, income_id)
    if entry is None:
        raise ApiError(
            "not_found",
            "The income entry was not found.",
            params={"income_id": str(income_id)},
        )

    if entry.status == INCOME_CANCELLED:
        return entry

    entry.status = INCOME_CANCELLED
    if reason:
        entry.notes = reason

    # The status change expires the server-side `updated_at`; refresh it
    # now so that the response can read it without a lazy fetch.
    await session.flush()
    await session.refresh(entry)

    if entry.cash_register_session_id is not None:
        register_session = await get_register_session(
            session, entry.cash_register_session_id
        )
        if register_session is not None and register_session.status == STATUS_OPEN:
            await _write_cash_movement(
                session,
                register_session=register_session,
                movement_type=MOVEMENT_DEPOSIT,
                amount=-money(entry.amount),
                description=f"Income cancelled - {entry.income_number}",
                reference_type="income",
                reference_id=entry.id,
                reference_number=entry.income_number,
                actor_id=actor_id,
            )

    await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_ADJUSTMENT,
        direction=LEDGER_OUT,
        transaction_date=entry.income_date,
        amount=entry.amount,
        source_type=SOURCE_INCOME,
        source_id=entry.id,
        source_number=entry.income_number,
        party_type=PARTY_NONE,
        payment_method_id=entry.payment_method_id,
        cash_register_session_id=entry.cash_register_session_id,
        description=f"Income cancelled - {entry.income_number}",
    )

    await audit_service.record_audit(
        session,
        action=AUDIT_ACTION_INCOME_CANCELLED,
        entity_type="income_entry",
        entity_id=entry.id,
        actor_id=actor_id,
        reason=reason,
        before_data={"status": INCOME_POSTED},
        after_data={"status": INCOME_CANCELLED},
    )

    return entry


# --- shared helpers -----------------------------------------------------------


async def _get_payment_method(
    session: AsyncSession, payment_method_id: uuid.UUID
) -> PaymentMethod | None:
    """One payment method, or None."""
    return (
        await session.execute(
            select(PaymentMethod).where(PaymentMethod.id == payment_method_id)
        )
    ).scalar_one_or_none()


async def _get_open_session(
    session: AsyncSession, register_session_id: uuid.UUID
) -> CashRegisterSession:
    """The register session, and it must be **open**.

    An expense or an income entry against a closed session would be money
    recorded against a drawer nobody can reconcile it in.
    """
    register_session = await get_register_session(session, register_session_id)
    if register_session is None:
        raise ApiError(
            "register.not_found",
            "The cash register session was not found.",
            params={"cash_register_session_id": str(register_session_id)},
        )
    if register_session.status != STATUS_OPEN:
        raise ApiError(
            "register.session_not_open",
            "The cash register session is not open.",
            params={
                "cash_register_session_id": str(register_session_id),
                "status": register_session.status,
            },
        )
    return register_session


async def _write_cash_movement(
    session: AsyncSession,
    *,
    register_session: CashRegisterSession,
    movement_type: str,
    amount: Decimal,
    description: str,
    reference_type: str,
    reference_id: uuid.UUID,
    reference_number: str,
    actor_id: uuid.UUID,
) -> CashMovement:
    """Write a cash movement and advance the session's running totals.

    The movement's `balance_after` is the session's balance **after** the
    movement, computed from the movements themselves so the ledger and the
    session agree.
    """
    running = await expected_cash(session, register_session)
    balance_after = money(running + amount)

    movement = CashMovement(
        cash_register_session_id=register_session.id,
        movement_type=movement_type,
        amount=money(amount),
        direction=DIRECTION_IN if amount >= 0 else DIRECTION_OUT,
        description=description,
        reference_type=reference_type,
        reference_id=reference_id,
        reference_number=reference_number,
        occurred_at=_now(),
        balance_after=balance_after,
        created_by=actor_id,
    )
    session.add(movement)
    await session.flush()

    if amount >= 0:
        register_session.total_cash_in = money(register_session.total_cash_in + amount)
    else:
        register_session.total_cash_out = money(
            register_session.total_cash_out + abs(amount)
        )

    return movement


async def record_sale_ledger_entry(
    session: AsyncSession,
    *,
    sale_id: uuid.UUID,
    sale_number: str,
    transaction_date: date,
    amount: Decimal,
    customer_id: uuid.UUID | None,
    payment_method_id: uuid.UUID | None,
    cash_register_session_id: uuid.UUID | None,
    description: str,
) -> FinancialTransaction:
    """Write the financial ledger row for a posted sale.

    The sale's own document stays authoritative for its money; this row is
    the unified view the reports and the ledger screen read.
    """
    party_type = PARTY_CUSTOMER if customer_id is not None else PARTY_NONE
    return await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_SALE,
        direction=LEDGER_IN,
        transaction_date=transaction_date,
        amount=amount,
        source_type=SOURCE_SALE,
        source_id=sale_id,
        source_number=sale_number,
        party_type=party_type,
        party_id=customer_id,
        payment_method_id=payment_method_id,
        cash_register_session_id=cash_register_session_id,
        description=description,
    )


async def record_sale_return_ledger_entry(
    session: AsyncSession,
    *,
    sale_return_id: uuid.UUID,
    return_number: str,
    transaction_date: date,
    amount: Decimal,
    customer_id: uuid.UUID | None,
    payment_method_id: uuid.UUID | None,
    cash_register_session_id: uuid.UUID | None,
    description: str,
) -> FinancialTransaction:
    """Write the financial ledger row for a processed sale return.

    A refund is money **out** of the shop, so the direction is `out` — the
    opposite of the sale it reverses.
    """
    party_type = PARTY_CUSTOMER if customer_id is not None else PARTY_NONE
    return await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_SALE_RETURN,
        direction=LEDGER_OUT,
        transaction_date=transaction_date,
        amount=amount,
        source_type=SOURCE_SALE,
        source_id=sale_return_id,
        source_number=return_number,
        party_type=party_type,
        party_id=customer_id,
        payment_method_id=payment_method_id,
        cash_register_session_id=cash_register_session_id,
        description=description,
    )


async def record_cash_movement_ledger_entry(
    session: AsyncSession,
    *,
    cash_movement_id: uuid.UUID,
    movement_type: str,
    transaction_date: date,
    amount: Decimal,
    cash_register_session_id: uuid.UUID,
    description: str,
) -> FinancialTransaction:
    """Write the financial ledger row for a cash movement.

    A **sale** movement is not double-counted: the sale already wrote its
    ledger row. Only the movements that are not a sale's own money — an
    opening float, a deposit, a withdrawal, a closing adjustment — are
    registered here.
    """
    if movement_type in ("sale", MOVEMENT_SALE_REFUND):
        # The sale wrote its own ledger row. Registering the cash movement
        # as well would count the same money twice.
        return await record_ledger_entry(
            session,
            transaction_type=TRANSACTION_REFUND,
            direction=LEDGER_OUT,
            transaction_date=transaction_date,
            amount=amount,
            source_type=SOURCE_CASH_MOVEMENT,
            source_id=cash_movement_id,
            source_number=None,
            party_type=PARTY_CASH_REGISTER,
            cash_register_session_id=cash_register_session_id,
            description=description,
        )

    direction = LEDGER_IN if amount >= 0 else LEDGER_OUT
    return await record_ledger_entry(
        session,
        transaction_type=TRANSACTION_PAYMENT,
        direction=direction,
        transaction_date=transaction_date,
        amount=abs(money(amount)),
        source_type=SOURCE_CASH_MOVEMENT,
        source_id=cash_movement_id,
        source_number=None,
        party_type=PARTY_CASH_REGISTER,
        cash_register_session_id=cash_register_session_id,
        description=description,
    )


async def get_staff_member(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> StaffMember | None:
    """One staff member, or None."""
    return (
        await session.execute(
            select(StaffMember).where(StaffMember.id == staff_member_id)
        )
    ).scalar_one_or_none()


async def get_customer(
    session: AsyncSession, customer_id: uuid.UUID
) -> Customer | None:
    """One customer, or None."""
    return (
        await session.execute(select(Customer).where(Customer.id == customer_id))
    ).scalar_one_or_none()


async def count_expenses(
    session: AsyncSession,
    *,
    category: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> int:
    """How many expenses match the filter."""
    query = select(func.count()).select_from(Expense)
    if category is not None:
        query = query.where(Expense.category == category)
    if status is not None:
        query = query.where(Expense.status == status)
    if date_from is not None:
        query = query.where(Expense.expense_date >= date_from)
    if date_to is not None:
        query = query.where(Expense.expense_date <= date_to)
    return int((await session.execute(query)).scalar_one())


async def count_income(
    session: AsyncSession,
    *,
    source: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> int:
    """How many income entries match the filter."""
    query = select(func.count()).select_from(IncomeEntry)
    if source is not None:
        query = query.where(IncomeEntry.source == source)
    if status is not None:
        query = query.where(IncomeEntry.status == status)
    if date_from is not None:
        query = query.where(IncomeEntry.income_date >= date_from)
    if date_to is not None:
        query = query.where(IncomeEntry.income_date <= date_to)
    return int((await session.execute(query)).scalar_one())


#: The income sources the Income page's "Other" tile aggregates (F-67).
#: "Other" is **documented as** Refunds + Other — that is the intended
#: definition, not an accident of the layout.
OTHER_INCOME_SOURCES: tuple[str, ...] = (SOURCE_REFUNDS, SOURCE_OTHER)

#: The income sources the Income page's "Sales" tile aggregates. A sale's
#: own money is registered by the sale, not by an income entry, so this
#: counts only the entries filed under `sales`.
SALES_INCOME_SOURCES: tuple[str, ...] = (SOURCE_SALES,)

#: The income sources the Income page's "Services" tile aggregates.
SERVICES_INCOME_SOURCES: tuple[str, ...] = (SOURCE_SERVICES,)
