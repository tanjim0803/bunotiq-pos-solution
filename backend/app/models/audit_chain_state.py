"""`audit_chain_state` — the head of the audit hash chain.

A single row that records where the audit trail's hash chain currently
ends, so that verification has a known starting point and so that
resetting the chain is an explicit, visible act rather than a silent
truncation of the evidence.

The row is maintained by the `bunotiq_audit_chain()` trigger on
`audit_logs`, which takes `FOR UPDATE` on it — that row lock is what
serialises two concurrent inserts into the same chain position.

It is **not** a business table. It holds no pharmacy data, no PHI and no
money; it holds the integrity state of the evidence.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AuditChainState(Base):
    """The head of the audit hash chain. Exactly one row, with `id = 1`."""

    __tablename__ = "audit_chain_state"

    __table_args__ = (
        # The table holds one row. A second row would be a second chain,
        # which is exactly the ambiguity the chain exists to remove.
        {"sqlite_autoincrement": False},
    )

    #: Always 1. The CHECK constraint in the migration enforces it.
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, server_default=text("1"), autoincrement=False
    )

    #: The `row_hash` of the most recent row in the chain.
    last_hash: Mapped[str | None] = mapped_column(String(64))

    #: How many rows are in the chain.
    row_count: Mapped[int] = mapped_column(
        BigInteger, server_default=text("0"), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
