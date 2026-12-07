"""The business settings.

The pharmacy's settings live in **one row**, and everything reads them
from here: the till (the invoice prefix, the rounding rule), the
printer (the receipt footer and terms), the dashboard (the currency),
and the reports.

Two rules:

- **A change is explicit.** An omitted field is left alone. A partial
  update that sent `null` for everything would wipe the shop's name and
  its receipt footer, and the receipt is the customer's proof.
- **The row is not created.** The migration seeds it. A missing row is
  a corrupted installation, and failing loudly beats printing receipts
  with a default tax rate the shop never chose.
"""

from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business_settings import BusinessSettings

#: The fields that may be changed, and the type each one is stored as.
#:
#: The list is here rather than being derived from the model so that a
#: new column on the model cannot become a settable field by accident.
#: A column added for an internal purpose — a migration marker, a
#: denormalised count — must not be writable from the settings screen.
EDITABLE_FIELDS: tuple[str, ...] = (
    "business_name",
    "business_type",
    "currency_code",
    "currency_symbol",
    "timezone",
    "locale",
    "invoice_prefix",
    "invoice_number_format",
    "fiscal_year_start_month",
    "rounding_rule",
    "rounding_amount",
    "default_credit_limit",
    "allow_negative_stock",
    "receipt_footer",
    "receipt_terms",
    "paper_size",
    "receipt_show_logo",
    "receipt_show_tax_breakdown",
    "receipt_show_discount_lines",
    "receipt_show_signature",
    "receipt_auto_print",
    "low_stock_alert_enabled",
    "expiry_alert_days",
)

#: The fields that hold money, and are therefore stored as `Decimal`.
_DECIMAL_FIELDS = ("rounding_amount", "default_credit_limit")


async def load(session: AsyncSession) -> BusinessSettings:
    """The single business-settings row."""
    settings = (
        await session.execute(select(BusinessSettings).limit(1))
    ).scalar_one_or_none()
    if settings is None:
        # The migration seeds it, so this is a corrupted installation
        # rather than a normal state. Failing loudly beats pricing
        # against defaults the shop never chose.
        raise RuntimeError("The business_settings row is missing. Run the migrations.")
    return settings


async def update(session: AsyncSession, changes: dict[str, Any]) -> BusinessSettings:
    """Apply a change to the settings.

    Only the fields in `EDITABLE_FIELDS` are applied, and only the ones
    that were actually sent. A field that was not sent is left alone.

    The row is re-read after the flush, because `updated_at` carries
    `onupdate=func.now()` — the flush **expires** it, and reading an
    expired attribute outside the greenlet that owns the session
    raises `MissingGreenlet`.
    """
    settings = await load(session)

    for field, value in changes.items():
        if field not in EDITABLE_FIELDS or value is None:
            continue

        if field in _DECIMAL_FIELDS:
            setattr(settings, field, Decimal(str(value)))
        else:
            setattr(settings, field, value)

    await session.flush()

    refreshed = (
        await session.execute(
            select(BusinessSettings).where(BusinessSettings.id == settings.id)
        )
    ).scalar_one()
    return refreshed
