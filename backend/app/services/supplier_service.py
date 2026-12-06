"""The supplier master — the trading partners the pharmacy buys from.

Three rules govern this module, and each of them exists because the
alternative loses money or loses trust:

- **`supplier_code` is server-minted.** The client never sends one, so
  two clients creating a supplier at the same moment cannot collide on
  a code they both picked.

- **There is no delete.** A supplier that has been used is retired with
  `is_active = false`, which keeps its history readable: the purchase
  orders, goods receipts and returns that name it must still resolve to
  something meaningful.

- **An inactive supplier cannot be selected** on a new purchase order or
  purchase. The check lives here so every caller gets it, rather than
  in each route that happens to remember.
"""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.suppliers import Supplier
from app.services import number_sequence_service, pricing_service

#: The number sequence for `SUP-{NNNN}`.
SUPPLIER_SEQUENCE_KEY = "supplier"


def supplier_payload(supplier: Supplier) -> dict[str, Any]:
    """One supplier, as the API returns it."""
    return {
        "id": supplier.id,
        "supplier_code": supplier.supplier_code,
        "name": supplier.name,
        "legal_name": supplier.legal_name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "license_number": supplier.license_number,
        "payment_terms_days": supplier.payment_terms_days,
        "credit_limit": pricing_service.money_str(supplier.credit_limit),
        "is_active": supplier.is_active,
        "created_at": supplier.created_at.isoformat(),
        "updated_at": supplier.updated_at.isoformat(),
    }


async def list_suppliers(
    session: AsyncSession,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The suppliers, alphabetically.

    Returns the page of payloads and the total row count.
    """
    query = select(Supplier).where(Supplier.deleted_at.is_(None))

    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            Supplier.name.ilike(pattern)
            | Supplier.supplier_code.ilike(pattern)
            | Supplier.contact_person.ilike(pattern)
        )
    if is_active is not None:
        query = query.where(Supplier.is_active.is_(is_active))

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(Supplier.name, Supplier.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    suppliers = list(result.scalars().all())

    return [supplier_payload(s) for s in suppliers], int(total or 0)


async def get_supplier(
    session: AsyncSession,
    supplier_id: uuid.UUID,
) -> Supplier:
    """One supplier, or `404 supplier.not_found`."""
    supplier = (
        await session.execute(
            select(Supplier).where(
                Supplier.id == supplier_id, Supplier.deleted_at.is_(None)
            )
        )
    ).scalar_one_or_none()
    if supplier is None:
        raise ApiError(
            "supplier.not_found",
            "That supplier does not exist.",
            params={"supplier_id": str(supplier_id)},
        )
    return supplier


async def get_active_supplier(
    session: AsyncSession,
    supplier_id: uuid.UUID,
) -> Supplier:
    """One supplier, and it must be active.

    An inactive supplier cannot be selected on a new purchase order or
    purchase. The check lives here so every caller gets it.
    """
    supplier = await get_supplier(session, supplier_id)
    if not supplier.is_active:
        raise ApiError(
            "validation.failed",
            "That supplier is not active.",
            params={"field": "supplier_id", "supplier_id": str(supplier_id)},
        )
    return supplier


async def create_supplier(
    session: AsyncSession,
    *,
    name: str,
    legal_name: str | None,
    contact_person: str | None,
    phone: str | None,
    email: str | None,
    address: str | None,
    license_number: str | None,
    payment_terms_days: int,
    credit_limit: Any,
    is_active: bool,
    created_by: uuid.UUID | None = None,
) -> Supplier:
    """Create a supplier.

    The code is minted from the `supplier` sequence inside this
    transaction, so a rolled-back supplier does not burn a number.
    """
    supplier_code = await number_sequence_service.next_number(
        session, SUPPLIER_SEQUENCE_KEY
    )

    supplier = Supplier(
        supplier_code=supplier_code,
        name=name.strip(),
        legal_name=legal_name,
        contact_person=contact_person,
        phone=phone,
        email=email,
        address=address,
        license_number=license_number,
        payment_terms_days=payment_terms_days,
        credit_limit=pricing_service.money(credit_limit),
        is_active=is_active,
        created_by=created_by,
    )
    session.add(supplier)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(supplier)
    return supplier


async def update_supplier(
    session: AsyncSession,
    supplier: Supplier,
    *,
    name: str | None,
    legal_name: str | None,
    contact_person: str | None,
    phone: str | None,
    email: str | None,
    address: str | None,
    license_number: str | None,
    payment_terms_days: int | None,
    credit_limit: Any,
    is_active: bool | None,
) -> Supplier:
    """Change a supplier.

    The `supplier_code` is **not** changeable — a code is minted once
    and never moves.
    """
    if name is not None:
        supplier.name = name.strip()
    if legal_name is not None:
        supplier.legal_name = legal_name
    if contact_person is not None:
        supplier.contact_person = contact_person
    if phone is not None:
        supplier.phone = phone
    if email is not None:
        supplier.email = email
    if address is not None:
        supplier.address = address
    if license_number is not None:
        supplier.license_number = license_number
    if payment_terms_days is not None:
        supplier.payment_terms_days = payment_terms_days
    if credit_limit is not None:
        supplier.credit_limit = pricing_service.money(credit_limit)
    if is_active is not None:
        supplier.is_active = is_active

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on the
    # UPDATE and would lazy-load it later — outside the greenlet, which
    # raises `MissingGreenlet`. Refresh here, while the session is still
    # usable, so the caller gets a fully populated row.
    await session.refresh(supplier)
    return supplier


async def supplier_detail_payload(supplier: Supplier) -> dict[str, Any]:
    """One supplier, in full."""
    payload = supplier_payload(supplier)
    payload["deleted_at"] = (
        supplier.deleted_at.isoformat() if supplier.deleted_at else None
    )
    return payload
