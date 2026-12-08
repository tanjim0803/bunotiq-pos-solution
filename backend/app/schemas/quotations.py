"""Quotation request and response bodies.

**Money and quantities travel as strings, at the column's own scale.**
`12.50` is not `12.5`, and a float would round the amount the customer
is quoted. A quantity is `20.000` because the shelf holds fractions of a
unit.

**The request carries no price and no total.** The server is the sole
authority on price, discount, tax and totals (ACC-16): a client-sent
price is ignored and recomputed, never compared. A field that is
accepted and ignored is a field that invites a client to trust it, so
the schema does not have one. The **discount** is the exception — it is
an *intent* the operator applies, and the server prices it the same way
it prices the POS's manual discount.

**The schema refuses unknown fields.** Pydantic ignores them by
default, so `{"unit_prce": "10"}` would be silently dropped and the
request would return `200` as a no-op. `extra="forbid"` refuses a typo
at the edge instead.
"""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

# --- the requests ------------------------------------------------------------


class QuotationItemInput(BaseModel):
    """One line of a quotation, as the client sent it.

    `batch_id` may be null: the quote is then for the medicine, without
    pinning a batch. A quotation does **not** run the FEFO selection,
    because a quote that silently picked a batch would be promising a
    batch the customer never agreed to.
    """

    model_config = ConfigDict(extra="forbid")

    medicine_id: uuid.UUID
    batch_id: uuid.UUID | None = None
    quantity: str = Field(..., description="A NUMERIC(14,3) string")
    unit_id: uuid.UUID
    #: The discount the operator applied, as a **percentage number**.
    #: `10.0000` is 10%. A tax *rate* is a ratio; a discount is not.
    discount_percent: str = Field(default="0.0000")
    notes: str | None = None


class QuotationCreateRequest(BaseModel):
    """Raise a quotation.

    **Client-sent prices, tax rates and totals are refused**, because
    the schema does not have those fields at all.
    """

    model_config = ConfigDict(extra="forbid")

    customer_id: uuid.UUID | None = None
    #: The last day the quote is good for. Null means it does not expire.
    valid_until: date | None = None
    notes: str | None = None
    terms: str | None = None
    items: list[QuotationItemInput] = Field(..., min_length=1)


class QuotationUpdateRequest(BaseModel):
    """Change a quotation that is still a draft.

    Every field is optional. A request with no field is accepted and
    changes nothing, which is a no-op rather than an error — the
    operator pressed save on an unchanged form.
    """

    model_config = ConfigDict(extra="forbid")

    valid_until: date | None = None
    notes: str | None = None
    terms: str | None = None
    #: The lines. When present, the quotation's lines are **replaced**
    #: and its totals are recomputed by the server.
    items: list[QuotationItemInput] | None = Field(default=None, min_length=1)


class QuotationRejectRequest(BaseModel):
    """Why the customer declined the quotation."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class QuotationConvertRequest(BaseModel):
    """Turn an accepted quotation into a sale.

    **The prices are re-resolved at the server** (DEC-14), so this body
    carries no price. It may carry a **tender**: a converted quotation
    is usually unpaid, because agreeing to a price is not the same as
    paying, but the till may settle it at the counter.
    """

    model_config = ConfigDict(extra="forbid")

    payment_method_id: uuid.UUID | None = None
    #: The cash the customer handed over. Change is computed server-side.
    tender_amount: str | None = None
    #: The open cash register session the tender is taken against.
    #:
    #: A **cash** sale needs an open session (DEC-15), so a conversion
    #: that takes cash must name one. A conversion that takes no tender
    #: names none, and needs none.
    cash_register_session_id: uuid.UUID | None = None


# --- the responses -----------------------------------------------------------


class QuotationCustomerRef(BaseModel):
    """The customer a quotation was raised for."""

    id: uuid.UUID
    customer_code: str
    name: str


class QuotationLocationRef(BaseModel):
    """Where the quotation was raised."""

    id: uuid.UUID
    name: str


class QuotationItemSummary(BaseModel):
    """One line of a quotation.

    The **snapshots** are what the printed quote renders from: the name
    as quoted, the price, the discount and the tax rate. A later price
    change cannot rewrite what the customer was told.
    """

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    batch_id: uuid.UUID | None
    unit_id: uuid.UUID
    quantity: str
    unit_price: str
    discount_percent: str
    discount_amount: str
    tax_rate: str
    tax_amount: str
    line_total: str
    #: A **display snapshot** of what the shelf held when the quote was
    #: raised. Not a reservation and not a live figure.
    available_quantity: str
    notes: str | None
    sort_order: int


class QuotationListItem(BaseModel):
    """One row of the quotations list."""

    id: uuid.UUID
    quotation_number: str
    status: str
    customer_id: uuid.UUID | None
    customer_name: str | None
    location_id: uuid.UUID
    currency_code: str
    subtotal: str
    discount_total: str
    tax_total: str
    grand_total: str
    quotation_date: str
    valid_until: str | None
    converted_sale_id: uuid.UUID | None
    created_by: uuid.UUID
    created_at: str
    item_count: int = 0


class QuotationSummary(BaseModel):
    """A quotation, with its lines.

    This is what the quotation screen renders from.
    """

    id: uuid.UUID
    quotation_number: str
    status: str
    customer: QuotationCustomerRef | None
    location: QuotationLocationRef
    currency_code: str
    subtotal: str
    discount_total: str
    tax_total: str
    grand_total: str
    quotation_date: str
    valid_until: str | None
    notes: str | None
    terms: str | None
    converted_sale_id: uuid.UUID | None
    sent_at: str | None
    responded_at: str | None
    converted_at: str | None
    created_by: uuid.UUID
    created_at: str
    updated_at: str
    items: list[QuotationItemSummary] = Field(default_factory=list)


class QuotationConvertedSummary(BaseModel):
    """The answer to a conversion.

    Both documents are here: the quotation that became a sale, and the
    sale it became. The sale is a **new** document — the quotation was
    not mutated into one.
    """

    quotation: QuotationSummary
    sale_id: uuid.UUID
    sale_number: str


__all__ = [
    "QuotationConvertRequest",
    "QuotationConvertedSummary",
    "QuotationCreateRequest",
    "QuotationCustomerRef",
    "QuotationItemInput",
    "QuotationItemSummary",
    "QuotationListItem",
    "QuotationLocationRef",
    "QuotationRejectRequest",
    "QuotationSummary",
    "QuotationUpdateRequest",
]
