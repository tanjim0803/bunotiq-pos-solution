"""Cash register, expense, income and ledger bodies.

This module holds the Finance group's request and response shapes. Every
money field crosses the wire as a **string**, because a JSON number is a
float and a float is never money.

Three rules run through all of it:

- **No client-sent total is ever trusted.** `expected_cash` and
  `variance_amount` are **absent** from the close body — the server
  computes them from the session's own cash movements. A field the client
  cannot send cannot be tampered with.
- **The document numbers are server-minted.** `expense_number`,
  `income_number` and `transaction_code` are never client-writable.
- **The category and source vocabularies are closed.** `category` and
  `source` are `Literal`s, not free strings, so an unknown value is a
  `422` at the edge rather than a mystery in the ledger.
"""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

#: The expense category vocabulary (data-dictionary §11.4).
ExpenseCategory = Literal[
    "rent",
    "utilities",
    "salary",
    "transport",
    "maintenance",
    "supplies",
    "other",
]

#: The income source vocabulary (data-dictionary §11.5).
IncomeSource = Literal["sales", "services", "refunds", "other"]

#: The register session status vocabulary (data-dictionary §11.2).
RegisterSessionStatus = Literal["open", "closed", "reviewed"]

#: The expense and income status vocabulary.
FinanceStatus = Literal["draft", "posted", "cancelled"]


# --- cash registers ----------------------------------------------------------


class CashRegisterSummary(BaseModel):
    """One cash register, as the register list shows it."""

    id: uuid.UUID
    name: str
    location_id: uuid.UUID | None
    is_active: bool
    current_session_id: uuid.UUID | None = None
    current_session_status: str | None = None
    created_at: str


class CashRegisterCreate(BaseModel):
    """A new cash register."""

    name: str = Field(min_length=1, max_length=120)
    location_id: uuid.UUID | None = None
    is_active: bool = True


# --- register sessions -------------------------------------------------------


class RegisterSessionSummary(BaseModel):
    """One register session, as the session list shows it."""

    id: uuid.UUID
    cash_register_id: uuid.UUID
    register_name: str | None = None
    status: str
    opened_by: uuid.UUID
    opened_at: str
    closed_by: uuid.UUID | None = None
    closed_at: str | None = None
    reviewed_by: uuid.UUID | None = None
    reviewed_at: str | None = None
    opening_float: str
    closing_counted: str | None = None
    expected_cash: str
    variance_amount: str
    variance_note: str | None = None
    total_sales_amount: str
    total_cash_in: str
    total_cash_out: str


class RegisterSessionCreate(BaseModel):
    """Open a register session.

    `opening_float` is the cash the drawer starts with. The server writes
    it as an `opening_float` cash movement, so the drawer is accounted for
    from the first moment rather than from the first sale.
    """

    cash_register_id: uuid.UUID
    opening_float: str = Field(default="0", ge="0")
    note: str | None = Field(default=None, max_length=250)


class RegisterSessionClose(BaseModel):
    """Close a register session.

    **The client sends what it counted, not what the drawer should have
    held.** `expected_cash` and `variance_amount` are absent by design —
    the server computes them from the session's own cash movements.
    """

    closing_counted: str = Field(ge="0")
    variance_note: str | None = Field(default=None, max_length=500)


class RegisterSessionReview(BaseModel):
    """Mark a closed session's variance as reviewed."""

    note: str | None = Field(default=None, max_length=500)


# --- cash movements ----------------------------------------------------------


class CashMovementSummary(BaseModel):
    """One cash movement, as the movement list shows it."""

    id: uuid.UUID
    cash_register_session_id: uuid.UUID | None
    movement_type: str
    direction: str
    amount: str
    balance_after: str
    description: str | None = None
    reference_type: str | None = None
    reference_id: uuid.UUID | None = None
    occurred_at: str
    created_by: uuid.UUID | None = None


# --- expenses ----------------------------------------------------------------


class ExpenseSummary(BaseModel):
    """One expense, as the expense list shows it."""

    id: uuid.UUID
    expense_number: str
    expense_date: date
    category: str
    description: str
    payment_method_id: uuid.UUID
    payment_method_code: str | None = None
    amount: str
    tax_amount: str
    vendor_name: str | None = None
    receipt_number: str | None = None
    cash_register_session_id: uuid.UUID | None = None
    status: str
    notes: str | None = None
    created_by: uuid.UUID
    created_at: str
    updated_at: str


class ExpenseCreate(BaseModel):
    """A new expense.

    `expense_number` is **absent by design** — the server mints it.

    `cash_register_session_id` is required for a **cash** expense; the
    server refuses a cash expense that is not in a drawer.
    """

    expense_date: date
    category: ExpenseCategory
    description: str = Field(min_length=1, max_length=250)
    payment_method_id: uuid.UUID
    amount: str = Field(gt="0")
    tax_amount: str = Field(default="0", ge="0")
    vendor_name: str | None = Field(default=None, max_length=200)
    receipt_number: str | None = Field(default=None, max_length=60)
    cash_register_session_id: uuid.UUID | None = None
    notes: str | None = None


class ExpenseUpdate(BaseModel):
    """A change to an expense. Every field is optional.

    A **posted** expense's amount and tax cannot be edited — money that has
    been recorded is corrected by cancelling, not by rewriting. The server
    refuses the edit.
    """

    expense_date: date | None = None
    category: ExpenseCategory | None = None
    description: str | None = Field(default=None, min_length=1, max_length=250)
    payment_method_id: uuid.UUID | None = None
    amount: str | None = Field(default=None, gt="0")
    tax_amount: str | None = Field(default=None, ge="0")
    vendor_name: str | None = Field(default=None, max_length=200)
    receipt_number: str | None = Field(default=None, max_length=60)
    notes: str | None = None


class ExpenseCancel(BaseModel):
    """Cancel an expense."""

    reason: str = Field(min_length=1, max_length=500)


# --- income ------------------------------------------------------------------


class IncomeSummary(BaseModel):
    """One income entry, as the income list shows it."""

    id: uuid.UUID
    income_number: str
    income_date: date
    source: str
    description: str
    amount: str
    payment_method_id: uuid.UUID | None = None
    payment_method_code: str | None = None
    reference_type: str | None = None
    reference_id: uuid.UUID | None = None
    cash_register_session_id: uuid.UUID | None = None
    status: str
    notes: str | None = None
    created_by: uuid.UUID
    created_at: str
    updated_at: str


class IncomeCreate(BaseModel):
    """A new income entry.

    `income_number` is **absent by design** — the server mints it.
    """

    income_date: date
    source: IncomeSource
    description: str = Field(min_length=1, max_length=250)
    amount: str = Field(gt="0")
    payment_method_id: uuid.UUID | None = None
    reference_type: str | None = Field(default=None, max_length=30)
    reference_id: uuid.UUID | None = None
    cash_register_session_id: uuid.UUID | None = None
    notes: str | None = None


class IncomeCancel(BaseModel):
    """Cancel an income entry."""

    reason: str = Field(min_length=1, max_length=500)


# --- the financial ledger ----------------------------------------------------


class FinancialTransactionSummary(BaseModel):
    """One ledger row, as the transaction list shows it."""

    id: uuid.UUID
    transaction_code: str
    transaction_type: str
    direction: str
    transaction_date: date
    amount: str
    currency_code: str
    source_type: str
    source_id: uuid.UUID
    source_number: str | None = None
    party_type: str | None = None
    party_id: uuid.UUID | None = None
    payment_method_id: uuid.UUID | None = None
    cash_register_session_id: uuid.UUID | None = None
    description: str | None = None
    created_at: str
