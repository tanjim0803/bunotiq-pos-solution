"""The settings' endpoints.

`GET /api/v1/settings/business` · `PUT /api/v1/settings/business` — the
settings the till and the printer read, and the ones an owner or a
manager changes.
`GET`/`PATCH /api/v1/settings/pharmacy` — the pharmacy's own identity:
the name, the address, the licence and the logo printed on the receipt.
`GET /api/v1/settings/security` — **the security policy the server
enforces**, read-only.

**One row, read by everything.** The invoice prefix, the rounding rule
and the currency all live in `business_settings`, and every part of the
system reads them from this one place. A second copy of the tax rate or
the currency in some other table is a second copy that will disagree.

**Two identity rows, and they are different rows.** `business_settings`
carries the shop's trading name and the receipt's paper and toggles.
`pharmacy_profile` carries the pharmacy's *registered* identity — the
licence, the logo and the owner's signature. Neither reads the other,
and each is served by its own endpoint.

Reading the settings needs `settings.general_settings`. Writing them
needs the same permission — the tax rate and the invoice format are
the owner's decisions, and a cashier changing them would change every
receipt in the shop.

**The security policy is a report, not a setting.** There is no write
for it: the policy is enforced in code and in the server's
configuration, so an endpoint that accepted a number without changing
the enforcement would be a lie about the shop's rules. See
`security_policy_service`.
"""

from typing import Any

from fastapi import APIRouter, Depends

from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.common import DataResponse
from app.schemas.pharmacy import PharmacyProfileResponse, PharmacyProfileUpdate
from app.schemas.security import SecurityPolicyResponse
from app.schemas.settings import BusinessSettingsResponse, BusinessSettingsUpdate
from app.services import (
    audit_service,
    pharmacy_profile_service,
    security_policy_service,
    settings_service,
)

router = APIRouter(tags=["settings"])

#: The right to read and change the settings.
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


@router.get(
    "/settings/pharmacy",
    response_model=DataResponse[PharmacyProfileResponse],
    dependencies=[Depends(_manage_settings)],
    summary="The pharmacy profile",
)
async def get_pharmacy_profile(
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[PharmacyProfileResponse]:
    """The pharmacy's own identity.

    The name, the address, the phone, the licence and the logo — the
    fields the receipt prints. **`nid_number` is never in the answer**:
    it is the owner's national ID, and the data dictionary says it is
    excluded from every response.
    """
    profile = await pharmacy_profile_service.load(session)
    return DataResponse(
        data=PharmacyProfileResponse(
            **pharmacy_profile_service.pharmacy_profile_payload(profile)
        )
    )


@router.patch(
    "/settings/pharmacy",
    response_model=DataResponse[PharmacyProfileResponse],
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
    summary="Change the pharmacy profile",
)
async def update_pharmacy_profile(
    session: SessionDep,
    user: CurrentUser,
    payload: PharmacyProfileUpdate,
) -> DataResponse[PharmacyProfileResponse]:
    """Change the pharmacy profile.

    **An omitted field is left alone.** The row is a receipt's header,
    and a partial update that sent `null` for everything would wipe the
    name printed on every receipt because somebody corrected a phone
    number.

    **`nid_number` cannot be changed from here.** It is not in the
    request schema, so there is no field to send — the owner's national
    ID is not the shop's to type in from a settings screen.
    """
    before = pharmacy_profile_service.pharmacy_profile_payload(
        await pharmacy_profile_service.load(session)
    )

    profile = await pharmacy_profile_service.update(
        session, payload.model_dump(exclude_unset=True)
    )

    after = pharmacy_profile_service.pharmacy_profile_payload(profile)

    await audit_service.record_audit(
        session,
        action="pharmacy_profile.updated",
        entity_type="pharmacy_profile",
        entity_id=profile.id,
        before_data=_changed_fields(before, after),
        after_data=_changed_fields(before, after),
    )

    await session.commit()
    return DataResponse(data=PharmacyProfileResponse(**after))


@router.get(
    "/settings/security",
    response_model=DataResponse[SecurityPolicyResponse],
    dependencies=[Depends(_manage_settings)],
    summary="The security policy the server enforces",
)
async def get_security_policy(
    user: CurrentUser,
) -> DataResponse[SecurityPolicyResponse]:
    """The password policy, the login backoff and the session lifetimes.

    **This is read-only, and that is the point.** The figures are the
    server's own rules — the ones the password validator, the rate
    limiter and the session service enforce with — read from the same
    configuration they enforce. A screen that typed its own numbers
    would be describing a policy that does not exist.

    **There is no write, deliberately.** A `PATCH` here would accept a
    number and leave the enforcement exactly as it was, so the operator
    would believe a rule was in force that was not.
    """
    return DataResponse(
        data=SecurityPolicyResponse(**security_policy_service.security_policy_payload())
    )


def _changed_fields(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """The fields a change actually moved.

    The audit row carries **what changed**, not the whole profile. A
    receipt's header is on every receipt, so an audit row that carried
    the whole row on every keystroke would bury the one thing the row
    is for — who changed what, and when.
    """
    return {
        field: after[field]
        for field in after
        if field not in ("created_at", "updated_at", "id")
        and before.get(field) != after.get(field)
    }
