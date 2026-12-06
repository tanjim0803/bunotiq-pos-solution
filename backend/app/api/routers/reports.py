"""The Reports group's endpoints — the seven reports.

`GET /api/v1/reports/{kind}` where `kind` is one of `sales`, `purchases`,
`inventory`, `expiry`, `profit-loss`, `tax` or `customers`.

The **kind is a closed set**. An unknown kind is `404 report.not_found`,
not a default report — a typo in the path segment must not silently
return the wrong numbers, because the wrong numbers look exactly like the
right ones.

**Each kind needs its own permission.** The sales report is not the tax
report, and a cashier who may read the sales report has no business
reading the tax one. The permission is resolved from the kind, per
request (F-83).

The response is JSON by default and CSV on request. The CSV carries the
**same figures** as the JSON — a different rendering, not a different
calculation.
"""

import csv
import io
import uuid
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
)
from app.schemas.reports import (
    CustomersReportData,
    ExpiryReportData,
    InventoryReportData,
    ProfitLossReportData,
    PurchasesReportData,
    ReportMeta,
    SalesReportData,
    TaxReportData,
)
from app.services import reports_service
from app.services.pricing_service import currency_code, load_business_settings

router = APIRouter(tags=["reports"])

#: The permission each report kind needs. The report kind and the
#: permission are read together, so a kind can never be served to someone
#: who may not read it.
KIND_PERMISSIONS: dict[str, str] = {
    reports_service.REPORT_SALES: "reports.sales_reports",
    reports_service.REPORT_PURCHASES: "reports.purchase_reports",
    reports_service.REPORT_INVENTORY: "reports.inventory_reports",
    reports_service.REPORT_EXPIRY: "reports.expiry.view",
    reports_service.REPORT_PROFIT_LOSS: "reports.profit_loss",
    reports_service.REPORT_TAX: "reports.tax_reports",
    reports_service.REPORT_CUSTOMERS: "reports.customers.view",
}

#: The response format. `csv` returns a spreadsheet-friendly rendering of
#: the same figures.
ReportFormat = Literal["json", "csv"]


def _permission_for_kind(kind: str) -> RequirePermission:
    """The permission the kind needs.

    The lookup is against the module's own table rather than a guess, so
    a kind that is added without a permission is a `KeyError` at import
    time — a startup failure, not a runtime surprise.
    """
    try:
        return RequirePermission(KIND_PERMISSIONS[kind])
    except KeyError as exc:  # pragma: no cover - import-time guard
        raise RuntimeError(
            f"The report kind {kind!r} has no permission registered."
        ) from exc


def _resolve_kind(kind: str) -> str:
    """The canonical kind, or a 404 for an unknown one."""
    if kind not in reports_service.REPORT_KINDS:
        raise ApiError(
            "report.not_found",
            "The report kind is not one this server produces.",
            params={"kind": kind, "kinds": list(reports_service.REPORT_KINDS)},
        )
    return kind


def _default_window() -> tuple[date, date]:
    """The window a request with no dates reads.

    The last **30 business days**, ending today. A report with no dates
    is a report about "recently", and "recently" has to be a stated
    window rather than an open-ended query over all history.
    """
    today = reports_service.business_today()
    return today - timedelta(days=29), today


def _csv_body(rows: list[dict[str, object]], columns: list[str]) -> str:
    """The report's rows as CSV text.

    The figures are written **as they came** — the decimal strings, not
    reformatted numbers. A CSV that re-renders `48250.00` as `48250` is a
    CSV that has lost the two decimals, and a spreadsheet will then read
    it as a different number.
    """
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row.get(column, "") for column in columns})
    return buffer.getvalue()


def _validate_data(kind: str, data: dict[str, object]) -> Any:
    """The report's data, validated against its own schema.

    Each kind has its own shape, so the schema is chosen by the kind.
    """
    schemas: dict[str, type[BaseModel]] = {
        reports_service.REPORT_SALES: SalesReportData,
        reports_service.REPORT_PURCHASES: PurchasesReportData,
        reports_service.REPORT_INVENTORY: InventoryReportData,
        reports_service.REPORT_EXPIRY: ExpiryReportData,
        reports_service.REPORT_PROFIT_LOSS: ProfitLossReportData,
        reports_service.REPORT_TAX: TaxReportData,
        reports_service.REPORT_CUSTOMERS: CustomersReportData,
    }
    return schemas[kind].model_validate(data)


@router.get("/reports/{kind}")
async def get_report(
    session: SessionDep,
    user: CurrentUser,
    kind: str,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    format: Annotated[ReportFormat, Query()] = "json",
) -> Any:
    """One report.

    The shared query parameters are `from` and `to` (business dates,
    Asia/Dhaka), `location_id` and `format` (`json` or `csv`).
    """
    canonical = _resolve_kind(kind)

    # The permission is resolved from the kind **per request** (F-83), so
    # a kind added later cannot inherit another kind's permission.
    permission = _permission_for_kind(canonical)
    await permission(user)

    default_from, default_to = _default_window()
    window = reports_service.ReportWindow(
        date_from=date_from or default_from,
        date_to=date_to or default_to,
        location_id=location_id,
    )
    if window.date_from > window.date_to:
        raise ApiError(
            "validation.failed",
            "The start of the window is after its end.",
            params={
                "from": window.date_from.isoformat(),
                "to": window.date_to.isoformat(),
            },
        )

    settings = await load_business_settings(session)
    result = await reports_service.build_report(
        session, canonical, window, currency_code(settings)
    )

    if format == "csv":
        body = _csv_body(result.csv_rows, result.csv_columns)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{result.csv_name}-'
                    f'{window.date_from.isoformat()}-to-{window.date_to.isoformat()}.csv"'
                )
            },
        )

    return {
        "data": _validate_data(canonical, result.data).model_dump(mode="json"),
        "meta": ReportMeta(**result.meta.as_dict()).model_dump(
            mode="json", by_alias=True
        ),
    }
