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
    low_stock_alert_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    expiry_alert_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="90"
    )
