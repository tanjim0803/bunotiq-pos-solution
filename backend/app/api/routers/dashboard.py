"""The dashboard's endpoint.

`GET /api/v1/dashboard` — the figures the shop's manager sees when they
open the workspace.

**One permission, one purpose.** The dashboard needs `dashboard.view`,
which is the right to see the shop's aggregated position. It is a
**different** permission from the reports, and that is deliberate: the
reports carry the detailed figures, and a role that may see the
dashboard's summary is not thereby given the reports.

The figures themselves are computed in `app.services.dashboard_service`
from the transaction tables. There is no cache and no counter table, so
the dashboard cannot drift away from the sales it came from.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard_service

router = APIRouter(tags=["dashboard"])

#: The right to see the dashboard.
_view_dashboard = RequirePermission("dashboard.view")


@router.get(
    "/dashboard",
    dependencies=[Depends(_view_dashboard)],
    summary="The dashboard's figures",
)
async def get_dashboard(
    session: SessionDep,
    user: CurrentUser,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    """The dashboard's figures.

    Every figure is computed from the transaction tables at the moment
    it is asked for. The business date is Asia/Dhaka, so "today" is the
    shop's today and not the server's.
    """
    dashboard = await dashboard_service.build_dashboard(
        session, location_id=location_id
    )
    return {
        "data": DashboardResponse.model_validate(dashboard.as_dict()).model_dump(
            mode="json"
        )
    }
