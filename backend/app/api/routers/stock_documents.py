"""The three stock write documents — adjustments, transfers and counts.

These are the endpoints the contract specifies in §4.3-§4.7 and the
frontend had no endpoint to call. `routers/stock.py` serves the **reads**;
this module serves the **writes**, and they live apart because the reads
and the writes have nothing in common but the word "stock".

**Every write needs three things.**

- **A permission.** `stock.adjust`, `stock.transfer` and `stock.count`.
  These are the rights the catalogue already carries (69 keys in 15
  groups), so no catalogue grew for this wave.
- **The CSRF token.** Every mutation in this codebase is double-submit
  checked.
- **An `Idempotency-Key`.** The key is generated **once per logical
  operation** and reused on every retry. A repeat of the same key returns
  the **original** document with `200`, not a second one with `201`. A
  missing key is a validation failure, not a silent non-idempotent write.

**The transaction boundary belongs to the router.** The services flush;
the router commits. That is the rule the whole codebase follows, and it
is why a failure part-way through a document leaves **zero** rows behind
rather than a header with no lines.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.schemas.common import DataResponse
from app.schemas.stock_documents import (
    StockAdjustmentCreate,
    StockAdjustmentDetail,
    StockAdjustmentSummary,
    StockCountCreate,
    StockCountDetail,
    StockCountSummary,
    StockTransferCreate,
    StockTransferDetail,
    StockTransferSummary,
)
from app.services import (
    stock_adjustment_service,
    stock_count_service,
    stock_transfer_service,
)

router = APIRouter(tags=["stock"])

_view_stock = RequirePermission("stock.view")
_adjust_stock = RequirePermission("stock.adjust")
_transfer_stock = RequirePermission("stock.transfer")
_count_stock = RequirePermission("stock.count")


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a write.

    The key is generated **once per logical operation** and reused on
    every retry. A missing key is a validation failure, not a silent
    non-idempotent write (api-contracts §1.6).
    """
    if value is None or not value.strip():
        raise ApiError(
            "validation.failed",
            "The Idempotency-Key header is required.",
            params={"header": "Idempotency-Key"},
        )
    return value.strip()


def _business_today() -> date:
    """Today in Dhaka.

    A business date is an Asia/Dhaka calendar day, not a UTC one, so a
    document written at half past midnight in Dhaka is not filed under
    yesterday.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


# --- adjustments ---------------------------------------------------------


@router.get(
    "/stock-adjustments",
    response_model=list[StockAdjustmentSummary],
    dependencies=[Depends(_view_stock)],
    summary="The stock adjustments",
)
async def list_stock_adjustments(
    session: SessionDep,
    user: CurrentUser,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    adjustment_type: Annotated[str | None, Query(max_length=30)] = None,
    document_status: Annotated[str | None, Query(alias="status", max_length=20)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[StockAdjustmentSummary]:
    """The adjustments, newest first."""
    rows, _total = await stock_adjustment_service.list_adjustments(
        session,
        location_id=location_id,
        adjustment_type=adjustment_type,
        status=document_status,
        page=page,
        page_size=page_size,
    )
    return [StockAdjustmentSummary(**row) for row in rows]


@router.post(
    "/stock-adjustments",
    response_model=DataResponse[StockAdjustmentDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_adjust_stock), Depends(require_csrf)],
    summary="Post a stock adjustment",
)
async def create_stock_adjustment(
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    payload: StockAdjustmentCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[StockAdjustmentDetail]:
    """Post a stock adjustment.

    The adjustment is created **posted**: there is no draft adjustment,
    because an adjustment that has not moved anything yet is a piece of
    paper and a piece of paper is not a stock event.

    **`quantity_before` and `quantity_after` are recomputed server-side**
    and are never accepted from the client. The lines and the
    `stock_movements` rows are written in the same transaction as the
    level update, so a half-applied adjustment cannot exist.

    A repeat of the same `Idempotency-Key` returns the **original**
    adjustment with `200`, not a second one.
    """
    key = _require_idempotency_key(idempotency_key)

    adjustment, already_created = await stock_adjustment_service.create_adjustment(
        session,
        stock_adjustment_service.AdjustmentCreateInput(
            location_id=payload.location_id,
            adjustment_type=payload.adjustment_type,
            reason_code=payload.reason_code,
            reason_note=payload.reason_note,
            business_date=payload.business_date or _business_today(),
            items=[
                stock_adjustment_service.AdjustmentItemInput(
                    medicine_id=item.medicine_id,
                    batch_id=item.batch_id,
                    quantity=item.quantity,
                    reason_note=item.reason_note,
                )
                for item in payload.items
            ],
        ),
        created_by=user.staff_member_id,
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    body = await stock_adjustment_service.adjustment_detail(session, adjustment)
    return DataResponse(data=StockAdjustmentDetail(**body))


@router.get(
    "/stock-adjustments/{adjustment_id}",
    response_model=DataResponse[StockAdjustmentDetail],
    dependencies=[Depends(_view_stock)],
    summary="One stock adjustment",
)
async def get_stock_adjustment(
    adjustment_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[StockAdjustmentDetail]:
    """One adjustment, with its lines."""
    adjustment = await stock_adjustment_service.get_adjustment(session, adjustment_id)
    body = await stock_adjustment_service.adjustment_detail(session, adjustment)
    return DataResponse(data=StockAdjustmentDetail(**body))


# --- transfers -----------------------------------------------------------


@router.get(
    "/stock-transfers",
    response_model=list[StockTransferSummary],
    dependencies=[Depends(_view_stock)],
    summary="The stock transfers",
)
async def list_stock_transfers(
    session: SessionDep,
    user: CurrentUser,
    from_location_id: Annotated[uuid.UUID | None, Query()] = None,
    to_location_id: Annotated[uuid.UUID | None, Query()] = None,
    document_status: Annotated[str | None, Query(alias="status", max_length=30)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[StockTransferSummary]:
    """The transfers, newest first."""
    rows, _total = await stock_transfer_service.list_transfers(
        session,
        from_location_id=from_location_id,
        to_location_id=to_location_id,
        status=document_status,
        page=page,
        page_size=page_size,
    )
    return [StockTransferSummary(**row) for row in rows]


@router.post(
    "/stock-transfers",
    response_model=DataResponse[StockTransferDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_transfer_stock), Depends(require_csrf)],
    summary="Create a stock transfer",
)
async def create_stock_transfer(
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    payload: StockTransferCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[StockTransferDetail]:
    """Create a stock transfer.

    The transfer is created in `draft` and **nothing moves yet**. The
    source is checked so that a transfer that could never be dispatched
    is refused while it is still cheap to refuse.

    The two locations must differ.
    """
    key = _require_idempotency_key(idempotency_key)

    transfer, already_created = await stock_transfer_service.create_transfer(
        session,
        stock_transfer_service.TransferCreateInput(
            from_location_id=payload.from_location_id,
            to_location_id=payload.to_location_id,
            transfer_date=payload.transfer_date or _business_today(),
            items=[
                stock_transfer_service.TransferItemInput(
                    medicine_id=item.medicine_id,
                    batch_id=item.batch_id,
                    quantity=item.quantity,
                    unit_id=item.unit_id,
                )
                for item in payload.items
            ],
            notes=payload.notes,
        ),
        created_by=user.staff_member_id,
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    body = await stock_transfer_service.transfer_detail(session, transfer)
    return DataResponse(data=StockTransferDetail(**body))


@router.get(
    "/stock-transfers/{transfer_id}",
    response_model=DataResponse[StockTransferDetail],
    dependencies=[Depends(_view_stock)],
    summary="One stock transfer",
)
async def get_stock_transfer(
    transfer_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[StockTransferDetail]:
    """One transfer, with its lines."""
    transfer = await stock_transfer_service.get_transfer(session, transfer_id)
    body = await stock_transfer_service.transfer_detail(session, transfer)
    return DataResponse(data=StockTransferDetail(**body))


@router.post(
    "/stock-transfers/{transfer_id}/dispatch",
    response_model=DataResponse[StockTransferDetail],
    dependencies=[Depends(_transfer_stock), Depends(require_csrf)],
    summary="Dispatch a stock transfer",
)
async def dispatch_stock_transfer(
    transfer_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[StockTransferDetail]:
    """Dispatch a transfer: the quantity leaves the source.

    The `transfer_out` movements are written and the source's on-hand
    drops. The quantity is now in transit — on a trolley, not on either
    shelf.

    A repeat of the same transfer returns the transfer that was already
    dispatched; it does not take the stock out twice.
    """
    key = _require_idempotency_key(idempotency_key)

    transfer, already_dispatched = await stock_transfer_service.dispatch_transfer(
        session,
        transfer_id,
        actor_id=user.staff_member_id,
        idempotency_key=key,
    )

    if not already_dispatched:
        await session.commit()

    body = await stock_transfer_service.transfer_detail(session, transfer)
    return DataResponse(data=StockTransferDetail(**body))


@router.post(
    "/stock-transfers/{transfer_id}/receive",
    response_model=DataResponse[StockTransferDetail],
    dependencies=[Depends(_transfer_stock), Depends(require_csrf)],
    summary="Receive a stock transfer",
)
async def receive_stock_transfer(
    transfer_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[StockTransferDetail]:
    """Receive a transfer: the quantity arrives at the destination.

    The `transfer_in` movements are written and the destination's on-hand
    rises by the same amount the source lost, so the total across the two
    locations is conserved.
    """
    key = _require_idempotency_key(idempotency_key)

    transfer, already_received = await stock_transfer_service.receive_transfer(
        session,
        transfer_id,
        actor_id=user.staff_member_id,
        idempotency_key=key,
    )

    if not already_received:
        await session.commit()

    body = await stock_transfer_service.transfer_detail(session, transfer)
    return DataResponse(data=StockTransferDetail(**body))


# --- counts --------------------------------------------------------------


@router.get(
    "/stock-counts",
    response_model=list[StockCountSummary],
    dependencies=[Depends(_view_stock)],
    summary="The stock counts",
)
async def list_stock_counts(
    session: SessionDep,
    user: CurrentUser,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    document_status: Annotated[str | None, Query(alias="status", max_length=20)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[StockCountSummary]:
    """The counts, newest first."""
    rows, _total = await stock_count_service.list_counts(
        session,
        location_id=location_id,
        status=document_status,
        page=page,
        page_size=page_size,
    )
    return [StockCountSummary(**row) for row in rows]


@router.post(
    "/stock-counts",
    response_model=DataResponse[StockCountDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_count_stock), Depends(require_csrf)],
    summary="Open a stock count",
)
async def create_stock_count(
    response: Response,
    session: SessionDep,
    user: CurrentUser,
    payload: StockCountCreate,
) -> DataResponse[StockCountDetail]:
    """Open a count in `draft`.

    The count is opened, not posted. The operator walks the shelves and
    the count is posted when they are done, and posting is what
    snapshots the system's quantity and writes the movements.

    **A line with `counted_quantity: null` was not counted**, which is
    not the same as counted as zero. The null is preserved, and posting
    refuses the count until every line has a number.
    """
    count = await stock_count_service.create_count(
        session,
        stock_count_service.CountCreateInput(
            location_id=payload.location_id,
            count_date=payload.count_date or _business_today(),
            items=[
                stock_count_service.CountItemInput(
                    medicine_id=item.medicine_id,
                    batch_id=item.batch_id,
                    counted_quantity=item.counted_quantity,
                    note=item.note,
                )
                for item in payload.items
            ],
            notes=payload.notes,
        ),
        counted_by=user.staff_member_id,
    )

    await session.commit()

    body = await stock_count_service.count_detail(session, count)
    return DataResponse(data=StockCountDetail(**body))


@router.get(
    "/stock-counts/{count_id}",
    response_model=DataResponse[StockCountDetail],
    dependencies=[Depends(_view_stock)],
    summary="One stock count",
)
async def get_stock_count(
    count_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[StockCountDetail]:
    """One count, with its lines."""
    count = await stock_count_service.get_count(session, count_id)
    body = await stock_count_service.count_detail(session, count)
    return DataResponse(data=StockCountDetail(**body))


@router.post(
    "/stock-counts/{count_id}/post",
    response_model=DataResponse[StockCountDetail],
    dependencies=[Depends(_count_stock), Depends(require_csrf)],
    summary="Post a stock count",
)
async def post_stock_count(
    response: Response,
    count_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DataResponse[StockCountDetail]:
    """Post a count: snapshot, compare, and write the movements.

    **The system's quantity is snapshotted at posting.** The variance is
    the difference between what was counted and what the shelf was
    believed to hold at that moment, and it cannot be recomputed later
    against a quantity that has since moved.

    A line that was **not counted** keeps its null and produces no
    movement — but the posting is refused until every line has a number,
    because a count that leaves a shelf's stock alone by accident is
    indistinguishable from one that leaves it alone on purpose.

    A repeat of the same `Idempotency-Key` returns the **original** count
    rather than posting it twice.
    """
    key = _require_idempotency_key(idempotency_key)

    count, already_posted = await stock_count_service.post_count(
        session,
        count_id,
        posted_by=user.staff_member_id,
        idempotency_key=key,
    )

    if already_posted:
        response.status_code = status.HTTP_200_OK
    else:
        await session.commit()

    body = await stock_count_service.count_detail(session, count)
    return DataResponse(data=StockCountDetail(**body))
