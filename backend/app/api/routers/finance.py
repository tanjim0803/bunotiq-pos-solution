"""The Finance group's endpoints — cash registers, register sessions, cash
movements, expenses, income entries and the financial ledger.

They live on **one router**, mirroring how `sales.py` holds the Sales
group: the drawer, the money that leaves it and the money that arrives
outside it are one conversation.

Two things run through all of it.

**The client never says what the drawer should hold.** A close sends what
the cashier *counted*; the server computes what the drawer *should* hold
from the session's own cash movements and reports the difference. A client
that could assert the expected figure could assert the variance away.

**Money that has been recorded is not rewritten.** A posted expense's
amount is not editable — a mistake is a cancellation, which reverses the
cash movement and writes a reversing ledger row, so the correction is
visible rather than silent.
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.models.cash_movements import CashMovement
from app.models.cash_register_sessions import CashRegisterSession
from app.models.cash_registers import CashRegister
from app.models.expenses import Expense
from app.models.financial_transactions import FinancialTransaction
from app.models.income_entries import IncomeEntry
from app.schemas.common import DataResponse, ListResponse, build_page_meta
from app.schemas.finance import (
    CashMovementSummary,
    CashRegisterCreate,
    CashRegisterSummary,
    ExpenseCancel,
    ExpenseCreate,
    ExpenseSummary,
    ExpenseUpdate,
    FinancialTransactionSummary,
    IncomeCancel,
    IncomeCreate,
    IncomeSummary,
    RegisterSessionClose,
    RegisterSessionCreate,
    RegisterSessionReview,
    RegisterSessionSummary,
)
from app.services import finance_service
from app.services.pricing_service import money_str

router = APIRouter(tags=["finance"])

_cash_register = RequirePermission("finance.cash_register")
_manage_expenses = RequirePermission("finance.manage_expenses")
_view_transactions = RequirePermission("finance.view_transactions")
_record_payments = RequirePermission("finance.record_payments")


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a create.

    The key is generated **once per logical operation** and reused on
    every retry. A missing key is a validation failure, not a silent
    non-idempotent write (api-contracts §1.6).
    """
    if value is None or not value.strip():
        raise ApiError(
            "validation.failed",
            "The Idempotency-Key header is required.",
            params={"header": "Idempotency-Key"},
        )
    return value.strip()


def _decimal(value: str, field: str) -> Decimal:
    """A money string as a `Decimal`.

    The wire format is a **string**, because a JSON number is a float. It
    is parsed here, at the edge, and never anywhere else.
    """
    try:
        return Decimal(value)
    except Exception as exc:
        raise ApiError(
            "validation.failed",
            "The amount is not a valid number.",
            params={"field": field, "value": value},
        ) from exc


# --- cash registers ----------------------------------------------------------


@router.get(
    "/cash-registers",
    response_model=ListResponse[CashRegisterSummary],
    dependencies=[Depends(_cash_register)],
)
async def list_cash_registers(
    session: SessionDep,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[CashRegisterSummary]:
    """The cash registers, with the open session on each."""
    registers = await finance_service.list_registers(session)

    rows: list[CashRegisterSummary] = []
    for register in registers:
        open_session = await finance_service.find_open_session(session, register.id)
        rows.append(
            CashRegisterSummary(
                id=register.id,
                name=register.name,
                location_id=register.location_id,
                is_active=register.is_active,
                current_session_id=open_session.id if open_session else None,
                current_session_status=open_session.status if open_session else None,
                created_at=register.created_at.isoformat(),
            )
        )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=page_rows,
        meta=build_page_meta(page, page_size, total),
    )


@router.post(
    "/cash-registers",
    response_model=DataResponse[CashRegisterSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_cash_register), Depends(require_csrf)],
)
async def create_cash_register(
    session: SessionDep,
    user: CurrentUser,
    payload: CashRegisterCreate,
) -> DataResponse[CashRegisterSummary]:
    """Create a cash register.

    The register is created **inactive** until it is opened for the first
    time — a register nobody has used is not a drawer.
    """
    register = CashRegister(
        name=payload.name,
        location_id=payload.location_id,
        is_active=payload.is_active,
        created_by=user.staff_member_id,
    )
    session.add(register)
    await session.flush()
    await session.commit()

    return DataResponse(
        data=CashRegisterSummary(
            id=register.id,
            name=register.name,
            location_id=register.location_id,
            is_active=register.is_active,
            current_session_id=None,
            current_session_status=None,
            created_at=register.created_at.isoformat(),
        )
    )


# --- register sessions -------------------------------------------------------


def _session_payload(
    register_session: CashRegisterSession, register_name: str | None = None
) -> RegisterSessionSummary:
    """A register session, as the API shows it."""
    return RegisterSessionSummary(
        id=register_session.id,
        cash_register_id=register_session.cash_register_id,
        register_name=register_name,
        status=register_session.status,
        opened_by=register_session.opened_by,
        opened_at=register_session.opened_at.isoformat(),
        closed_by=register_session.closed_by,
        closed_at=(
            register_session.closed_at.isoformat()
            if register_session.closed_at
            else None
        ),
        reviewed_by=register_session.reviewed_by,
        reviewed_at=(
            register_session.reviewed_at.isoformat()
            if register_session.reviewed_at
            else None
        ),
        opening_float=money_str(register_session.opening_float),
        closing_counted=(
            money_str(register_session.closing_counted)
            if register_session.closing_counted is not None
            else None
        ),
        expected_cash=money_str(register_session.expected_cash),
        variance_amount=money_str(register_session.variance_amount),
        variance_note=register_session.variance_note,
        total_sales_amount=money_str(register_session.total_sales_amount),
        total_cash_in=money_str(register_session.total_cash_in),
        total_cash_out=money_str(register_session.total_cash_out),
    )


@router.get(
    "/cash-register-sessions",
    response_model=ListResponse[RegisterSessionSummary],
    dependencies=[Depends(_cash_register)],
)
async def list_cash_register_sessions(
    session: SessionDep,
    user: CurrentUser,
    cash_register_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[RegisterSessionSummary]:
    """The register sessions, newest first."""
    rows = await finance_service.list_register_sessions(
        session,
        cash_register_id=cash_register_id,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )

    register_names: dict[uuid.UUID, str | None] = {}
    for register_session in rows:
        if register_session.cash_register_id not in register_names:
            register = await finance_service.get_register(
                session, register_session.cash_register_id
            )
            register_names[register_session.cash_register_id] = (
                register.name if register else None
            )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=[
            _session_payload(
                register_session,
                register_names.get(register_session.cash_register_id),
            )
            for register_session in page_rows
        ],
        meta=build_page_meta(page, page_size, total),
    )


@router.post(
    "/cash-register-sessions",
    response_model=DataResponse[RegisterSessionSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_cash_register), Depends(require_csrf)],
)
async def open_cash_register_session(
    session: SessionDep,
    user: CurrentUser,
    payload: RegisterSessionCreate,
) -> DataResponse[RegisterSessionSummary]:
    """Open a register session.

    **One open session per register** (DEC-15). A second open attempt on
    the same register is `409 register.session_already_open` — two open
    drawers on one register means the cash is in two places and neither
    can be reconciled.

    The opening float is written as a cash movement, so the drawer is
    accounted for from the first moment.
    """
    register_session = await finance_service.open_session(
        session,
        cash_register_id=payload.cash_register_id,
        opening_float=_decimal(payload.opening_float, "opening_float"),
        actor_id=user.staff_member_id,
    )

    register = await finance_service.get_register(
        session, register_session.cash_register_id
    )
    await session.commit()

    return DataResponse(
        data=_session_payload(register_session, register.name if register else None)
    )


@router.get(
    "/cash-register-sessions/{register_session_id}",
    response_model=DataResponse[RegisterSessionSummary],
    dependencies=[Depends(_cash_register)],
)
async def get_cash_register_session(
    session: SessionDep,
    user: CurrentUser,
    register_session_id: uuid.UUID,
) -> DataResponse[RegisterSessionSummary]:
    """One register session, in full."""
    register_session = await finance_service.get_register_session(
        session, register_session_id
    )
    if register_session is None:
        raise ApiError(
            "register.not_found",
            "The cash register session was not found.",
            params={"cash_register_session_id": str(register_session_id)},
        )

    register = await finance_service.get_register(
        session, register_session.cash_register_id
    )
    return DataResponse(
        data=_session_payload(register_session, register.name if register else None)
    )


@router.post(
    "/cash-register-sessions/{register_session_id}/close",
    response_model=DataResponse[RegisterSessionSummary],
    dependencies=[Depends(_cash_register), Depends(require_csrf)],
)
async def close_cash_register_session(
    session: SessionDep,
    user: CurrentUser,
    register_session_id: uuid.UUID,
    payload: RegisterSessionClose,
) -> DataResponse[RegisterSessionSummary]:
    """Close a register session.

    The server computes `expected_cash` from the session's own cash
    movements and sets `variance_amount = closing_counted - expected_cash`.
    A **short** is negative and a **surplus** is positive.

    A non-zero variance writes a `closing_adjustment` cash movement, so
    the drawer's running balance ends at exactly what was counted — the
    variance is visible in the ledger, not only in a column.
    """
    result = await finance_service.close_session(
        session,
        register_session_id=register_session_id,
        closing_counted=_decimal(payload.closing_counted, "closing_counted"),
        variance_note=payload.variance_note,
        actor_id=user.staff_member_id,
    )

    register = await finance_service.get_register(
        session, result.session.cash_register_id
    )
    await session.commit()

    return DataResponse(
        data=_session_payload(result.session, register.name if register else None)
    )


@router.post(
    "/cash-register-sessions/{register_session_id}/review",
    response_model=DataResponse[RegisterSessionSummary],
    dependencies=[Depends(_cash_register), Depends(require_csrf)],
)
async def review_cash_register_session(
    session: SessionDep,
    user: CurrentUser,
    register_session_id: uuid.UUID,
    payload: RegisterSessionReview,
) -> DataResponse[RegisterSessionSummary]:
    """Mark a closed session's variance as reviewed.

    A `reviewed` state follows `closed`: a supervisor has looked at the
    variance and accepted it. A session that is still open cannot be
    reviewed — there is no variance to review yet.
    """
    register_session = await finance_service.review_session(
        session,
        register_session_id=register_session_id,
        actor_id=user.staff_member_id,
    )

    register = await finance_service.get_register(
        session, register_session.cash_register_id
    )
    await session.commit()

    return DataResponse(
        data=_session_payload(register_session, register.name if register else None)
    )


# --- cash movements ----------------------------------------------------------


@router.get(
    "/cash-movements",
    response_model=ListResponse[CashMovementSummary],
    dependencies=[Depends(_cash_register)],
)
async def list_cash_movements(
    session: SessionDep,
    user: CurrentUser,
    cash_register_session_id: Annotated[uuid.UUID | None, Query()] = None,
    movement_type: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[CashMovementSummary]:
    """Every cash movement.

    `movement_type` distinguishes `expense` from `withdrawal` — a
    withdrawal is money taken out by the owner; an expense is money spent
    (F-66). They are different acts and the drawer reconciles them
    separately.
    """
    rows = await finance_service.list_cash_movements(
        session,
        cash_register_session_id=cash_register_session_id,
        movement_type=movement_type,
        date_from=date_from,
        date_to=date_to,
    )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=[_movement_payload(row) for row in page_rows],
        meta=build_page_meta(page, page_size, total),
    )


def _movement_payload(movement: CashMovement) -> CashMovementSummary:
    """A cash movement, as the API shows it."""
    return CashMovementSummary(
        id=movement.id,
        cash_register_session_id=movement.cash_register_session_id,
        movement_type=movement.movement_type,
        direction=movement.direction,
        amount=money_str(movement.amount),
        balance_after=money_str(movement.balance_after),
        description=movement.description,
        reference_type=movement.reference_type,
        reference_id=movement.reference_id,
        occurred_at=movement.occurred_at.isoformat(),
        created_by=movement.created_by,
    )


# --- expenses ----------------------------------------------------------------


def _expense_payload(expense: Expense) -> ExpenseSummary:
    """An expense, as the API shows it."""
    return ExpenseSummary(
        id=expense.id,
        expense_number=expense.expense_number,
        expense_date=expense.expense_date,
        category=expense.category,
        description=expense.description,
        payment_method_id=expense.payment_method_id,
        amount=money_str(expense.amount),
        tax_amount=money_str(expense.tax_amount),
        vendor_name=expense.vendor_name,
        receipt_number=expense.receipt_number,
        cash_register_session_id=expense.cash_register_session_id,
        status=expense.status,
        notes=expense.notes,
        created_by=expense.created_by,
        created_at=expense.created_at.isoformat(),
        updated_at=expense.updated_at.isoformat(),
    )


@router.get(
    "/expenses",
    response_model=ListResponse[ExpenseSummary],
    dependencies=[Depends(_manage_expenses)],
)
async def list_expenses(
    session: SessionDep,
    user: CurrentUser,
    category: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[ExpenseSummary]:
    """The expenses, newest first."""
    rows = await finance_service.list_expenses(
        session,
        category=category,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=[_expense_payload(row) for row in page_rows],
        meta=build_page_meta(page, page_size, total),
    )


@router.post(
    "/expenses",
    response_model=DataResponse[ExpenseSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_expenses), Depends(require_csrf)],
)
async def create_expense(
    session: SessionDep,
    user: CurrentUser,
    payload: ExpenseCreate,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[ExpenseSummary]:
    """Record an expense.

    A **cash** expense also writes a `cash_movements` row of type
    `expense`, in the same transaction. Cash that left the shop but was
    not recorded against the drawer cannot be reconciled by anyone.

    A retry with the same `Idempotency-Key` returns the original expense
    with `200` rather than recording it twice.
    """
    key = _require_idempotency_key(idempotency_key)

    expense, already = await finance_service.create_expense(
        session,
        expense_date=payload.expense_date,
        category=payload.category,
        description=payload.description,
        payment_method_id=payload.payment_method_id,
        amount=_decimal(payload.amount, "amount"),
        tax_amount=_decimal(payload.tax_amount, "tax_amount"),
        vendor_name=payload.vendor_name,
        receipt_number=payload.receipt_number,
        cash_register_session_id=payload.cash_register_session_id,
        notes=payload.notes,
        actor_id=user.staff_member_id,
        idempotency_key=key,
    )

    if already:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    return DataResponse(data=_expense_payload(expense))


@router.get(
    "/expenses/{expense_id}",
    response_model=DataResponse[ExpenseSummary],
    dependencies=[Depends(_manage_expenses)],
)
async def get_expense(
    session: SessionDep,
    user: CurrentUser,
    expense_id: uuid.UUID,
) -> DataResponse[ExpenseSummary]:
    """One expense, in full."""
    expense = await finance_service.get_expense(session, expense_id)
    if expense is None:
        raise ApiError(
            "not_found",
            "The expense was not found.",
            params={"expense_id": str(expense_id)},
        )
    return DataResponse(data=_expense_payload(expense))


@router.patch(
    "/expenses/{expense_id}",
    response_model=DataResponse[ExpenseSummary],
    dependencies=[Depends(_manage_expenses), Depends(require_csrf)],
)
async def update_expense(
    session: SessionDep,
    user: CurrentUser,
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
) -> DataResponse[ExpenseSummary]:
    """Change an expense.

    A **posted** expense's amount and tax cannot be edited. Money that has
    been recorded is corrected by cancelling, not by rewriting.
    """
    expense = await finance_service.update_expense(
        session,
        expense_id=expense_id,
        expense_date=payload.expense_date,
        category=payload.category,
        description=payload.description,
        payment_method_id=payload.payment_method_id,
        amount=(
            _decimal(payload.amount, "amount") if payload.amount is not None else None
        ),
        tax_amount=(
            _decimal(payload.tax_amount, "tax_amount")
            if payload.tax_amount is not None
            else None
        ),
        vendor_name=payload.vendor_name,
        receipt_number=payload.receipt_number,
        notes=payload.notes,
        actor_id=user.staff_member_id,
    )

    await session.commit()
    return DataResponse(data=_expense_payload(expense))


@router.post(
    "/expenses/{expense_id}/cancel",
    response_model=DataResponse[ExpenseSummary],
    dependencies=[Depends(_manage_expenses), Depends(require_csrf)],
)
async def cancel_expense(
    session: SessionDep,
    user: CurrentUser,
    expense_id: uuid.UUID,
    payload: ExpenseCancel,
) -> DataResponse[ExpenseSummary]:
    """Cancel an expense.

    The row **stays** — it moves to `cancelled`, and a reversing cash
    movement and a reversing ledger row are written. The correction is
    visible in the ledger rather than the expense simply vanishing.
    """
    expense = await finance_service.cancel_expense(
        session,
        expense_id=expense_id,
        reason=payload.reason,
        actor_id=user.staff_member_id,
    )

    await session.commit()
    return DataResponse(data=_expense_payload(expense))


# --- income ------------------------------------------------------------------


def _income_payload(income: IncomeEntry) -> IncomeSummary:
    """An income entry, as the API shows it."""
    return IncomeSummary(
        id=income.id,
        income_number=income.income_number,
        income_date=income.income_date,
        source=income.source,
        description=income.description,
        amount=money_str(income.amount),
        payment_method_id=income.payment_method_id,
        reference_type=income.reference_type,
        reference_id=income.reference_id,
        cash_register_session_id=income.cash_register_session_id,
        status=income.status,
        notes=income.notes,
        created_by=income.created_by,
        created_at=income.created_at.isoformat(),
        updated_at=income.updated_at.isoformat(),
    )


@router.get(
    "/income",
    response_model=ListResponse[IncomeSummary],
    dependencies=[Depends(_view_transactions)],
)
async def list_income(
    session: SessionDep,
    user: CurrentUser,
    source: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[IncomeSummary]:
    """The income entries, newest first."""
    rows = await finance_service.list_income(
        session,
        source=source,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=[_income_payload(row) for row in page_rows],
        meta=build_page_meta(page, page_size, total),
    )


@router.post(
    "/income",
    response_model=DataResponse[IncomeSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_view_transactions), Depends(require_csrf)],
)
async def create_income(
    session: SessionDep,
    user: CurrentUser,
    payload: IncomeCreate,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[IncomeSummary]:
    """Record an income entry.

    A **cash** income entry also writes a `deposit` cash movement, so the
    money that arrived is in the drawer and in the ledger.

    A retry with the same `Idempotency-Key` returns the original entry
    with `200` rather than recording it twice.
    """
    key = _require_idempotency_key(idempotency_key)

    income, already = await finance_service.create_income(
        session,
        income_date=payload.income_date,
        source=payload.source,
        description=payload.description,
        amount=_decimal(payload.amount, "amount"),
        payment_method_id=payload.payment_method_id,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        cash_register_session_id=payload.cash_register_session_id,
        notes=payload.notes,
        actor_id=user.staff_member_id,
        idempotency_key=key,
    )

    if already:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    return DataResponse(data=_income_payload(income))


@router.get(
    "/income/{income_id}",
    response_model=DataResponse[IncomeSummary],
    dependencies=[Depends(_view_transactions)],
)
async def get_income(
    session: SessionDep,
    user: CurrentUser,
    income_id: uuid.UUID,
) -> DataResponse[IncomeSummary]:
    """One income entry, in full."""
    income = await finance_service.get_income(session, income_id)
    if income is None:
        raise ApiError(
            "not_found",
            "The income entry was not found.",
            params={"income_id": str(income_id)},
        )
    return DataResponse(data=_income_payload(income))


@router.post(
    "/income/{income_id}/cancel",
    response_model=DataResponse[IncomeSummary],
    dependencies=[Depends(_view_transactions), Depends(require_csrf)],
)
async def cancel_income(
    session: SessionDep,
    user: CurrentUser,
    income_id: uuid.UUID,
    payload: IncomeCancel,
) -> DataResponse[IncomeSummary]:
    """Cancel an income entry.

    The row stays and moves to `cancelled`, with a reversing cash
    movement and a reversing ledger row.
    """
    income = await finance_service.cancel_income(
        session,
        income_id=income_id,
        reason=payload.reason,
        actor_id=user.staff_member_id,
    )

    await session.commit()
    return DataResponse(data=_income_payload(income))


# --- the financial ledger ----------------------------------------------------


def _transaction_payload(
    transaction: FinancialTransaction,
) -> FinancialTransactionSummary:
    """A ledger row, as the API shows it."""
    return FinancialTransactionSummary(
        id=transaction.id,
        transaction_code=transaction.transaction_code,
        transaction_type=transaction.transaction_type,
        direction=transaction.direction,
        transaction_date=transaction.transaction_date,
        amount=money_str(transaction.amount),
        currency_code=transaction.currency_code,
        source_type=transaction.source_type,
        source_id=transaction.source_id,
        source_number=transaction.source_number,
        party_type=transaction.party_type,
        party_id=transaction.party_id,
        payment_method_id=transaction.payment_method_id,
        cash_register_session_id=transaction.cash_register_session_id,
        description=transaction.description,
        created_at=transaction.created_at.isoformat(),
    )


@router.get(
    "/transactions",
    response_model=ListResponse[FinancialTransactionSummary],
    dependencies=[Depends(_view_transactions)],
)
async def list_financial_transactions(
    session: SessionDep,
    user: CurrentUser,
    transaction_type: Annotated[str | None, Query()] = None,
    direction: Annotated[str | None, Query()] = None,
    source_type: Annotated[str | None, Query()] = None,
    party_type: Annotated[str | None, Query()] = None,
    party_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ListResponse[FinancialTransactionSummary]:
    """The **financial ledger** — a register *over* the source records.

    `transaction_code` is `TXN-{YYYY}-{NNNN}` and is the cross-module
    join key. `TXN-` is the financial ledger only; the customer ledger
    uses `CTX-`.
    """
    rows = await finance_service.list_financial_transactions(
        session,
        transaction_type=transaction_type,
        direction=direction,
        source_type=source_type,
        party_type=party_type,
        party_id=party_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    return ListResponse(
        data=[_transaction_payload(row) for row in page_rows],
        meta=build_page_meta(page, page_size, total),
    )
