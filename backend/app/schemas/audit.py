"""The schemas for the audit trail's integrity check.

The verification endpoint returns a **report**, not a row. It says
whether the chain is intact, how many rows were checked, and where the
first break is — with enough detail for an operator to act on, and
nothing that would leak the contents of the trail itself.

The break report is deliberately bounded: a wholesale tamper breaks every
row, and returning all of them would be a denial of service in its own
right. The count is exact; the list is capped.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AuditLogRow(BaseModel):
    """One row of the audit trail.

    The field list is **explicit**. A response model that returned the
    ORM object would carry whatever the table happened to have on it —
    including a column added by a later migration, which nobody had
    thought about before it was published.
    """

    id: UUID
    actor_id: UUID | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: UUID | None
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
    reason: str | None
    ip_address: str | None
    device_id: UUID | None
    correlation_id: str | None
    occurred_at: datetime


class AuditBreak(BaseModel):
    """One break in the chain."""

    row_id: str = Field(description="The audit row where the chain broke.")
    expected_prev_hash: str = Field(
        description="The hash the row should have followed."
    )
    actual_prev_hash: str = Field(
        description="The hash the previous row actually carries."
    )
    stored_row_hash: str | None = Field(
        description="The hash the row stores for itself."
    )
    computed_row_hash: str = Field(
        description="The hash recomputed from the row's own contents."
    )
    reason: str = Field(
        description=(
            "Why the row broke: `chain_discontinuity` (a row was removed), "
            "`row_hash_mismatch` (a row was edited), `chain_head_mismatch` "
            "(the recorded head does not match the last row), "
            "`unverifiable_payload` (the row's free text makes it "
            "ambiguous to hash)."
        )
    )


class AuditVerifyResponse(BaseModel):
    """The outcome of verifying the audit hash chain."""

    intact: bool = Field(
        description="Whether the chain is intact. `false` means tampering "
        "or a removal is detected."
    )
    rows_checked: int = Field(description="How many rows were checked.")
    break_count: int = Field(
        description="How many breaks were found. The count is exact."
    )
    first_break: AuditBreak | None = Field(
        description="The first break, if there is one."
    )
    breaks: list[AuditBreak] = Field(description="The breaks found, capped at 100.")
    chain_head: str | None = Field(description="The chain head the database recorded.")
    chain_row_count: int = Field(
        description="How many rows the database says are in the chain."
    )


class AuditVerifyRequest(BaseModel):
    """The body of a rebuild request.

    A rebuild rewrites the chain's hashes over the rows as they stand.
    It is not a repair that hides anything — it is the operator stating
    that they know why the chain broke and have resolved it.
    """

    reason: str = Field(
        min_length=8,
        max_length=500,
        description=(
            "Why the chain is being rebuilt. Recorded in the audit trail "
            "as an `audit.chain_rebuilt` event."
        ),
    )
