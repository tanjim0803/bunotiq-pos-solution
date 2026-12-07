"""The receipt's payload.

**The receipt renders from this, and only from this.** Spec §5.9 says
so in one line and it is the single most load-bearing sentence in the
printing story: *"Renders from the server's returned values, never
from local cart state."*

The reason is not tidiness. A receipt is the customer's proof of what
they were charged. If the receipt were rendered from the cart that was
on the till's screen, then a price that was changed between the cart
being drawn and the sale being posted would print the old price, and
the shop's ledger and the customer's document would disagree — with the
customer holding the evidence.

So this payload carries **the server's own figures**: the line totals
the server computed, the discount it applied, the tax it charged, the
grand total it posted, and the tenders it recorded. Every one of them
is a **string**, because a `Decimal` that becomes a JSON number becomes
a float on the way to the client, and a float cannot hold every amount
of money exactly.

**The shop's identity comes from the same place.** The header, the
address, the phone, the licence number and the logo are read from
`pharmacy_profile` and `business_settings` — the rows everything else
reads — so there is one answer to "what is this shop called" rather
than one per screen.
"""

from pydantic import BaseModel, Field


class ReceiptShop(BaseModel):
    """Who the receipt is from.

    The identity printed at the head of the receipt. It comes from the
    pharmacy profile and the business settings — the same rows the
    till and the dashboard read.
    """

    name: str = Field(description="The shop's name.")
    address: str | None = Field(default=None, description="The address, on one line.")
    phone: str | None = Field(default=None, description="The phone number.")
    email: str | None = Field(default=None, description="The email address.")
    license_number: str | None = Field(
        default=None, description="The pharmacy's licence number."
    )
    logo_url: str | None = Field(
        default=None, description="The logo's URL, when the shop has one."
    )
    signature_url: str | None = Field(
        default=None,
        description="The pharmacist's signature image, when there is one.",
    )


class ReceiptItem(BaseModel):
    """One line of the receipt.

    Every figure is the server's. The medicine name is the **snapshot**
    taken at the moment of the sale, so a later rename of the medicine
    cannot rewrite what the customer was told.
    """

    medicine_name: str = Field(description="The name, as it was sold.")
    generic_name: str | None = Field(
        default=None, description="The generic name, when the medicine has one."
    )
    batch_number: str = Field(description="The batch, in Latin script.")
    expiry_date: str = Field(description="The expiry date.")
    quantity: str = Field(description="How much was sold, at the column's scale.")
    unit_name: str = Field(description="The unit it was sold in.")
    unit_price: str = Field(description="The price of one unit.")
    discount_percent: str = Field(description="The discount on this line.")
    discount_amount: str = Field(description="The money the discount took off.")
    tax_rate: str = Field(description="The tax rate on this line.")
    tax_amount: str = Field(description="The tax charged on this line.")
    line_total: str = Field(description="What this line came to.")
    is_prescription_item: bool = Field(
        description="Whether the item needs a prescription."
    )


class ReceiptPayment(BaseModel):
    """One tender on the receipt."""

    method_name: str = Field(description="The tender's name.")
    amount: str = Field(description="What was taken.")
    applied_amount: str = Field(description="What was applied to the sale.")
    change_amount: str = Field(description="The change that was given back.")
    reference_number: str | None = Field(
        default=None, description="The transaction reference, when there is one."
    )


class ReceiptPayload(BaseModel):
    """Everything the receipt prints.

    **The flags on this payload are the shop's, not the server's.** They
    come from `business_settings`, so the operator decides what the
    receipt carries: the logo, the tax breakdown, the discount lines,
    the signature.

    The paper size is here too, because it is a property of the
    document rather than of the printer — a 58 mm roll and an A4 sheet
    are different receipts, not the same receipt scaled down.
    """

    sale_id: str = Field(description="The sale's identifier.")
    sale_number: str = Field(description="The server-minted invoice number.")
    status: str = Field(description="The sale's status.")
    payment_status: str = Field(description="The sale's payment status.")
    source: str = Field(description="Where the sale came from.")

    #: Whether this is a **reprint**.
    #:
    #: The staff guide (§9.2) requires a reprinted receipt to be marked
    #: as a reprint: *"That is not a formality — the shop has to be able
    #: to tell the difference between a receipt a customer has and a
    #: receipt somebody printed twice."*
    is_reprint: bool = Field(
        default=False, description="Whether this is a reprinted receipt."
    )

    currency_code: str = Field(description="The ISO currency code.")
    currency_symbol: str = Field(description="The symbol the money is written with.")

    shop: ReceiptShop = Field(description="Who the receipt is from.")
    customer_name: str | None = Field(
        default=None, description="The customer, when the sale was attached to one."
    )
    customer_code: str | None = Field(default=None, description="The customer's code.")
    location_name: str = Field(description="Which location the sale happened at.")

    items: list[ReceiptItem] = Field(
        default_factory=list, description="The lines, in the order they were sold."
    )
    payments: list[ReceiptPayment] = Field(
        default_factory=list, description="The tenders, in the order they were taken."
    )

    subtotal: str = Field(description="The sum of the lines, before discount and tax.")
    line_discount_total: str = Field(
        description="The money the line discounts took off."
    )
    invoice_discount_amount: str = Field(
        description="The discount on the whole invoice."
    )
    tax_total: str = Field(description="The tax charged.")
    rounding_amount: str = Field(description="What the rounding moved the total by.")
    grand_total: str = Field(description="What the customer was charged.")
    paid_amount: str = Field(description="What was paid.")
    change_amount: str = Field(description="The change that was given back.")
    balance_due: str = Field(description="What is still owed.")

    posted_at: str | None = Field(default=None, description="When the sale was posted.")

    receipt_footer: str | None = Field(
        default=None, description="The line printed at the foot of the receipt."
    )
    receipt_terms: str | None = Field(
        default=None, description="The terms printed on the receipt."
    )

    paper_size: str = Field(description="The paper the receipt is laid out for.")
    show_logo: bool = Field(description="Whether the logo is printed.")
    show_tax_breakdown: bool = Field(description="Whether the tax is broken out.")
    show_discount_lines: bool = Field(
        description="Whether each line's discount is printed against that line."
    )
    show_signature: bool = Field(description="Whether the signature is printed.")
