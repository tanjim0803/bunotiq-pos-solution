"""Stock request and response bodies.

On-hand, reserved and available are **three distinct figures**, and the
response keeps them apart. The reserved column the POS ignores today
(F-32) is served here, so the frontend can show it and the POS can honour
it.
"""

import uuid

from pydantic import BaseModel, Field


class BatchRef(BaseModel):
    """The batch a stock row belongs to."""

    id: uuid.UUID
    batch_number: str
    expiry_date: str
    status: str
    #: Computed from the expiry date, never stored.
    is_expired: bool
    selling_price: str
    unit_cost: str


class MedicineRef(BaseModel):
    """The medicine a stock row belongs to."""

    id: uuid.UUID
    medicine_code: str
    name: str
    generic_name: str | None


class LocationRef(BaseModel):
    """The location a stock row belongs to."""

    id: uuid.UUID
    code: str
    name: str


class StockLevelSummary(BaseModel):
    """One stock level — a (batch, location) pair and its three figures."""

    id: uuid.UUID
    batch: BatchRef
    medicine: MedicineRef
    location: LocationRef
    #: Physical quantity held.
    quantity_on_hand: str
    #: Committed to a sale but not yet deducted.
    quantity_reserved: str
    #: on-hand minus reserved. **This** is the sellable figure.
    quantity_available: str
    last_counted_at: str | None


class StockMovementSummary(BaseModel):
    """One movement from the append-only ledger."""

    id: uuid.UUID
    movement_type: str
    batch_id: uuid.UUID
    location_id: uuid.UUID
    quantity_delta: str
    quantity_before: str
    quantity_after: str
    unit_cost_snapshot: str
    reference_type: str
    reference_id: uuid.UUID | None
    reference_number: str | None
    occurred_at: str
    actor_id: uuid.UUID | None
    device_id: uuid.UUID | None
    notes: str | None


class LocationSummary(BaseModel):
    """One stock location."""

    id: uuid.UUID
    code: str
    name: str
    type: str
    is_default: bool


class ExpiringBatchSummary(BaseModel):
    """One batch that is about to expire."""

    id: uuid.UUID
    batch_number: str
    expiry_date: str
    days_remaining: int
    medicine: MedicineRef
    quantity_on_hand: str
    quantity_available: str


class ExpiryQuery(BaseModel):
    """The expiry report's query."""

    within_days: int = Field(default=90, ge=1, le=3650)
