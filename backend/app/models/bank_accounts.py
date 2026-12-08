"""`bank_accounts` — the shop's own banking details.

The account the shop's customers pay into, and the account printed on
an invoice. A shop may hold several — a current account and a savings
account, or an account for collections — but exactly **one** of them is
**the default**: the one the invoice prints.

**A delete is a soft delete, and the reason is paper.** The bank
details appear on an invoice, and an invoice is a document that has
already been handed to a customer. Deleting the row would leave that
paper pointing at an account that no longer exists, and the shop would
be unable to answer "which account did we print on that invoice?".
So a deleted account keeps its row with `deleted_at` set, and the
reference survives.

**The account number is a string, not a number.** A bank account number
may carry leading zeros, and a leading zero dropped by an integer
round-trip is an account that no longer exists.

**The routing number is the Bangladesh one** — an 8-digit routing
identifier. The old frontend screen showed `021000021`, which is a real
**United States** ABA routing number, for a bank that is not this
shop's, on a screen belonging to a pharmacy in Dhaka. It is gone rather
than corrected, because a bank account number is not something to
guess at.

**The account number is a sensitive figure**, and `REDACTED_KEYS` in
`app/core/logging.py` carries `account_number` and `routing_number` so
that a request body logged whole cannot carry the shop's banking detail
into the log store.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class BankAccount(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "bank_accounts"

    __table_args__ = (
        # One default account at a time, among the accounts that are
        # still live. A deleted or deactivated account releases the
        # default — the shop's printed default must be an account it can
        # actually print.
        Index(
            "uq_bank_accounts_one_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default AND is_active AND deleted_at IS NULL"),
        ),
        Index("ix_bank_accounts_is_active_deleted_at", "is_active", "deleted_at"),
    )

    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    #: The name the account is held in — usually the pharmacy's own
    #: trading name, but not always.
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: The account number. **A string**: it may carry leading zeros.
    account_number: Mapped[str] = mapped_column(String(64), nullable=False)
    #: The **Bangladesh** routing identifier. Optional, because a shop
    #: may be paid into a wallet rather than into a branch account.
    routing_number: Mapped[str | None] = mapped_column(String(32))
    branch: Mapped[str | None] = mapped_column(String(120))

    #: Whether this is **the** account printed on an invoice.
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    #: Set when the account is retired. The row survives so that a
    #: printed invoice keeps its reference.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def as_dict(self) -> dict[str, Any]:
        """The account, as the API reports it.

        The account number and the routing number are carried **whole**:
        the owner typed them in and needs to read them back to check
        them against the bank's own paper. They are redacted from the
        **logs**, not from the owner.
        """
        return {
            "id": str(self.id),
            "bank_name": self.bank_name,
            "account_name": self.account_name,
            "account_number": self.account_number,
            "routing_number": self.routing_number,
            "branch": self.branch,
            "is_default": self.is_default,
            "is_active": self.is_active,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
