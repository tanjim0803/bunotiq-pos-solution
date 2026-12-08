"""The settings' endpoints.

`GET /api/v1/settings/business` · `PUT /api/v1/settings/business` — the
settings the till and the printer read, and the ones an owner or a
manager changes.
`GET`/`PATCH /api/v1/settings/pharmacy` — the pharmacy's own identity:
the name, the address, the licence and the logo printed on the receipt.
`GET /api/v1/settings/security` — **the security policy the server
enforces**, read-only.
`GET`/`POST /api/v1/settings/bank-accounts` ·
`PATCH`/`DELETE /api/v1/settings/bank-accounts/{id}` — the shop's own
banking details, the ones printed on an invoice.
`GET`/`PUT /api/v1/settings/appearance` — the shop's colour palette, as
an override on top of the design system's compiled-in one.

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

**The bank accounts and the appearance are the owner's own rows**, and
they are gated on `settings.payment_settings` and
`settings.general_settings` respectively — the bank details are what
the shop takes money into, and the palette is what every screen in the
shop is painted with.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.appearance import AppearanceResponse, AppearanceUpdate
from app.schemas.bank_accounts import (
    BankAccountCreate,
    BankAccountResponse,
    BankAccountUpdate,
)
from app.schemas.common import DataResponse
from app.schemas.pharmacy import PharmacyProfileResponse, PharmacyProfileUpdate
from app.schemas.security import SecurityPolicyResponse
from app.schemas.settings import BusinessSettingsResponse, BusinessSettingsUpdate
from app.services import (
    appearance_service,
    audit_service,
    bank_account_service,
    pharmacy_profile_service,
    security_policy_service,
    settings_service,
)

router = APIRouter(tags=["settings"])

#: The right to read and change the settings.
_manage_settings = RequirePermission("settings.general_settings")

#: The right to read and change the shop's **payment** configuration —
#: the tenders it accepts and the bank account the money arrives in.
_manage_payment_settings = RequirePermission("settings.payment_settings")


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


#: The fields that **never** reach an audit row.
#:
#: The audit trail is read back by whoever investigates a transaction and
#: is retained for years. The shop's bank account number is the owner's
#: own sensitive figure — the audit row names the bank and the account's
#: holder instead, which is enough to say *which* account changed without
#: carrying the number itself.
_NEVER_AUDITED = frozenset({"account_number", "routing_number"})


def _changed_fields(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """The fields a change actually moved.

    The audit row carries **what changed**, not the whole profile. A
    receipt's header is on every receipt, so an audit row that carried
    the whole row on every keystroke would bury the one thing the row
    is for — who changed what, and when.

    **The account number is never one of them.** The audit trail is read
    back by whoever investigates a transaction and is retained for
    years; the shop's bank account number does not belong in it. The row
    names the bank and the account's holder instead, which is enough to
    say *which* account was changed without carrying the number itself.
    """
    return {
        field: after[field]
        for field in after
        if field not in ("created_at", "updated_at", "id")
        and field not in _NEVER_AUDITED
        and before.get(field) != after.get(field)
    }


# --- the bank accounts ------------------------------------------------------


@router.get(
    "/settings/bank-accounts",
    response_model=list[BankAccountResponse],
    dependencies=[Depends(_manage_payment_settings)],
    summary="The shop's bank accounts",
)
async def list_bank_accounts(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: bool = False,
) -> list[BankAccountResponse]:
    """The shop's bank accounts, the default first.

    **An empty list is a valid answer.** It means the shop has not
    typed in its banking details, and the endpoint does not invent one:
    a bank account number is not something to guess at.

    A **deleted** account is never listed — it survives so that a
    printed invoice keeps its reference, but it is not one of the
    shop's accounts any more. An **inactive** account is still the
    shop's account, and is listed only when the caller asks.
    """
    accounts = await bank_account_service.list_bank_accounts(
        session, include_inactive=include_inactive
    )
    return [
        BankAccountResponse(**bank_account_service.bank_account_payload(account))
        for account in accounts
    ]


@router.post(
    "/settings/bank-accounts",
    response_model=DataResponse[BankAccountResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_payment_settings), Depends(require_csrf)],
    summary="Add a bank account",
)
async def create_bank_account(
    session: SessionDep,
    user: CurrentUser,
    payload: BankAccountCreate,
) -> DataResponse[BankAccountResponse]:
    """Add one of the shop's bank accounts.

    **A new default demotes the previous one in the same transaction**,
    so the shop's printed default is never ambiguous.

    **The account number is not in the audit row.** The audit trail is
    read back by whoever investigates a transaction and is retained for
    years; the shop's bank account number does not belong in it. The
    audit row names the bank and the account's holder instead.
    """
    account = await bank_account_service.create_bank_account(
        session,
        bank_name=payload.bank_name,
        account_name=payload.account_name,
        account_number=payload.account_number,
        routing_number=payload.routing_number,
        branch=payload.branch,
        is_default=payload.is_default,
    )

    await audit_service.record_audit(
        session,
        action="bank_account.created",
        entity_type="bank_account",
        entity_id=account.id,
        after_data={
            "bank_name": account.bank_name,
            "account_name": account.account_name,
            "branch": account.branch,
            "is_default": account.is_default,
        },
    )

    await session.commit()
    return DataResponse(
        data=BankAccountResponse(**bank_account_service.bank_account_payload(account))
    )


@router.get(
    "/settings/bank-accounts/{account_id}",
    response_model=DataResponse[BankAccountResponse],
    dependencies=[Depends(_manage_payment_settings)],
    summary="One bank account",
)
async def get_bank_account(
    session: SessionDep,
    user: CurrentUser,
    account_id: uuid.UUID,
) -> DataResponse[BankAccountResponse]:
    """One of the shop's bank accounts."""
    account = await bank_account_service.get_bank_account(session, account_id)
    return DataResponse(
        data=BankAccountResponse(**bank_account_service.bank_account_payload(account))
    )


@router.patch(
    "/settings/bank-accounts/{account_id}",
    response_model=DataResponse[BankAccountResponse],
    dependencies=[Depends(_manage_payment_settings), Depends(require_csrf)],
    summary="Change a bank account",
)
async def update_bank_account(
    session: SessionDep,
    user: CurrentUser,
    account_id: uuid.UUID,
    payload: BankAccountUpdate,
) -> DataResponse[BankAccountResponse]:
    """Change one of the shop's bank accounts.

    **An omitted field is left alone.** A `PATCH` that sent `null` for
    everything would wipe the account number because somebody
    corrected the branch.

    **The account number is not in the audit row**, for the same reason
    it is not in the create's.
    """
    account = await bank_account_service.get_bank_account(session, account_id)

    before = bank_account_service.bank_account_payload(account)

    # **Only the fields that were actually sent** are passed on. A
    # field the operator did not mention is left alone, and a field
    # they emptied (`""`) is cleared — two different instructions that
    # one `None` cannot carry.
    sent = payload.model_fields_set

    updated = await bank_account_service.update_bank_account(
        session,
        account,
        bank_name=payload.bank_name
        if "bank_name" in sent
        else bank_account_service.UNSET,
        account_name=(
            payload.account_name
            if "account_name" in sent
            else bank_account_service.UNSET
        ),
        account_number=(
            payload.account_number
            if "account_number" in sent
            else bank_account_service.UNSET
        ),
        routing_number=(
            payload.routing_number
            if "routing_number" in sent
            else bank_account_service.UNSET
        ),
        branch=payload.branch if "branch" in sent else bank_account_service.UNSET,
        is_default=(
            payload.is_default if "is_default" in sent else bank_account_service.UNSET
        ),
        is_active=payload.is_active
        if "is_active" in sent
        else bank_account_service.UNSET,
    )

    after = bank_account_service.bank_account_payload(updated)

    await audit_service.record_audit(
        session,
        action="bank_account.updated",
        entity_type="bank_account",
        entity_id=updated.id,
        before_data=_changed_fields(before, after),
        after_data=_changed_fields(before, after),
    )

    await session.commit()
    return DataResponse(data=BankAccountResponse(**after))


@router.delete(
    "/settings/bank-accounts/{account_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_payment_settings), Depends(require_csrf)],
    summary="Retire a bank account",
)
async def delete_bank_account(
    session: SessionDep,
    user: CurrentUser,
    account_id: uuid.UUID,
) -> Response:
    """Retire one of the shop's bank accounts.

    **This is a soft delete, and the reason is paper.** The bank
    details appear on an invoice, and an invoice is a document that has
    already been handed to a customer. A hard delete would leave that
    paper pointing at an account that no longer exists, and the shop
    would be unable to answer "which account did we print on that
    invoice?". So the row survives with `deleted_at` set, and the
    account stops appearing in the list.

    **The account number is not in the audit row.**
    """
    account = await bank_account_service.get_bank_account(session, account_id)

    before = bank_account_service.bank_account_payload(account)

    await bank_account_service.delete_bank_account(session, account)

    await audit_service.record_audit(
        session,
        action="bank_account.deleted",
        entity_type="bank_account",
        entity_id=account_id,
        before_data={
            "bank_name": before["bank_name"],
            "account_name": before["account_name"],
            "branch": before["branch"],
        },
    )

    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- the appearance ---------------------------------------------------------


@router.get(
    "/settings/appearance",
    response_model=DataResponse[AppearanceResponse],
    dependencies=[Depends(_manage_settings)],
    summary="The shop's colour palette",
)
async def get_appearance(
    session: SessionDep,
    user: CurrentUser,
) -> DataResponse[AppearanceResponse]:
    """The shop's palette override.

    **The palette is an override, not the palette.** The design
    system's colours are compiled into `globals.css` and stay there:
    the build must not depend on a database to be legible. What this
    endpoint carries is what the shop has **changed**, and the frontend
    applies it as a CSS-variable override on top of the compiled
    palette.

    **An empty map is a valid answer** — it means the shop uses the
    application's own colours, which is where every shop starts.
    """
    settings = await appearance_service.load(session)
    return DataResponse(
        data=AppearanceResponse(**appearance_service.appearance_payload(settings))
    )


@router.put(
    "/settings/appearance",
    response_model=DataResponse[AppearanceResponse],
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
    summary="Change the shop's colour palette",
)
async def update_appearance(
    session: SessionDep,
    user: CurrentUser,
    payload: AppearanceUpdate,
) -> DataResponse[AppearanceResponse]:
    """Change the shop's palette override.

    **The whole palette is replaced, not merged.** A `PUT` carries the
    complete map the shop wants, so a token the operator has removed
    from the palette is removed from the override too. A merge would
    leave a colour behind that the operator believes they have taken
    off — and the screen would disagree with the list beside it.

    **An empty map is allowed**, and it means "use the application's own
    colours": that is how an operator takes an override off entirely.
    """
    settings = await appearance_service.update(session, payload.palette)

    await audit_service.record_audit(
        session,
        action="appearance.updated",
        entity_type="appearance_settings",
        entity_id=settings.id,
        after_data={"palette_tokens": sorted(payload.palette)},
    )

    await session.commit()
    return DataResponse(
        data=AppearanceResponse(**appearance_service.appearance_payload(settings))
    )
