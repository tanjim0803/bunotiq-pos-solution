"""The customer endpoints — the customer master, the groups and the ledger.

The permissions split in a way that is deliberate:

- **`GET /customer-groups` is gated on `customers.view_customers`,** not
  `customers.manage_groups`. The POS reads the groups to price a line, and
  the group list carries no PHI. The same pattern Phase 3 used for
  `GET /barcodes/lookup` — a read the till needs is not a privileged
  write.
- **Writing a group is `customers.manage_groups`.** A group's discount is
  money, and changing a discount rule is not a read.
- **The ledger is `customers.view_transactions`,** separately from the
  customer record. A balance is not part of the customer record.

Every mutation requires the CSRF token, and every mutation is audited.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.schemas.common import DataResponse
from app.schemas.customers import (
    CustomerCreate,
    CustomerDetail,
    CustomerGroupCreate,
    CustomerGroupSummary,
    CustomerGroupUpdate,
    CustomerSummary,
    CustomerTransactionSummary,
    CustomerUpdate,
)
from app.services import audit_service, customer_service

router = APIRouter(tags=["customers"])

_view_customers = RequirePermission("customers.view_customers")
_add_customer = RequirePermission("customers.add_customer")
_edit_customer = RequirePermission("customers.edit_customer")
_manage_groups = RequirePermission("customers.manage_groups")
_view_transactions = RequirePermission("customers.view_transactions")


@router.get(
    "/customers",
    response_model=list[CustomerSummary],
    dependencies=[Depends(_view_customers)],
)
async def list_customers(
    session: SessionDep,
    user: CurrentUser,
    search: Annotated[str | None, Query()] = None,
    customer_type: Annotated[str | None, Query()] = None,
    customer_group_id: Annotated[uuid.UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[CustomerSummary]:
    """The customers, newest first.

    `current_balance` and `total_purchases` are **derived from the ledger
    at read time** — they are not columns and they are never stored.
    """
    rows, _total = await customer_service.list_customers(
        session,
        search=search,
        customer_type=customer_type,
        customer_group_id=customer_group_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return [CustomerSummary(**row) for row in rows]


@router.post(
    "/customers",
    response_model=DataResponse[CustomerDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_add_customer), Depends(require_csrf)],
)
async def create_customer(
    session: SessionDep,
    user: CurrentUser,
    payload: CustomerCreate,
    response: Response,
) -> DataResponse[CustomerDetail]:
    """Create a customer.

    The `customer_code` is **server-minted** from the `customer` sequence —
    the client never sends one.
    """
    customer = await customer_service.create_customer(
        session,
        name=payload.name,
        customer_type=payload.customer_type,
        customer_group_id=payload.customer_group_id,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        gender=payload.gender,
        credit_limit=payload.credit_limit,
        notes=payload.notes,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="customer.created",
        entity_type="customer",
        entity_id=customer.id,
        after_data={
            "customer_code": customer.customer_code,
            "name": customer.name,
            "customer_type": customer.customer_type,
        },
    )

    await session.commit()

    body = await customer_service.customer_detail_payload(session, customer)
    return DataResponse(data=CustomerDetail(**body))


@router.get(
    "/customers/{customer_id}",
    response_model=DataResponse[CustomerDetail],
    dependencies=[Depends(_view_customers)],
)
async def get_customer(
    session: SessionDep,
    user: CurrentUser,
    customer_id: uuid.UUID,
) -> DataResponse[CustomerDetail]:
    """One customer, with the derived balance figures."""
    customer = await customer_service.get_customer(session, customer_id)
    body = await customer_service.customer_detail_payload(session, customer)
    return DataResponse(data=CustomerDetail(**body))


@router.patch(
    "/customers/{customer_id}",
    response_model=DataResponse[CustomerDetail],
    dependencies=[Depends(_edit_customer), Depends(require_csrf)],
)
async def update_customer(
    session: SessionDep,
    user: CurrentUser,
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
) -> DataResponse[CustomerDetail]:
    """Change a customer's details."""
    customer = await customer_service.get_customer(session, customer_id)

    before = {
        "name": customer.name,
        "customer_type": customer.customer_type,
        "customer_group_id": str(customer.customer_group_id)
        if customer.customer_group_id
        else None,
        "phone": customer.phone,
        "email": customer.email,
        "credit_limit": str(customer.credit_limit),
        "is_active": customer.is_active,
    }

    await customer_service.update_customer(
        session,
        customer,
        name=payload.name,
        customer_type=payload.customer_type,
        customer_group_id=payload.customer_group_id,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        gender=payload.gender,
        credit_limit=payload.credit_limit,
        notes=payload.notes,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="customer.updated",
        entity_type="customer",
        entity_id=customer.id,
        before_data=before,
        after_data={
            "name": customer.name,
            "customer_type": customer.customer_type,
            "customer_group_id": str(customer.customer_group_id)
            if customer.customer_group_id
            else None,
            "phone": customer.phone,
            "email": customer.email,
            "credit_limit": str(customer.credit_limit),
            "is_active": customer.is_active,
        },
    )

    await session.commit()

    body = await customer_service.customer_detail_payload(session, customer)
    return DataResponse(data=CustomerDetail(**body))


@router.get(
    "/customers/{customer_id}/transactions",
    response_model=list[CustomerTransactionSummary],
    dependencies=[Depends(_view_transactions)],
)
async def list_customer_transactions(
    session: SessionDep,
    user: CurrentUser,
    customer_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[CustomerTransactionSummary]:
    """One customer's ledger, newest first.

    The ledger is **append-only** — the database rejects an edit or a
    delete. A correction is a new, opposing row.
    """
    customer = await customer_service.get_customer(session, customer_id)
    rows, _total = await customer_service.list_customer_transactions_for(
        session,
        customer.id,
        page=page,
        page_size=page_size,
    )
    return [CustomerTransactionSummary(**row) for row in rows]


@router.get(
    "/customer-groups",
    response_model=list[CustomerGroupSummary],
    dependencies=[Depends(_view_customers)],
)
async def list_customer_groups(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[CustomerGroupSummary]:
    """Every customer group.

    Gated on `customers.view_customers` rather than
    `customers.manage_groups`: the POS reads this list to price a line,
    and a group carries no PHI.
    """
    groups = await customer_service.list_customer_groups(
        session, include_inactive=include_inactive
    )
    return [
        CustomerGroupSummary(**customer_service.group_payload(group))
        for group in groups
    ]


@router.post(
    "/customer-groups",
    response_model=DataResponse[CustomerGroupSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_groups), Depends(require_csrf)],
)
async def create_customer_group(
    session: SessionDep,
    user: CurrentUser,
    payload: CustomerGroupCreate,
) -> DataResponse[CustomerGroupSummary]:
    """Create a customer group.

    A second default group is `409 customer.group_default_exists` — the
    default is cleared and the new one set in the same transaction, so
    exactly one default exists at all times.
    """
    group = await customer_service.create_customer_group(
        session,
        code=payload.code,
        name=payload.name,
        discount_percent=payload.discount_percent,
        max_discount_percent=payload.max_discount_percent,
        credit_limit=payload.credit_limit,
        is_default=payload.is_default,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="customer_group.created",
        entity_type="customer_group",
        entity_id=group.id,
        after_data={
            "code": group.code,
            "name": group.name,
            "discount_percent": str(group.discount_percent),
            "max_discount_percent": str(group.max_discount_percent),
            "is_default": group.is_default,
        },
    )

    await session.commit()

    return DataResponse(
        data=CustomerGroupSummary(**customer_service.group_payload(group))
    )


@router.patch(
    "/customer-groups/{group_id}",
    response_model=DataResponse[CustomerGroupSummary],
    dependencies=[Depends(_manage_groups), Depends(require_csrf)],
)
async def update_customer_group(
    session: SessionDep,
    user: CurrentUser,
    group_id: uuid.UUID,
    payload: CustomerGroupUpdate,
) -> DataResponse[CustomerGroupSummary]:
    """Change a customer group.

    Setting `is_default` clears the previous default **in the same
    transaction**, so the default is never ambiguous.
    """
    group = await customer_service.get_customer_group(session, group_id)

    before = {
        "name": group.name,
        "discount_percent": str(group.discount_percent),
        "max_discount_percent": str(group.max_discount_percent),
        "credit_limit": str(group.credit_limit),
        "is_default": group.is_default,
        "is_active": group.is_active,
    }

    await customer_service.update_customer_group(
        session,
        group,
        name=payload.name,
        discount_percent=payload.discount_percent,
        max_discount_percent=payload.max_discount_percent,
        credit_limit=payload.credit_limit,
        is_default=payload.is_default,
        is_active=payload.is_active,
    )

    await audit_service.record_audit(
        session,
        action="customer_group.updated",
        entity_type="customer_group",
        entity_id=group.id,
        before_data=before,
        after_data={
            "name": group.name,
            "discount_percent": str(group.discount_percent),
            "max_discount_percent": str(group.max_discount_percent),
            "credit_limit": str(group.credit_limit),
            "is_default": group.is_default,
            "is_active": group.is_active,
        },
    )

    await session.commit()

    return DataResponse(
        data=CustomerGroupSummary(**customer_service.group_payload(group))
    )


@router.get(
    "/customer-transactions",
    response_model=list[CustomerTransactionSummary],
    dependencies=[Depends(_view_transactions)],
)
async def list_all_customer_transactions(
    session: SessionDep,
    user: CurrentUser,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    transaction_type: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[CustomerTransactionSummary]:
    """The customer ledger across every customer, newest first."""
    rows, _total = await customer_service.list_customer_transactions(
        session,
        customer_id=customer_id,
        transaction_type=transaction_type,
        page=page,
        page_size=page_size,
    )
    return [CustomerTransactionSummary(**row) for row in rows]
