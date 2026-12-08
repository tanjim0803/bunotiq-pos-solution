"""The tenders the till accepts — and how one of them is retired.

The tenders are the shop's own configuration: how it takes money. This
module is the only thing that changes them.

**A tender is deactivated, never deleted.** `sale_payments.payment_method_id`
points at it, and a receipt printed last month must still be able to
say which tender took the money. Deleting a tender that has been used
would leave a posted sale pointing at a row that no longer exists.

**The tenders the till offers and the tenders the shop has configured
are the same list.** `GET /payment-methods` reads `is_active`, so
deactivating a tender removes it from the till's buttons **and** from
the list the settings screen shows — one endpoint, one answer, and the
two cannot disagree.

**Cash cannot be retired while it is the only tender left.** A shop
with no tender at all cannot take money, and a settings screen that
allows that would let an operator lock the till without meaning to.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.payment_methods import PaymentMethod
from app.models.sale_payments import SalePayment


def payment_method_payload(method: PaymentMethod) -> dict[str, Any]:
    """One tender, as the wire sees it.

    `is_active` is carried, because a screen that shows the shop's
    tenders has to be able to say which of them are in use.
    """
    return {
        "id": method.id,
        "code": method.code,
        "name": method.name,
        "is_cash": method.is_cash,
        "is_credit": method.is_credit,
        "requires_reference": method.requires_reference,
        "is_online": method.is_online,
        "is_active": method.is_active,
        "sort_order": method.sort_order,
    }


async def get_payment_method(
    session: AsyncSession, method_id: uuid.UUID
) -> PaymentMethod:
    """One tender, or `404 payment_method.not_found`."""
    method = (
        await session.execute(
            select(PaymentMethod).where(PaymentMethod.id == method_id)
        )
    ).scalar_one_or_none()

    if method is None:
        raise ApiError(
            "payment_method.not_found",
            "That payment method does not exist.",
            params={"payment_method_id": str(method_id)},
        )

    return method


async def method_is_referenced(session: AsyncSession, method_id: uuid.UUID) -> bool:
    """Whether a tender has been used on a sale.

    A referenced tender cannot be deleted, because the payment row's
    `payment_method_id` would be left pointing at nothing and the
    receipt would lose the name of the tender that took the money.
    """
    return (
        await session.execute(
            select(SalePayment.id)
            .where(SalePayment.payment_method_id == method_id)
            .limit(1)
        )
    ).first() is not None


async def active_method_count(session: AsyncSession) -> int:
    """How many tenders are currently in use."""
    from sqlalchemy import func

    return int(
        await session.scalar(
            select(func.count())
            .select_from(PaymentMethod)
            .where(PaymentMethod.is_active.is_(True))
        )
        or 0
    )


async def set_payment_method_active(
    session: AsyncSession,
    method: PaymentMethod,
    *,
    is_active: bool,
) -> PaymentMethod:
    """Turn a tender on or off.

    **Turning one off is the whole operation.** A tender that has been
    used on a posted sale is **deactivated, never deleted** — the sale's
    `payment_method_id` points at it and the receipt must keep its
    reference.

    **The last tender cannot be turned off.** A shop with no tender at
    all cannot take money, and a settings screen that allowed it would
    let an operator lock the till without meaning to. The refusal is
    `409 payment_method.last_tender`.

    **Turning one back on is allowed.** A tender the shop took
    temporarily — a festival weekend when only cash was accepted — is
    still the shop's tender, and the shop may take it again.
    """
    if is_active == method.is_active:
        # A no-op is not an error, but it is also not a change. The
        # caller gets the tender back exactly as it was.
        await session.flush()
        await session.refresh(method)
        return method

    if not is_active:
        if await active_method_count(session) <= 1:
            raise ApiError(
                "payment_method.last_tender",
                "This is the only tender the shop accepts. Add another one "
                "before turning this one off.",
                params={
                    "payment_method_id": str(method.id),
                    "code": method.code,
                },
            )
        method.is_active = False
    else:
        method.is_active = True

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on
    # the UPDATE and would lazy-load it later — outside the greenlet,
    # which raises `MissingGreenlet`. Refresh here, while the session
    # is still usable.
    await session.refresh(method)
    return method


async def delete_payment_method(session: AsyncSession, method: PaymentMethod) -> None:
    """Delete a tender that has **never** been used.

    A tender that **has** been used on a posted sale is refused with
    `409 payment_method.in_use` and is **deactivated** instead — the
    sale's payment row references it and the receipt must keep its
    reference.
    """
    if await method_is_referenced(session, method.id):
        raise ApiError(
            "payment_method.in_use",
            "This tender has been used on a sale, so it cannot be deleted. "
            "Turn it off instead.",
            params={"payment_method_id": str(method.id), "code": method.code},
        )

    await session.delete(method)
    await session.flush()
