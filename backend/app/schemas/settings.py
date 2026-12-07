"""The business settings' response bodies.

The settings are read by the till (the invoice prefix, the rounding
rule, the currency) and by the printer (the receipt footer, the
terms). They are also **edited** on the Settings screens, so the write
bodies live here too.

Every field is named explicitly. The settings row is a single row that
every part of the system reads, and a blanket "return the ORM object"
would put the internal identifiers on the wire.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class BusinessSettingsResponse(BaseModel):
    """The pharmacy's business settings."""

    business_name: str = Field(
        description="The shop's name, as it appears on a receipt."
    )
    business_type: str | None = Field(
        default=None, description="The kind of shop, for the receipt's header."
    )
    currency_code: str = Field(description="The ISO currency code, for example `BDT`.")
    currency_symbol: str = Field(description="The symbol the money is written with.")
    timezone: str = Field(description="The shop's timezone, for the business date.")
    locale: str = Field(description="The locale the shop's dates are written in.")
    invoice_prefix: str = Field(description="The prefix every invoice number carries.")
    invoice_number_format: str = Field(
        description="The template the invoice number is built from."
    )
    fiscal_year_start_month: int = Field(
        description="The month the shop's financial year starts in."
    )
    rounding_rule: str = Field(description="How the final amount is rounded.")
    rounding_amount: str = Field(description="The amount the rounding is to.")
    default_credit_limit: str = Field(description="The credit a new customer is given.")
    allow_negative_stock: bool = Field(
        description="Whether stock is allowed to go below zero."
    )
    receipt_footer: str | None = Field(
        default=None, description="The line printed at the foot of a receipt."
    )
    receipt_terms: str | None = Field(
        default=None, description="The terms printed on a receipt."
    )
    paper_size: str = Field(
        description=(
            "The paper the receipt is laid out for: `thermal-80`, "
            "`thermal-58`, `a4` or `letter`."
        )
    )
    receipt_show_logo: bool = Field(
        description="Whether the pharmacy's logo is printed on a receipt."
    )
    receipt_show_tax_breakdown: bool = Field(
        description="Whether the tax is broken out on its own line."
    )
    receipt_show_discount_lines: bool = Field(
        description="Whether each line's discount is printed against that line."
    )
    receipt_show_signature: bool = Field(
        description="Whether the pharmacist's signature is printed at the foot."
    )
    receipt_auto_print: bool = Field(
        description="Whether the print dialog opens by itself after a sale."
    )
    low_stock_alert_enabled: bool = Field(
        description="Whether the low-stock alert is shown."
    )
    expiry_alert_days: int = Field(
        description="How many days ahead the expiry alert looks."
    )
    updated_at: datetime | None = Field(
        default=None, description="When the settings were last changed."
    )


class BusinessSettingsUpdate(BaseModel):
    """The settings an operator may change.

    Every field is **optional**, and an omitted field is left alone.
    A PUT that omitted a field would otherwise clear it, and the shop's
    receipt footer would disappear because somebody saved an unrelated
    change.
    """

    business_name: str | None = Field(default=None, min_length=1, max_length=200)
    business_type: str | None = Field(default=None, max_length=60)
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    currency_symbol: str | None = Field(default=None, min_length=1, max_length=10)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    locale: str | None = Field(default=None, min_length=2, max_length=10)
    invoice_prefix: str | None = Field(default=None, min_length=1, max_length=10)
    invoice_number_format: str | None = Field(default=None, min_length=1, max_length=40)
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)
    rounding_rule: str | None = Field(default=None, min_length=1, max_length=20)
    rounding_amount: str | None = Field(default=None, max_length=14)
    default_credit_limit: str | None = Field(default=None, max_length=14)
    allow_negative_stock: bool | None = None
    receipt_footer: str | None = Field(default=None, max_length=1000)
    receipt_terms: str | None = Field(default=None, max_length=1000)
    paper_size: str | None = Field(
        default=None,
        pattern="^(thermal-80|thermal-58|a4|letter)$",
        description="The paper the receipt is laid out for.",
    )
    receipt_show_logo: bool | None = None
    receipt_show_tax_breakdown: bool | None = None
    receipt_show_discount_lines: bool | None = None
    receipt_show_signature: bool | None = None
    receipt_auto_print: bool | None = None
    low_stock_alert_enabled: bool | None = None
    expiry_alert_days: int | None = Field(default=None, ge=0, le=365)
