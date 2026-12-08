"""The stock reads: the levels projection and the movement ledger.

Two views of the same stock:

- `GET /stock` is the **projection** — what is on hand right now.
- `GET /stock/{batch_id}/movements` is the **ledger** — the append-only
  history of how it got that way.

The reserved quantity is served alongside the on-hand and available
figures, because the POS ignores it today (F-32) and the stock page
shows a Reserved column it does not honour.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission
from app.schemas.stock import (
    ExpiringBatchSummary,
    LocationSummary,
    StockLevelSummary,
    StockMovementSummary,
)
from app.services import stock_service
from app.services.stock_status_service import StockStatus

router = APIRouter(prefix="/stock", tags=["stock"])

_view_stock = RequirePermission("stock.view")


@router.get(
    "",
    response_model=list[StockLevelSummary],
    dependencies=[Depends(_view_stock)],
    summary="The stock levels",
)
async def list_stock(
    session: SessionDep,
    user: CurrentUser,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    medicine_id: Annotated[uuid.UUID | None, Query()] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    batch_status: Annotated[str | None, Query(max_length=20)] = None,
    stock_status: Annotated[StockStatus | None, Query()] = None,
    expiry_before: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[StockLevelSummary]:
    """The stock levels.

    On-hand, reserved and available are **three distinct figures**. The
    available figure is the sellable one — on-hand minus reserved.

    `stock_status` is a **closed set** — `in_stock`, `low` or
    `out_of_stock` — so an unrecognised value is a `422` rather than a
    filter that quietly returns everything. `low` selects the rows of a
    medicine at or below its reorder level (the medicine's total
    available, summed over every batch) — the same definition the
    medicine list and the dashboard's `low_stock_count` use.
    """
    rows, _total = await stock_service.list_stock_levels(
        session,
        location_id=location_id,
        medicine_id=medicine_id,
        category_id=category_id,
        batch_status=batch_status,
        stock_status=stock_status,
        expiry_before=expiry_before,
        page=page,
        page_size=page_size,
    )
    return [StockLevelSummary(**row) for row in rows]


@router.get(
    "/locations",
    response_model=list[LocationSummary],
    dependencies=[Depends(_view_stock)],
    summary="The stock locations",
)
async def list_stock_locations(
    session: SessionDep,
    user: CurrentUser,
) -> list[LocationSummary]:
    """Every active stock location."""
    rows = await stock_service.list_locations(session)
    return [LocationSummary(**row) for row in rows]


@router.get(
    "/expiring",
    response_model=list[ExpiringBatchSummary],
    dependencies=[Depends(_view_stock)],
    summary="The batches about to expire",
)
async def list_expiring_batches(
    session: SessionDep,
    user: CurrentUser,
    within_days: Annotated[int, Query(ge=1, le=3650)] = 90,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[ExpiringBatchSummary]:
    """The batches that expire soon.

    The expiry report's read. Only the batches still marked `active` are
    returned — an expired batch has already been written off.
    """
    rows, _total = await stock_service.list_expiring_batches(
        session,
        within_days=within_days,
        page=page,
        page_size=page_size,
    )
    return [ExpiringBatchSummary(**row) for row in rows]


@router.get(
    "/{batch_id}/movements",
    response_model=list[StockMovementSummary],
    dependencies=[Depends(_view_stock)],
    summary="The movement ledger for a batch",
)
async def list_batch_movements(
    batch_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[StockMovementSummary]:
    """The ledger for one batch, newest first.

    The append-only history. Each movement carries the balance before and
    after, so the history reconstructs without reference to the projection.
    """
    if not await stock_service.batch_exists(session, batch_id):
        raise ApiError("batch.not_found", "The batch was not found.")

    rows, _total = await stock_service.list_batch_movements(
        session, batch_id, page=page, page_size=page_size
    )
    return [StockMovementSummary(**row) for row in rows]
