"""Shared fixtures for the Phase 7 finance and reporting tests.

The reports are only worth testing if the numbers are **hand-computed**.
These helpers build the smallest possible dataset — a shelf, a sale, an
expense — so that a test can state the expected figure as a literal and
know it did not come from the same code that produced it.

Everything here writes through the application's own session, so the rows
are committed for real. Every helper therefore takes **unique**
identifiers, so two tests never collide.
"""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.cash_registers import CashRegister
from app.models.categories import Category
from app.models.locations import Location
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel
from app.models.units import Unit


def today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def default_location_id() -> uuid.UUID:
    """The default stock location's id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()
        return location.id


async def unit_ids() -> dict[str, uuid.UUID]:
    """The seeded units, keyed by code."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(Unit))).scalars().all()
        return {row.code: row.id for row in rows}


async def payment_method_ids() -> dict[str, uuid.UUID]:
    """The seeded tenders, keyed by code."""
    from app.models.payment_methods import PaymentMethod

    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(PaymentMethod))).scalars().all()
        return {row.code: row.id for row in rows}


async def seed_category(name: str | None = None) -> uuid.UUID:
    """Create a category and return its id."""
    async with AsyncSessionLocal() as session:
        label = name or f"Finance{uuid.uuid4().hex[:6]}"
        category = Category(
            code=f"CAT-F{uuid.uuid4().hex[:6].upper()}",
            name=label,
            sort_order=0,
            is_active=True,
        )
        session.add(category)
        await session.commit()
        return category.id


async def seed_medicine(
    *,
    name: str | None = None,
    category_id: uuid.UUID | None = None,
    selling_price: str = "12.50",
    reorder_level: str = "10",
) -> uuid.UUID:
    """Create a medicine and return its id."""
    async with AsyncSessionLocal() as session:
        units = {
            row.code: row.id
            for row in (await session.execute(select(Unit))).scalars().all()
        }
        medicine = Medicine(
            medicine_code=f"MED-F{uuid.uuid4().hex[:6].upper()}",
            name=name or f"Finance{uuid.uuid4().hex[:8]} 500mg",
            generic_name="Paracetamol",
            base_unit_id=units["PCS"],
            sale_unit_id=units["BOX"],
            pack_size=20,
            category_id=category_id,
            default_purchase_price="8.20",
            default_selling_price=selling_price,
            default_mrp="15.00",
            reorder_level=Decimal(reorder_level),
            requires_prescription=False,
        )
        session.add(medicine)
        await session.commit()
        return medicine.id


async def seed_batch(
    medicine_id: uuid.UUID,
    *,
    expiry_in_days: int = 180,
    unit_cost: str = "8.20",
    selling_price: str = "12.50",
    batch_number: str | None = None,
) -> uuid.UUID:
    """Create a batch and return its id."""
    async with AsyncSessionLocal() as session:
        batch = MedicineBatch(
            medicine_id=medicine_id,
            batch_number=batch_number or f"B-{uuid.uuid4().hex[:8].upper()}",
            manufacture_date=today() - timedelta(days=30),
            expiry_date=today() + timedelta(days=expiry_in_days),
            status="active",
            unit_cost=Decimal(unit_cost),
            selling_price=Decimal(selling_price),
            mrp=Decimal("15.00"),
        )
        session.add(batch)
        await session.commit()
        return batch.id


async def seed_stock(
    batch_id: uuid.UUID,
    *,
    on_hand: str = "100",
    reserved: str = "0",
) -> uuid.UUID:
    """Create a stock level at the default location and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        level = StockLevel(
            batch_id=batch_id,
            location_id=location.id,
            quantity_on_hand=Decimal(on_hand),
            quantity_reserved=Decimal(reserved),
            quantity_available=Decimal(on_hand) - Decimal(reserved),
        )
        session.add(level)
        await session.commit()
        return level.id


async def seed_customer_group(
    *,
    discount_percent: str = "0.0000",
    max_discount_percent: str = "5.0000",
    credit_limit: str = "0",
    is_default: bool = False,
) -> uuid.UUID:
    """Create a customer group and return its id."""
    from app.models.customer_groups import CustomerGroup

    async with AsyncSessionLocal() as session:
        group = CustomerGroup(
            code=f"GRP-F{uuid.uuid4().hex[:6].upper()}",
            name=f"Finance Group {uuid.uuid4().hex[:6]}",
            discount_percent=Decimal(discount_percent),
            max_discount_percent=Decimal(max_discount_percent),
            credit_limit=Decimal(credit_limit),
            is_default=is_default,
            is_active=True,
        )
        session.add(group)
        await session.commit()
        return group.id


async def seed_customer(
    *,
    customer_group_id: uuid.UUID | None = None,
    credit_limit: str = "0",
    name: str | None = None,
) -> uuid.UUID:
    """Create a customer and return its id."""
    from app.models.customers import Customer

    async with AsyncSessionLocal() as session:
        customer = Customer(
            customer_code=f"CUS-F{uuid.uuid4().hex[:6].upper()}",
            name=name or f"Finance Customer {uuid.uuid4().hex[:6]}",
            customer_type="customer",
            customer_group_id=customer_group_id,
            credit_limit=Decimal(credit_limit),
            is_active=True,
        )
        session.add(customer)
        await session.commit()
        return customer.id


async def seed_cash_register(name: str | None = None) -> uuid.UUID:
    """Create a cash register at the default location and return its id."""
    async with AsyncSessionLocal() as session:
        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()
        register = CashRegister(
            code=f"REG-{uuid.uuid4().hex[:6].upper()}",
            name=name or f"Register {uuid.uuid4().hex[:6]}",
            location_id=location.id,
            is_active=True,
        )
        session.add(register)
        await session.commit()
        return register.id


async def owner_id() -> uuid.UUID:
    """The first owner's staff id."""
    from app.models.staff_members import StaffMember

    async with AsyncSessionLocal() as session:
        member = (
            (
                await session.execute(
                    select(StaffMember).where(StaffMember.is_owner.is_(True)).limit(1)
                )
            )
            .scalars()
            .first()
        )
        assert member is not None
        return member.id
