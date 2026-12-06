"""The customer master, the customer groups and the customer ledger.

Three rules govern this module, and each of them exists because the
alternative loses money or loses trust:

- **`customer_code` is server-minted.** The client never sends one, so two
  clients creating a customer at the same moment cannot collide on a code
  they both picked.

- **`current_balance` and `total_purchases` are derived, never stored.**
  A stored balance is a balance that can drift away from the ledger that
  produced it (F-58, F-60). The list response computes them with **one
  grouped aggregate** over the page's customers — never one query per
  customer, which would be an N+1 on the page the owner opens every
  morning.

- **Exactly one default group exists.** Setting a new default clears the
  old one in the same transaction, so "the default" is never ambiguous.
"""

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.customer_groups import CustomerGroup
from app.models.customer_transactions import CustomerTransaction
from app.models.customers import (
    CUSTOMER_TYPES,
    Customer,
)
from app.services import number_sequence_service, pricing_service

#: The number sequence for `CUS-{NNNN}`.
CUSTOMER_SEQUENCE_KEY = "customer"


def _parse_decimal(value: Any, field: str) -> Decimal:
    """A decimal from a request field.

    The wire format is a **string**, because JSON numbers are floats and a
    float is never money.
    """
    if value is None:
        return pricing_service.money(None)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            f"The {field} is not a valid number.",
            params={"field": field},
        ) from exc


def _parse_percent(value: Any, field: str) -> Decimal:
    """A percentage from a request field, checked against its range."""
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            f"The {field} is not a valid number.",
            params={"field": field},
        ) from exc
    if parsed < 0 or parsed > 100:
        raise ApiError(
            "validation.failed",
            f"The {field} must be between 0 and 100.",
            params={"field": field},
        )
    return pricing_service.percent(parsed)


# --- customer groups --------------------------------------------------------


def group_payload(group: CustomerGroup) -> dict[str, Any]:
    return {
        "id": group.id,
        "code": group.code,
        "name": group.name,
        "discount_percent": pricing_service.percent_str(group.discount_percent),
        "max_discount_percent": pricing_service.percent_str(group.max_discount_percent),
        "credit_limit": pricing_service.money_str(group.credit_limit),
        "is_default": group.is_default,
        "is_active": group.is_active,
        "created_at": group.created_at.isoformat(),
        "updated_at": group.updated_at.isoformat(),
    }


async def list_customer_groups(
    session: AsyncSession,
    *,
    include_inactive: bool = False,
) -> list[CustomerGroup]:
    """Every customer group.

    The POS reads this list to price a line, so the read is gated on
    `customers.view_customers` rather than `customers.manage_groups` —
    the same pattern Phase 3 used for `GET /barcodes/lookup`. The group
    list carries no PHI.
    """
    query = select(CustomerGroup)
    if not include_inactive:
        query = query.where(CustomerGroup.is_active.is_(True))
    result = await session.execute(query.order_by(CustomerGroup.name))
    return list(result.scalars().all())


async def get_customer_group(
    session: AsyncSession,
    group_id: uuid.UUID,
) -> CustomerGroup:
    """One customer group, or `404 customer.group_not_found`."""
    group = (
        await session.execute(select(CustomerGroup).where(CustomerGroup.id == group_id))
    ).scalar_one_or_none()
    if group is None:
        raise ApiError(
            "customer.group_not_found",
            "That customer group does not exist.",
            params={"customer_group_id": str(group_id)},
        )
    return group


async def get_default_customer_group(
    session: AsyncSession,
) -> CustomerGroup | None:
    """The default customer group, when one is set."""
    return (
        await session.execute(
            select(CustomerGroup).where(CustomerGroup.is_default.is_(True))
        )
    ).scalar_one_or_none()


async def create_customer_group(
    session: AsyncSession,
    *,
    code: str,
    name: str,
    discount_percent: Any,
    max_discount_percent: Any,
    credit_limit: Any,
    is_default: bool,
    is_active: bool,
) -> CustomerGroup:
    """Create a customer group.

    Two rules are enforced here rather than left to the database, because
    the database would reject them with a generic error the frontend cannot
    render:

    - `max_discount_percent >= discount_percent`. The ceiling must be at
      least the automatic discount, or the group would discount more than
      it permits.
    - **Exactly one default.** A second default is
      `409 customer.group_default_exists` — creating a group does not
      silently demote the existing default. Moving the default is an
      explicit `PATCH ... is_default`, which clears the old one in the
      same transaction.
    """
    discount = _parse_percent(discount_percent, "discount_percent")
    max_discount = _parse_percent(max_discount_percent, "max_discount_percent")

    if max_discount < discount:
        raise ApiError(
            "validation.failed",
            "The maximum discount must be at least the group discount.",
            params={"field": "max_discount_percent"},
        )

    normalised_code = code.strip().upper()
    existing = (
        await session.execute(
            select(CustomerGroup).where(CustomerGroup.code == normalised_code)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ApiError(
            "conflict.duplicate",
            "A customer group with that code already exists.",
            params={"code": normalised_code},
        )

    if is_default and await get_default_customer_group(session) is not None:
        raise ApiError(
            "customer.group_default_exists",
            "A default customer group already exists.",
            params={"code": normalised_code},
        )

    group = CustomerGroup(
        code=normalised_code,
        name=name.strip(),
        discount_percent=discount,
        max_discount_percent=max_discount,
        credit_limit=pricing_service.money(credit_limit),
        is_default=is_default,
        is_active=is_active,
    )
    session.add(group)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(group)
    return group


async def update_customer_group(
    session: AsyncSession,
    group: CustomerGroup,
    *,
    name: str | None,
    discount_percent: Any,
    max_discount_percent: Any,
    credit_limit: Any,
    is_default: bool | None,
    is_active: bool | None,
) -> CustomerGroup:
    """Change a customer group.

    The `max_discount_percent >= discount_percent` rule is checked against
    the **resulting** values, not just the incoming ones — raising the
    automatic discount above the ceiling is the mistake this catches.
    """
    if name is not None:
        group.name = name.strip()

    if discount_percent is not None:
        group.discount_percent = _parse_percent(discount_percent, "discount_percent")
    if max_discount_percent is not None:
        group.max_discount_percent = _parse_percent(
            max_discount_percent, "max_discount_percent"
        )

    if group.max_discount_percent < group.discount_percent:
        raise ApiError(
            "validation.failed",
            "The maximum discount must be at least the group discount.",
            params={"field": "max_discount_percent"},
        )

    if credit_limit is not None:
        group.credit_limit = pricing_service.money(credit_limit)

    if is_default is not None:
        if is_default:
            await _clear_default_group(session)
        group.is_default = is_default

    if is_active is not None:
        group.is_active = is_active

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on the
    # UPDATE and would lazy-load it later — outside the greenlet, which
    # raises `MissingGreenlet`. Refresh here, while the session is still
    # usable, so the caller gets a fully populated row.
    await session.refresh(group)
    return group


async def _clear_default_group(session: AsyncSession) -> None:
    """Clear the default flag from every group that holds it."""
    await session.execute(
        update(CustomerGroup)
        .where(CustomerGroup.is_default.is_(True))
        .values(is_default=False)
    )


# --- customers --------------------------------------------------------------


async def _customer_balances(
    session: AsyncSession,
    customer_ids: list[uuid.UUID],
) -> dict[uuid.UUID, tuple[Decimal, Decimal]]:
    """The derived balance figures for a page of customers.

    **One** grouped aggregate for the whole page, joined onto the rows
    afterwards. A query per customer would make the customers page — the
    one the owner opens every morning — scale with the number of customers
    in the ledger rather than the number on the page.

    Returns `{customer_id: (current_balance, total_purchases)}`.
    """
    if not customer_ids:
        return {}

    result = await session.execute(
        select(
            CustomerTransaction.customer_id,
            func.sum(CustomerTransaction.debit_amount),
            func.sum(CustomerTransaction.credit_amount),
        )
        .where(CustomerTransaction.customer_id.in_(customer_ids))
        .group_by(CustomerTransaction.customer_id)
    )

    balances: dict[uuid.UUID, tuple[Decimal, Decimal]] = {}
    for customer_id, debit_sum, credit_sum in result.all():
        debits = pricing_service.money(debit_sum if debit_sum is not None else None)
        credits = pricing_service.money(credit_sum if credit_sum is not None else None)
        balances[customer_id] = (
            pricing_service.money(debits - credits),
            debits,
        )
    return balances


def _customer_payload(
    customer: Customer,
    balances: dict[uuid.UUID, tuple[Decimal, Decimal]],
) -> dict[str, Any]:
    balance, total_purchases = balances.get(
        customer.id, (pricing_service.money(None), pricing_service.money(None))
    )
    return {
        "id": customer.id,
        "customer_code": customer.customer_code,
        "name": customer.name,
        "customer_type": customer.customer_type,
        "customer_group_id": customer.customer_group_id,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "credit_limit": pricing_service.money_str(customer.credit_limit),
        "is_active": customer.is_active,
        "current_balance": pricing_service.money_str(balance),
        "total_purchases": pricing_service.money_str(total_purchases),
        "created_at": customer.created_at.isoformat(),
        "updated_at": customer.updated_at.isoformat(),
    }


async def list_customers(
    session: AsyncSession,
    *,
    search: str | None = None,
    customer_type: str | None = None,
    customer_group_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The customers, newest first.

    Returns the page of payloads and the total row count.
    """
    query = select(Customer).where(Customer.deleted_at.is_(None))

    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            Customer.name.ilike(pattern) | Customer.customer_code.ilike(pattern)
        )
    if customer_type:
        query = query.where(Customer.customer_type == customer_type)
    if customer_group_id:
        query = query.where(Customer.customer_group_id == customer_group_id)
    if is_active is not None:
        query = query.where(Customer.is_active.is_(is_active))

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(Customer.created_at.desc(), Customer.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    customers = list(result.scalars().all())

    balances = await _customer_balances(session, [c.id for c in customers])
    return [_customer_payload(c, balances) for c in customers], int(total or 0)


async def get_customer(
    session: AsyncSession,
    customer_id: uuid.UUID,
) -> Customer:
    """One customer, or `404 customer.not_found`."""
    customer = (
        await session.execute(
            select(Customer).where(
                Customer.id == customer_id, Customer.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if customer is None:
        raise ApiError(
            "customer.not_found",
            "That customer does not exist.",
            params={"customer_id": str(customer_id)},
        )
    return customer


async def get_customer_by_code(
    session: AsyncSession,
    customer_code: str,
) -> Customer | None:
    """A customer by its code, or `None`."""
    return (
        await session.execute(
            select(Customer).where(
                Customer.customer_code == customer_code,
                Customer.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()


async def create_customer(
    session: AsyncSession,
    *,
    name: str,
    customer_type: str,
    customer_group_id: uuid.UUID | None,
    phone: str | None,
    email: str | None,
    address: str | None,
    gender: str | None,
    credit_limit: Any,
    notes: str | None,
    is_active: bool,
) -> Customer:
    """Create a customer.

    The code is minted from the `customer` sequence inside this
    transaction, so a rolled-back customer does not burn a number.
    """
    if customer_type not in CUSTOMER_TYPES:
        raise ApiError(
            "validation.failed",
            "The customer type is not one of the allowed values.",
            params={"field": "customer_type", "allowed": list(CUSTOMER_TYPES)},
        )

    if customer_group_id is not None:
        await get_customer_group(session, customer_group_id)

    customer_code = await number_sequence_service.next_number(
        session, CUSTOMER_SEQUENCE_KEY
    )

    customer = Customer(
        customer_code=customer_code,
        name=name.strip(),
        customer_type=customer_type,
        customer_group_id=customer_group_id,
        phone=phone,
        email=email,
        address=address,
        gender=gender,
        credit_limit=pricing_service.money(credit_limit),
        notes=notes,
        is_active=is_active,
    )
    session.add(customer)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(customer)
    return customer


async def update_customer(
    session: AsyncSession,
    customer: Customer,
    *,
    name: str | None,
    customer_type: str | None,
    customer_group_id: uuid.UUID | None,
    phone: str | None,
    email: str | None,
    address: str | None,
    gender: str | None,
    credit_limit: Any,
    notes: str | None,
    is_active: bool | None,
) -> Customer:
    """Change a customer.

    A customer group is validated when it is set, so a customer can never
    end up in a group that does not exist.
    """
    if customer_type is not None and customer_type not in CUSTOMER_TYPES:
        raise ApiError(
            "validation.failed",
            "The customer type is not one of the allowed values.",
            params={"field": "customer_type", "allowed": list(CUSTOMER_TYPES)},
        )

    if customer_group_id is not None:
        await get_customer_group(session, customer_group_id)

    if name is not None:
        customer.name = name.strip()
    if customer_type is not None:
        customer.customer_type = customer_type
    if customer_group_id is not None:
        customer.customer_group_id = customer_group_id
    if phone is not None:
        customer.phone = phone
    if email is not None:
        customer.email = email
    if address is not None:
        customer.address = address
    if gender is not None:
        customer.gender = gender
    if credit_limit is not None:
        customer.credit_limit = pricing_service.money(credit_limit)
    if notes is not None:
        customer.notes = notes
    if is_active is not None:
        customer.is_active = is_active

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on the
    # UPDATE and would lazy-load it later — outside the greenlet, which
    # raises `MissingGreenlet`. Refresh here, while the session is still
    # usable, so the caller gets a fully populated row.
    await session.refresh(customer)
    return customer


async def customer_detail_payload(
    session: AsyncSession,
    customer: Customer,
) -> dict[str, Any]:
    """One customer, in full, with the derived figures."""
    balances = await _customer_balances(session, [customer.id])
    payload = _customer_payload(customer, balances)
    payload.update(
        {
            "gender": customer.gender,
            "notes": customer.notes,
            "deleted_at": (
                customer.deleted_at.isoformat() if customer.deleted_at else None
            ),
        }
    )
    return payload


# --- the ledger -------------------------------------------------------------


async def list_customer_transactions(
    session: AsyncSession,
    *,
    customer_id: uuid.UUID | None = None,
    transaction_type: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The customer ledger, newest first.

    The ledger is **append-only** — the trigger attached in Phase 6 makes
    an edit or a delete impossible at the database level. A correction is
    a new, opposing row.
    """
    query = select(CustomerTransaction)

    if customer_id is not None:
        query = query.where(CustomerTransaction.customer_id == customer_id)
    if transaction_type:
        query = query.where(CustomerTransaction.transaction_type == transaction_type)

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(
            CustomerTransaction.occurred_at.desc(),
            CustomerTransaction.created_at.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list(result.scalars().all())

    return [
        {
            "id": row.id,
            "transaction_number": row.transaction_number,
            "customer_id": row.customer_id,
            "transaction_type": row.transaction_type,
            "debit_amount": pricing_service.money_str(row.debit_amount),
            "credit_amount": pricing_service.money_str(row.credit_amount),
            "balance_after": pricing_service.money_str(row.balance_after),
            "reference_type": row.reference_type,
            "reference_id": row.reference_id,
            "reference_number": row.reference_number,
            "business_date": row.business_date.isoformat(),
            "occurred_at": row.occurred_at.isoformat(),
            "notes": row.notes,
            "created_by": row.created_by,
        }
        for row in rows
    ], int(total or 0)


async def list_customer_transactions_for(
    session: AsyncSession,
    customer_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """One customer's ledger, newest first."""
    return await list_customer_transactions(
        session,
        customer_id=customer_id,
        page=page,
        page_size=page_size,
    )
