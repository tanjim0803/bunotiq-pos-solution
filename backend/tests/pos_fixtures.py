"""Shared fixtures for the Phase 4 POS tests.

The POS slice needs a shelf to sell from: a medicine, a batch with a
stock level at the default location, a customer with a group, and the
tenders the till accepts. These helpers build exactly that, with **unique**
identifiers every time — because API writes through the `client` fixture
are committed for real.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.cash_register_sessions import CashRegisterSession
from app.models.cash_registers import CashRegister
from app.models.customer_groups import CustomerGroup
from app.models.customers import Customer
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.payment_methods import PaymentMethod
from app.models.stock_levels import StockLevel
from app.models.units import Unit


def today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def default_location_id() -> str:
    """The default stock location's id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()
        return str(location.id)


async def unit_ids() -> dict[str, str]:
    """The seeded units, keyed by code."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(Unit))).scalars().all()
        return {row.code: str(row.id) for row in rows}


async def payment_method_ids() -> dict[str, str]:
    """The seeded tenders, keyed by code."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(PaymentMethod))).scalars().all()
        return {row.code: str(row.id) for row in rows}


async def seed_medicine(
    *,
    name: str | None = None,
    selling_price: str = "12.50",
    requires_prescription: bool = False,
    default_selling_price: str | None = None,
) -> str:
    """Create a medicine and return its id."""
    async with AsyncSessionLocal() as session:
        units = {
            row.code: row.id
            for row in (await session.execute(select(Unit))).scalars().all()
        }
        medicine = Medicine(
            medicine_code=f"MED-P{uuid.uuid4().hex[:6].upper()}",
            name=name or f"POS{uuid.uuid4().hex[:8]} 500mg",
            generic_name="Paracetamol",
            base_unit_id=units["PCS"],
            sale_unit_id=units["BOX"],
            pack_size=20,
            default_purchase_price="8.20",
            default_selling_price=(
                default_selling_price
                if default_selling_price is not None
                else selling_price
            ),
            default_mrp="15.00",
            reorder_level=10,
            requires_prescription=requires_prescription,
        )
        session.add(medicine)
        await session.commit()
        return str(medicine.id)


async def seed_batch(
    medicine_id: str,
    *,
    expiry_in_days: int = 180,
    status: str = "active",
    selling_price: str = "12.50",
    unit_cost: str = "8.20",
    batch_number: str | None = None,
) -> str:
    """Create a batch and return its id."""
    async with AsyncSessionLocal() as session:
        batch = MedicineBatch(
            medicine_id=uuid.UUID(medicine_id),
            batch_number=batch_number or f"B-{uuid.uuid4().hex[:8].upper()}",
            manufacture_date=today() - timedelta(days=30),
            expiry_date=today() + timedelta(days=expiry_in_days),
            status=status,
            unit_cost=Decimal(unit_cost),
            selling_price=Decimal(selling_price),
            mrp=Decimal("15.00"),
        )
        session.add(batch)
        await session.commit()
        return str(batch.id)


async def seed_stock(
    batch_id: str,
    *,
    on_hand: str = "100",
    reserved: str = "0",
) -> str:
    """Create a stock level at the default location and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        level = StockLevel(
            batch_id=uuid.UUID(batch_id),
            location_id=location.id,
            quantity_on_hand=Decimal(on_hand),
            quantity_reserved=Decimal(reserved),
            quantity_available=Decimal(on_hand) - Decimal(reserved),
        )
        session.add(level)
        await session.commit()
        return str(level.id)


async def seed_customer(
    *,
    customer_group_id: str | None = None,
    credit_limit: str = "0",
    name: str | None = None,
) -> str:
    """Create a customer and return its id."""
    async with AsyncSessionLocal() as session:
        customer = Customer(
            customer_code=f"CUS-P{uuid.uuid4().hex[:6].upper()}",
            name=name or f"POS Customer {uuid.uuid4().hex[:6]}",
            customer_type="customer",
            customer_group_id=(
                uuid.UUID(customer_group_id) if customer_group_id else None
            ),
            credit_limit=Decimal(credit_limit),
            is_active=True,
        )
        session.add(customer)
        await session.commit()
        return str(customer.id)


async def seed_customer_group(
    *,
    discount_percent: str = "0.0000",
    max_discount_percent: str = "5.0000",
    credit_limit: str = "0",
    is_default: bool = False,
) -> str:
    """Create a customer group and return its id."""
    async with AsyncSessionLocal() as session:
        group = CustomerGroup(
            code=f"GRP-P{uuid.uuid4().hex[:6].upper()}",
            name=f"POS Group {uuid.uuid4().hex[:6]}",
            discount_percent=Decimal(discount_percent),
            max_discount_percent=Decimal(max_discount_percent),
            credit_limit=Decimal(credit_limit),
            is_default=is_default,
            is_active=True,
        )
        session.add(group)
        await session.commit()
        return str(group.id)


async def open_register_session(
    *,
    staff_member_id: str,
    opening_float: str = "500.00",
) -> str:
    """Open a cash register session and return its id."""
    async with AsyncSessionLocal() as session:
        register = (await session.execute(select(CashRegister).limit(1))).scalar_one()

        register_session = CashRegisterSession(
            cash_register_id=register.id,
            opened_by=uuid.UUID(staff_member_id),
            status="open",
            opened_at=datetime.now(UTC),
            opening_float=Decimal(opening_float),
        )
        session.add(register_session)
        await session.commit()
        return str(register_session.id)


async def stock_level_for(batch_id: str) -> StockLevel | None:
    """The stock level of a batch at the default location."""
    async with AsyncSessionLocal() as session:
        location_id = uuid.UUID(await default_location_id())
        return (
            await session.execute(
                select(StockLevel).where(
                    StockLevel.batch_id == uuid.UUID(batch_id),
                    StockLevel.location_id == location_id,
                )
            )
        ).scalar_one_or_none()
