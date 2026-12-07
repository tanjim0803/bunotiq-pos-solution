"""`business_settings` — business identity, currency, timezone and invoice format.

Single-row table, seeded by the migration. `allow_negative_stock` records the
decision but stays `false`: the database-level `CHECK` on stock quantity is
what actually prevents overselling, and flipping the flag requires an
authorised policy change and a migration, not a settings edit
(data-dictionary §3.2).
"""

from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class BusinessSettings(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "business_settings"

    __table_args__ = (
        CheckConstraint(
            "rounding_rule IN ('nearest_0.01','nearest_0.05','nearest_0.10','none')",
            name="rounding_rule",
        ),
        CheckConstraint(
            "fiscal_year_start_month BETWEEN 1 AND 12",
            name="fiscal_year_start_month",
        ),
        CheckConstraint("default_credit_limit >= 0", name="default_credit_limit"),
        CheckConstraint("expiry_alert_days >= 0", name="expiry_alert_days"),
        # The paper the receipt is laid out for. Constrained in the
        # database so a bad value cannot be written by a migration, a
        # console, or a hand-edited row.
        CheckConstraint(
            "paper_size IN ('thermal-80','thermal-58','a4','letter')",
            name="paper_size",
        ),
        # Only one settings row is permitted.
        UniqueConstraint("business_name", name="uq_business_settings_business_name"),
    )

    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_type: Mapped[str | None] = mapped_column(String(60))
    currency_code: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default="BDT"
    )
    currency_symbol: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="৳"
    )
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="Asia/Dhaka"
    )
    locale: Mapped[str] = mapped_column(String(10), nullable=False, server_default="en")
    invoice_prefix: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="PH"
    )
    invoice_number_format: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="{PREFIX}{YYMM}-{NNNN}"
    )
    fiscal_year_start_month: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="1"
    )
    rounding_rule: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="nearest_0.01"
    )
    rounding_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    default_credit_limit: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0"
    )
    allow_negative_stock: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    receipt_footer: Mapped[str | None] = mapped_column(Text)
    receipt_terms: Mapped[str | None] = mapped_column(Text)

    #: The paper the receipt is laid out for (spec §5.9).
    #:
    #: **This is not a preference — it is the shape of the document.**
    #: A 58 mm roll cannot carry the four-column table that an A4 sheet
    #: carries, so the layout is chosen by the paper, not by the
    #: operator's taste.
    paper_size: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="thermal-80"
    )

    #: Whether the pharmacy's logo is printed at the head of a receipt.
    #:
    #: Off by default because `pharmacy_profile.logo_url` is usually
    #: empty, and a receipt with a broken image in it is worse than a
    #: receipt without one.
    receipt_show_logo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    #: Whether the tax is broken out on its own line.
    #:
    #: On by default because a customer who was charged tax is entitled
    #: to see it.
    receipt_show_tax_breakdown: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    #: Whether each line's discount is printed against that line.
    receipt_show_discount_lines: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    #: Whether the pharmacist's signature is printed at the foot.
    receipt_show_signature: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    #: Whether the browser opens the print dialog by itself once a sale
    #: is posted.
    receipt_auto_print: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    low_stock_alert_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    expiry_alert_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="90"
    )

    def as_dict(self) -> dict[str, object]:
        """The settings, as the API reports them.

        The money fields are rendered as **strings**. A `Decimal` that
        becomes a JSON number becomes a float on the way to the client,
        and a float cannot hold every amount of money exactly — so the
        rounding rule the shop chose would be a rounding rule the
        browser invented.
        """
        return {
            "business_name": self.business_name,
            "business_type": self.business_type,
            "currency_code": self.currency_code,
            "currency_symbol": self.currency_symbol,
            "timezone": self.timezone,
            "locale": self.locale,
            "invoice_prefix": self.invoice_prefix,
            "invoice_number_format": self.invoice_number_format,
            "fiscal_year_start_month": self.fiscal_year_start_month,
            "rounding_rule": self.rounding_rule,
            "rounding_amount": str(self.rounding_amount),
            "default_credit_limit": str(self.default_credit_limit),
            "allow_negative_stock": self.allow_negative_stock,
            "receipt_footer": self.receipt_footer,
            "receipt_terms": self.receipt_terms,
            "paper_size": self.paper_size,
            "receipt_show_logo": self.receipt_show_logo,
            "receipt_show_tax_breakdown": self.receipt_show_tax_breakdown,
            "receipt_show_discount_lines": self.receipt_show_discount_lines,
            "receipt_show_signature": self.receipt_show_signature,
            "receipt_auto_print": self.receipt_auto_print,
            "low_stock_alert_enabled": self.low_stock_alert_enabled,
            "expiry_alert_days": self.expiry_alert_days,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
