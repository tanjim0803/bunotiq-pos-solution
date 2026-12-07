"""The business settings' endpoint.

`GET /api/v1/settings/business` — the settings the till and the
printer read.
`PUT /api/v1/settings/business` — the settings an owner or a manager
changes.

**One row, read by everything.** The invoice prefix, the rounding rule
and the currency all live here, and every part of the system reads them
from this one place. A second copy of the tax rate or the currency in
some other table is a second copy that will disagree.

Reading the settings needs `settings.general_settings`. Writing them
needs the same permission — the tax rate and the invoice format are
the owner's decisions, and a cashier changing them would change every
receipt in the shop.
"""

from typing import Any

from fastapi import APIRouter, Depends

from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.settings import BusinessSettingsResponse, BusinessSettingsUpdate
from app.services import settings_service

router = APIRouter(tags=["settings"])

#: The right to read and change the business settings.
_manage_settings = RequirePermission("settings.general_settings")


@router.get(
    "/settings/business",
    dependencies=[Depends(_manage_settings)],
    summary="The business settings",
)
async def get_business_settings(
    session: SessionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    """The pharmacy's business settings.

    The settings the receipt needs — the shop's name, the currency, the
    invoice format, the footer and the terms — and the settings the
    till needs: the invoice prefix, the rounding rule and the timezone
    the business date is worked out in.
    """
    settings = await settings_service.load(session)
    return {
        "data": BusinessSettingsResponse.model_validate(settings.as_dict()).model_dump(
            mode="json"
        )
    }


@router.put(
    "/settings/business",
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
    summary="Change the business settings",
)
async def update_business_settings(
    session: SessionDep,
    user: CurrentUser,
    payload: BusinessSettingsUpdate,
) -> dict[str, Any]:
    """Change the business settings.

    A field that is **omitted** is left alone. The whole row is
    rewritten, so a partial update that sent `null` for everything
    would wipe the shop's name and its receipt footer.
    """
    settings = await settings_service.update(
        session, payload.model_dump(exclude_unset=True)
    )

    # The body is built **before** the commit. A commit expires the
    # session's attributes, and reading them afterwards would ask the
    # database for rows the session can no longer load in this
    # context.
    body = BusinessSettingsResponse.model_validate(settings.as_dict()).model_dump(
        mode="json"
    )

    await session.commit()
    return {"data": body}
