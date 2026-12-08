"""Sales request and response bodies.

**Money and quantities travel as strings, at the column's own scale.**
`12.50` is not `12.5`, and a float would round the amount the customer
pays. A quantity is `20.000` because the shelf holds fractions of a unit.
The two are formatted by separate helpers, so a `NUMERIC(14,2)` and a
`NUMERIC(14,3)` can never be confused.

The **validate** request carries only the *intent* — which medicine, which
quantity, which unit, and the discount the cashier applied. It carries no
price and no total, because the server ignores those anyway and reading
them would suggest they mean something.
"""

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# --- the requests ------------------------------------------------------------


class SaleItemInput(BaseModel):
    """One line of the cart, as the client sent it.

    `batch_id` may be null: the server then selects the FEFO batch and
    says so in the response (api-contracts §5.1).
    """

    medicine_id: uuid.UUID
    batch_id: uuid.UUID | None = None
    quantity: str = Field(..., description="A NUMERIC(14,3) string")
    unit_id: uuid.UUID
    #: The discount the cashier applied, as a **percentage number**.
    #: `10.0000` is 10%. A tax *rate* is a ratio; a discount is not.
    discount_percent: str = Field(default="0.0000")
    #: The reason for a manual batch override (DEC-5).
    batch_override_reason: str | None = None


class SalePaymentInput(BaseModel):
    """One tender."""

    payment_method_id: uuid.UUID
    amount: str = Field(..., description="A NUMERIC(14,2) string")
    reference_number: str | None = None


class SaleValidateRequest(BaseModel):
    """The dry run. Nothing is written."""

    customer_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    items: list[SaleItemInput] = Field(..., min_length=1)
    invoice_discount_amount: str = "0.00"
    prescription_id: uuid.UUID | None = None


class SaleCreateRequest(BaseModel):
    """The checkout.

    **Client-sent prices, tax rates and totals are ignored.** Only the
    medicine, the batch, the quantity, the unit, the discount *intent*, the
    payment methods and the references are read (api-contracts §5.1).
    """

    #: The offline client's UUID. The primary duplicate guard for an
    #: offline sale — a repeat with the same value returns the original
    #: sale with `200`.
    local_sale_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    cash_register_session_id: uuid.UUID | None = None
    source: str = "online"
    device_id: uuid.UUID | None = None
    client_created_at: str | None = None
    prescription_id: uuid.UUID | None = None
    customer_note: str | None = None
    invoice_discount_amount: str = "0.00"
    items: list[SaleItemInput] = Field(..., min_length=1)
    #: The tenders. **A sale at the till must be tendered**, so the router
    #: refuses an empty list — but the *model* does not, because a sale
    #: raised by the dispensing path may legitimately be posted unpaid (a
    #: prescription on account). The rule belongs to the till, not to the
    #: document.
    payments: list[SalePaymentInput] = Field(default_factory=list)
    #: The cash the customer handed over. Change is computed server-side.
    tender_amount: str | None = None


# --- the validate response ----------------------------------------------------


class LineProblem(BaseModel):
    """A machine-readable problem on one line.

    The frontend renders the **code** through the message catalogue. The
    API never sends a display string (api-contracts §1.3).
    """

    code: str
    params: dict[str, Any] = Field(default_factory=dict)


class ValidatedLine(BaseModel):
    """One priced line, with the problems found on it."""

    line_index: int
    medicine_id: uuid.UUID
    batch_id: uuid.UUID | None
    suggested_batch_id: uuid.UUID | None
    suggested_batch_reason: str | None
    quantity: str
    unit_id: uuid.UUID
    unit_price: str
    unit_cost: str
    discount_percent: str
    discount_amount: str
    tax_rule_id: uuid.UUID | None
    tax_rate: str
    tax_amount: str
    line_total: str
    available_quantity: str
    problems: list[LineProblem] = Field(default_factory=list)


class CartTotals(BaseModel):
    """The authoritative totals.

    The order is fixed: the subtotal is before tax and before the invoice
    discount; the rounding is applied last, once.
    """

    subtotal: str
    line_discount_total: str
    tax_total: str
    invoice_discount_amount: str
    rounding_amount: str
    grand_total: str


class SaleValidateResponse(BaseModel):
    """The dry run's answer.

    Line-level problems come back **in the body**, not as an HTTP error, so
    the cart can show all of them at once (api-contracts §5.1).
    """

    valid: bool
    items: list[ValidatedLine]
    totals: CartTotals
    currency_code: str = "BDT"


# --- the sale response --------------------------------------------------------


class SaleUnitRef(BaseModel):
    """The unit a line was sold in."""

    id: uuid.UUID
    code: str
    name: str


class SalePaymentMethodRef(BaseModel):
    """The tender a payment was taken in."""

    id: uuid.UUID
    code: str
    name: str


class SaleCustomerRef(BaseModel):
    """The customer a sale was attached to."""

    id: uuid.UUID
    customer_code: str
    name: str


class SaleLocationRef(BaseModel):
    """Where the sale happened."""

    id: uuid.UUID
    name: str


class SaleItemSummary(BaseModel):
    """One line of a posted sale.

    Every snapshot the receipt needs is here: the medicine name, the
    generic name, the batch number, the expiry date and the manufacturer.
    """

    id: uuid.UUID
    line_index: int
    medicine_id: uuid.UUID
    medicine_name: str
    generic_name: str | None
    batch_id: uuid.UUID
    batch_number: str
    expiry_date: str
    manufacturer: str | None
    quantity: str
    unit: SaleUnitRef
    unit_price: str
    unit_cost_snapshot: str
    discount_percent: str
    discount_amount: str
    tax_rate: str
    tax_amount: str
    line_total: str
    is_prescription_item: bool


class SalePaymentSummary(BaseModel):
    """One tender of a posted sale."""

    id: uuid.UUID
    payment_method: SalePaymentMethodRef
    amount: str
    applied_amount: str
    change_amount: str
    reference_number: str | None
    is_store_credit: bool
    status: str


class SaleSummary(BaseModel):
    """A posted sale.

    The receipt renders **from this**, never from local cart state
    (spec §5.9). The receipt total equals the ledger total, including tax
    and discount lines.
    """

    id: uuid.UUID
    sale_number: str
    status: str
    payment_status: str
    source: str
    customer: SaleCustomerRef | None
    location: SaleLocationRef
    cash_register_session_id: uuid.UUID | None
    currency_code: str
    subtotal: str
    line_discount_total: str
    invoice_discount_amount: str
    tax_total: str
    rounding_amount: str
    grand_total: str
    paid_amount: str
    change_amount: str
    balance_due: str
    posted_at: str | None
    items: list[SaleItemSummary] = Field(default_factory=list)
    payments: list[SalePaymentSummary] = Field(default_factory=list)


class SaleListItem(BaseModel):
    """One row of the sales list."""

    id: uuid.UUID
    sale_number: str
    status: str
    payment_status: str
    source: str
    customer_name: str | None
    customer_id: uuid.UUID | None
    location_id: uuid.UUID
    currency_code: str
    subtotal: str
    tax_total: str
    grand_total: str
    paid_amount: str
    balance_due: str
    created_by: uuid.UUID
    created_at: str
    posted_at: str | None


class PaymentMethodSummary(BaseModel):
    """One tender the till accepts.

    "Mixed" is a **derived display value** for a sale with more than one
    tender — it has no row and is never seeded (DEC-10).

    `is_active` is carried so that a screen showing the shop's tenders
    can say which of them are in use. `GET /payment-methods` filters on
    it, so the till's buttons and the settings screen read the same
    answer.
    """

    id: uuid.UUID
    code: str
    name: str
    is_cash: bool
    is_credit: bool
    requires_reference: bool
    is_online: bool
    is_active: bool
    sort_order: int


class PaymentMethodUpdate(BaseModel):
    """A change to one of the shop's tenders.

    **Only `is_active` is changeable.** A tender's `code`, its name
    and the traits the till reads (`is_cash`, `is_credit`,
    `requires_reference`, `is_online`) are the shape of the tender
    itself: the receipt prints the name, and the sale's payment rows
    are computed from the traits. Changing one of them underneath the
    history would make a receipt printed last month disagree with the
    tender it was taken against.

    **Turning a tender off is a deactivation, not a delete.** A tender
    that has been used on a posted sale keeps its row, because the
    sale's `payment_method_id` points at it and the receipt must keep
    its reference.
    """

    model_config = ConfigDict(extra="forbid")

    is_active: bool = Field(description="Whether the shop still accepts this tender.")


# --- the additional-tender request --------------------------------------------


class SalePaymentCreateRequest(BaseModel):
    """One additional tender against a posted sale.

    For example a card payment settling the balance left by a cash
    tender. The sale's `payment_status` is recomputed from the sum of the
    tenders on every write — it is never accepted from a client
    (data-dictionary §9.1).
    """

    payment_method_id: uuid.UUID
    amount: str = Field(..., description="A NUMERIC(14,2) string")
    reference_number: str | None = None


# --- the void request ----------------------------------------------------------


class SaleVoidRequest(BaseModel):
    """The reason a sale is voided.

    A void is never silent: the reason is recorded on the sale and in the
    audit trail, because the stock comes back and the money goes back.
    """

    reason: str = Field(..., min_length=1, max_length=500)


# --- the return request --------------------------------------------------------


class SaleReturnItemInput(BaseModel):
    """One line of a return.

    `sale_item_id` names the line being returned. The money is read from
    that line's **snapshots** — the original unit price, the original
    discount share and the original tax share — so the refund is a refund
    of what the customer actually paid, not a repricing at today's price
    (ACC-7).
    """

    sale_item_id: uuid.UUID
    quantity: str = Field(..., description="A NUMERIC(14,3) string")
    #: The portion that goes back on the shelf. It may be **less** than
    #: the quantity returned — a damaged box is returned but not restocked.
    restock_quantity: str = Field(default="0.000")
    #: `return_to_stock`, `quarantine` or `dispose`.
    disposition: str = Field(default="return_to_stock")
    reason_note: str | None = None


class SaleReturnCreateRequest(BaseModel):
    """A return against a posted sale.

    The refund is computed **from the original sale lines**, never from
    today's price. Restock is approved **per item**, so an item that is
    not restocked changes the money but not the stock (ACC-7).
    """

    reason_code: str = Field(..., min_length=1, max_length=40)
    reason_note: str | None = None
    #: The return-level summary of the per-item restock decisions.
    restock_approved: bool = False
    items: list[SaleReturnItemInput] = Field(..., min_length=1)
    refund_amount: str = Field(default="0.00")
    refund_method_id: uuid.UUID | None = None
    #: A **cash** refund needs explicit approval, and it is audited
    #: (DEC-18).
    cash_refund_approved: bool = False


# --- the return response -------------------------------------------------------


class SaleReturnItemSummary(BaseModel):
    """One line of a return."""

    id: uuid.UUID
    sale_item_id: uuid.UUID
    medicine_id: uuid.UUID
    batch_id: uuid.UUID
    quantity: str
    unit_price: str
    discount_amount: str
    tax_amount: str
    line_total: str
    restock_quantity: str
    disposition: str


class SaleReturnSummary(BaseModel):
    """A return, as the counterfoil renders it."""

    id: uuid.UUID
    return_number: str
    sale_id: uuid.UUID
    status: str
    return_date: str
    reason_code: str
    reason_note: str | None
    subtotal: str
    tax_total: str
    discount_total: str
    total_amount: str
    refund_amount: str
    refund_method_id: uuid.UUID | None
    restock_approved: bool
    items: list[SaleReturnItemSummary] = Field(default_factory=list)
