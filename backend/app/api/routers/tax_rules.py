"""The tax rules' endpoints.

`GET /api/v1/tax-rules` · `POST /api/v1/tax-rules` ·
`GET /api/v1/tax-rules/{id}` · `PATCH /api/v1/tax-rules/{id}` ·
`DELETE /api/v1/tax-rules/{id}`

The tax configuration is the owner's decision — it changes every receipt
in the shop — so **both the read and the write need
`settings.general_settings`**. The write additionally needs the CSRF
token, like every other state-changing request on a cookie-authenticated
session.

There is **no delete of a rule that has been used**: a rule is
deactivated, so the sale lines that reference it keep their reference
and the receipt stays reproducible.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.common import DataResponse
from app.schemas.tax_rules import (
    TaxRuleCreate,
    TaxRuleResponse,
    TaxRuleUpdate,
)
from app.services import audit_service, tax_rule_service

router = APIRouter(tags=["tax-rules"])

#: The right to read and change the tax configuration.
_manage_settings = RequirePermission("settings.general_settings")


@router.get(
    "/tax-rules",
    response_model=list[TaxRuleResponse],
    dependencies=[Depends(_manage_settings)],
)
async def list_tax_rules(
    session: SessionDep,
    user: CurrentUser,
    is_active: Annotated[bool | None, Query()] = None,
    tax_type: Annotated[str | None, Query()] = None,
    code: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[TaxRuleResponse]:
    """The tax rules, the default first.

    An **empty table is a valid answer**: it means the shop has not
    configured a tax rate, and every sale resolves to zero tax. The
    rate is left unset until the pilot pharmacy sets it (DEC-7), and the
    endpoint does not invent one to fill the gap.
    """
    rows, _total = await tax_rule_service.list_tax_rules(
        session,
        is_active=is_active,
        tax_type=tax_type,
        code=code,
        page=page,
        page_size=page_size,
    )
    return [TaxRuleResponse(**row) for row in rows]


@router.post(
    "/tax-rules",
    response_model=DataResponse[TaxRuleResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
)
async def create_tax_rule(
    session: SessionDep,
    user: CurrentUser,
    payload: TaxRuleCreate,
) -> DataResponse[TaxRuleResponse]:
    """Create a tax rule.

    The **code is the shop's own vocabulary** — `VAT-15`,
    `EXEMPT-PRESCRIPTION` — so it is not server-minted. It is
    normalised to upper case and is unique among the **active** rules.

    A rule created as the **default** demotes the previous default of
    its type in the same transaction, so "the default" is never
    ambiguous.
    """
    rule = await tax_rule_service.create_tax_rule(
        session,
        code=payload.code,
        name=payload.name,
        rate=payload.rate,
        tax_type=payload.tax_type,
        tax_included_in_price=payload.tax_included_in_price,
        applies_to_medicine_category_id=(
            str(payload.applies_to_medicine_category_id)
            if payload.applies_to_medicine_category_id
            else None
        ),
        is_default=payload.is_default,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="tax_rule.created",
        entity_type="tax_rule",
        entity_id=rule.id,
        after_data={
            "code": rule.code,
            "name": rule.name,
            "rate": str(rule.rate),
            "tax_type": rule.tax_type,
            "is_default": rule.is_default,
        },
    )

    await session.commit()
    return DataResponse(data=TaxRuleResponse(**tax_rule_service.tax_rule_payload(rule)))


@router.get(
    "/tax-rules/{rule_id}",
    response_model=DataResponse[TaxRuleResponse],
    dependencies=[Depends(_manage_settings)],
)
async def get_tax_rule(
    session: SessionDep,
    user: CurrentUser,
    rule_id: uuid.UUID,
) -> DataResponse[TaxRuleResponse]:
    """One tax rule."""
    rule = await tax_rule_service.get_tax_rule(session, rule_id)
    return DataResponse(data=TaxRuleResponse(**tax_rule_service.tax_rule_payload(rule)))


@router.patch(
    "/tax-rules/{rule_id}",
    response_model=DataResponse[TaxRuleResponse],
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
)
async def update_tax_rule(
    session: SessionDep,
    user: CurrentUser,
    rule_id: uuid.UUID,
    payload: TaxRuleUpdate,
) -> DataResponse[TaxRuleResponse]:
    """Change a tax rule.

    **An omitted field is left alone.** The rule's **code** is not
    editable: it is the key the shop's own vocabulary is built on, and a
    rule whose code changed underneath the history would make the
    history unreadable.
    """
    rule = await tax_rule_service.get_tax_rule(session, rule_id)

    before = tax_rule_service.tax_rule_payload(rule)

    updated = await tax_rule_service.update_tax_rule(
        session,
        rule,
        name=payload.name,
        rate=payload.rate,
        tax_type=payload.tax_type,
        tax_included_in_price=payload.tax_included_in_price,
        applies_to_medicine_category_id=(
            str(payload.applies_to_medicine_category_id)
            if payload.applies_to_medicine_category_id
            else None
        ),
        is_default=payload.is_default,
        is_active=payload.is_active,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
    )

    await audit_service.record_audit(
        session,
        action="tax_rule.updated",
        entity_type="tax_rule",
        entity_id=updated.id,
        before_data={
            "rate": before["rate"],
            "tax_type": before["tax_type"],
            "is_default": before["is_default"],
        },
        after_data={
            "rate": tax_rule_service.tax_rule_payload(updated)["rate"],
            "tax_type": updated.tax_type,
            "is_default": updated.is_default,
        },
    )

    await session.commit()
    return DataResponse(
        data=TaxRuleResponse(**tax_rule_service.tax_rule_payload(updated))
    )


@router.delete(
    "/tax-rules/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_settings), Depends(require_csrf)],
)
async def delete_tax_rule(
    session: SessionDep,
    user: CurrentUser,
    rule_id: uuid.UUID,
) -> Response:
    """Delete a tax rule that has never been used on a sale.

    A rule that **has** been used is refused with `409 tax_rule.in_use`
    and is **deactivated** instead — the sale lines reference it, and a
    receipt must be able to say which rule priced it.
    """
    rule = await tax_rule_service.get_tax_rule(session, rule_id)

    await tax_rule_service.delete_tax_rule(session, rule)

    await audit_service.record_audit(
        session,
        action="tax_rule.deleted",
        entity_type="tax_rule",
        entity_id=rule_id,
        before_data={"code": rule.code, "name": rule.name},
    )

    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
