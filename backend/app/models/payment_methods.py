"""`payment_methods` — the tenders the till accepts.

A tender is either **cash** or **credit**, never both: the `CHECK` constraint
makes that impossible, because a method that both took cash and extended
credit would make the cash drawer and the customer ledger disagree.

**"Online" and "Mixed" are not methods.** "Mixed" is a *derived display
value* for a sale that took more than one tender, and it has no row and is
never seeded (DEC-10). The seeded set is Cash, Card, Mobile Banking, Bank
Transfer and Store Credit.

A method used on a posted sale is **never deleted, only deactivated** — the
sale's payment row still points at it, and the receipt still has to render
its name.
"""

from sqlalchemy import Boolean, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The tender vocabulary (data-dictionary §3.4).
CODE_CASH = "cash"
CODE_CARD = "card"
CODE_MOBILE_BANKING = "mobile_banking"
CODE_BANK_TRANSFER = "bank_transfer"
CODE_STORE_CREDIT = "store_credit"


class PaymentMethod(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "payment_methods"

    __table_args__ = (
        # A tender is cash or credit, never both (data-dictionary §3.4).
        CheckConstraint("NOT (is_cash AND is_credit)", name="cash_or_credit"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    is_cash: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_credit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    #: Card and mobile payments carry an authorisation code; cash does not.
    requires_reference: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_online: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
