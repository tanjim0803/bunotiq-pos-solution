"""The demo seeder — write a running pharmacy's worth of rows.

`python -m app.cli seed-demo` calls `seed_demo`. It builds, in **one
transaction**, everything the screens need to look like a shop that has
been trading: staff, a catalogue with batches and stock on the shelf,
suppliers and purchases, customers and their ledger, sales across the
last four months with their tenders and cash drawer, prescriptions and
dispensings, quotations, stock adjustments, transfers and counts, the
finance ledger and the per-person inbox.

**Development only.** It refuses to run when `APP_ENV=production`. It
reuses the reference vocabulary the migrations seed (categories, brands,
units, forms, manufacturers, roles, tenders, customer groups, locations)
rather than creating its own.

**Idempotent.** If the demo suppliers already exist the command does
nothing and says so. A failed run rolls the whole transaction back, so a
half-seeded database never happens.

The money maths mirrors the server's own rules — the server is the sole
authority on price, discount and tax — so the numbers the screens show
are internally consistent.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.passwords import hash_password
from app.demo import dataset
from app.models.bank_accounts import BankAccount
from app.models.brands import Brand
from app.models.business_settings import BusinessSettings
from app.models.cash_movements import (
    DIRECTION_IN,
    DIRECTION_OUT,
    MOVEMENT_CLOSING_ADJUSTMENT,
    MOVEMENT_OPENING_FLOAT,
    CashMovement,
)
from app.models.cash_register_sessions import CashRegisterSession
from app.models.cash_registers import CashRegister
from app.models.categories import Category
from app.models.customer_groups import CustomerGroup
from app.models.customer_transactions import CustomerTransaction
from app.models.customers import Customer
from app.models.devices import Device
from app.models.dispensing_items import DispensingItem
from app.models.dispensings import Dispensing
from app.models.expenses import Expense
from app.models.financial_transactions import FinancialTransaction
from app.models.goods_receipt_items import GoodsReceiptItem
from app.models.goods_receipts import GoodsReceipt
from app.models.income_entries import IncomeEntry
from app.models.locations import Location
from app.models.manufacturers import Manufacturer
from app.models.medicine_barcodes import MedicineBarcode
from app.models.medicine_batches import MedicineBatch
from app.models.medicine_forms import MedicineForm
from app.models.medicines import Medicine
from app.models.payment_methods import PaymentMethod
from app.models.pharmacy_profile import PharmacyProfile
from app.models.prescription_items import PrescriptionItem
from app.models.prescriptions import Prescription
from app.models.purchase_items import PurchaseItem
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.purchase_orders import PurchaseOrder
from app.models.purchase_return_items import PurchaseReturnItem
from app.models.purchase_returns import PurchaseReturn
from app.models.purchases import Purchase
from app.models.quotations import Quotation, QuotationItem
from app.models.roles import Role
from app.models.sale_items import SaleItem
from app.models.sale_payments import SalePayment
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import SaleReturn
from app.models.sales import Sale
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole
from app.models.stock_adjustment_items import StockAdjustmentItem
from app.models.stock_adjustments import StockAdjustment
from app.models.stock_count_items import StockCountItem
from app.models.stock_counts import StockCount
from app.models.stock_levels import StockLevel
from app.models.stock_movements import (
    MOVEMENT_ADJUSTMENT_ADDITION,
    MOVEMENT_ADJUSTMENT_DAMAGE,
    MOVEMENT_ADJUSTMENT_EXPIRY,
    MOVEMENT_PURCHASE_RECEIPT,
    MOVEMENT_PURCHASE_RETURN,
    MOVEMENT_SALE,
    MOVEMENT_SALE_RETURN,
    MOVEMENT_STOCK_COUNT,
    MOVEMENT_TRANSFER_IN,
    MOVEMENT_TRANSFER_OUT,
    REFERENCE_GOODS_RECEIPT,
    REFERENCE_PURCHASE_RETURN,
    REFERENCE_SALE,
    REFERENCE_STOCK_ADJUSTMENT,
    REFERENCE_STOCK_COUNT,
    REFERENCE_STOCK_TRANSFER,
    StockMovement,
)
from app.models.stock_transfer_items import StockTransferItem
from app.models.stock_transfers import StockTransfer
from app.models.suppliers import Supplier
from app.models.tax_rules import TaxRule
from app.models.units import Unit
from app.services import audit_service, notification_service
from app.services import number_sequence_service as sequences

#: The pharmacy's business timezone.
DHAKA = ZoneInfo("Asia/Dhaka")

#: The password the demo staff share when the environment variable is not
#: set. **Development only** — the command refuses to run in production,
#: and the value is printed so nobody has to guess.
DEFAULT_DEMO_PASSWORD = "Owner@1234"  # noqa: S105 — a documented dev seed value

#: The environment variable an operator may set to override it.
DEMO_PASSWORD_ENV = "BUNOTIQ_OWNER_PASSWORD"  # noqa: S105 — a name, not a password

#: The owner's demo email.
DEFAULT_OWNER_EMAIL = "owner@ybunotiq-pharmacy.com"

#: How far back the sales history reaches.
SALES_DAYS = 120

#: The VAT rate the demo applies. DEC-7 leaves the real rate to the pilot;
#: the demo needs a non-zero rule so the tax screen is not a field of zeroes.
VAT_RATE = Decimal("0.0500")


def _money(value: Decimal | int | str) -> Decimal:
    """Quantize to `NUMERIC(14,2)`, half-up — the money scale."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _qty(value: Decimal | int | str) -> int:
    """A whole number of units — quantities are `INTEGER`.

    A fractional value here would be a bug in the seed rather than a
    data-entry error, so it fails loudly instead of rounding: a demo
    shelf that silently holds half a unit teaches the wrong rule.
    """
    parsed = Decimal(str(value))
    if parsed != parsed.to_integral_value():
        raise ValueError(f"{value!r} is not a whole number of units")
    return int(parsed)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    """A time on a business day, in Asia/Dhaka."""
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=DHAKA)


def _today() -> date:
    """Today, in the pharmacy's timezone."""
    return datetime.now(DHAKA).date()


def _add_months(day: date, months: int) -> date:
    """`day` shifted by whole months, clamped to the first of the month."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1)


@dataclass
class SeedSummary:
    """What the seed wrote, so the CLI can report it."""

    owner_email: str
    already_seeded: bool = False
    counts: dict[str, int] = field(default_factory=dict)

    def report(self) -> str:
        """A human-readable summary."""
        if self.already_seeded:
            return (
                f"The demo data is already present for {self.owner_email}. "
                "Nothing to do."
            )
        lines = [f"Demo data seeded. Sign in as {self.owner_email}."]
        lines.extend(
            f"  {name:<24} {count:>6}" for name, count in sorted(self.counts.items())
        )
        return "\n".join(lines)


@dataclass
class _Medicine:
    """A medicine and the metadata the seeder keeps beside it."""

    spec: dataset.MedicineSpec
    row: Medicine
    unit_id: uuid.UUID
    unit_name: str
    manufacturer_name: str
    supplier_id: uuid.UUID


class _Seeder:
    """Writes the demo dataset into one transaction."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        owner_email: str,
        password: str,
        seed: int = 20261209,
    ) -> None:
        self.session = session
        # Deterministic, so two runs plant the same demo shop.
        self.rng = random.Random(seed)  # noqa: S311 — a seed, not a secret
        self.owner_email = owner_email.strip().lower()
        self.password = password
        self.summary = SeedSummary(owner_email=self.owner_email)

        self.owner_id: uuid.UUID | None = None
        self.staff_ids: dict[str, uuid.UUID] = {}
        self.location_id: uuid.UUID
        self.warehouse_id: uuid.UUID
        self.tax_rule_id: uuid.UUID

        self.categories: dict[str, uuid.UUID] = {}
        self.brands: dict[str, uuid.UUID] = {}
        self.units: dict[str, uuid.UUID] = {}
        self.unit_names: dict[str, str] = {}
        self.forms: dict[str, uuid.UUID] = {}
        self.manufacturers: dict[str, uuid.UUID] = {}
        self.manufacturer_names: dict[str, str] = {}
        self.tenders: dict[str, PaymentMethod] = {}
        self.groups: dict[str, CustomerGroup] = {}
        self.roles: dict[str, uuid.UUID] = {}

        self.stock: dict[tuple[uuid.UUID, uuid.UUID], StockLevel] = {}
        self.medicines: list[_Medicine] = []
        self.customers: list[Customer] = []
        self.customer_balance: dict[uuid.UUID, Decimal] = {}
        self.sessions: dict[date, CashRegisterSession] = {}
        self.groups_by_id: dict[uuid.UUID, CustomerGroup] = {}
        self._batch_medicine: dict[uuid.UUID, uuid.UUID] = {}
        self._batch_row: dict[uuid.UUID, MedicineBatch] = {}
        # Post-sales documents (returns, voids, dispensings, counts) are
        # applied after the trading day. A monotonically increasing clock
        # keeps their `occurred_at` in the same order they are written, so
        # the append-only ledger reconciles row by row.
        self._late_minutes = 0

    # -- small helpers -----------------------------------------------------

    async def _flush(self) -> None:
        await self.session.flush()

    async def _mint(self, key: str) -> str:
        return await sequences.next_number(self.session, key)

    def _late(self) -> datetime:
        """The next minute after closing time, so late writes sort last."""
        self._late_minutes += 1
        return _at(_today(), 21, 0) + timedelta(minutes=self._late_minutes)

    @property
    def _owner(self) -> uuid.UUID:
        if self.owner_id is None:
            raise RuntimeError("The owner has not been created yet.")
        return self.owner_id

    def _staff(self, role_key: str) -> uuid.UUID:
        return self.staff_ids.get(role_key, self._owner)

    async def _apply_stock(
        self,
        *,
        batch_id: uuid.UUID,
        location_id: uuid.UUID,
        delta: int,
        when: datetime,
        movement_type: str,
        reference_type: str,
        reference_id: uuid.UUID | None,
        reference_number: str | None,
        unit_cost: Decimal,
        actor_id: uuid.UUID | None,
        create_missing: bool = False,
    ) -> StockMovement | None:
        """Write one stock movement and move the projection with it.

        Returns `None` when the movement would take the shelf negative,
        writing nothing — the caller skips the document rather than
        overselling.
        """
        level = self.stock.get((batch_id, location_id))
        if level is None:
            if not create_missing:
                return None
            level = StockLevel(
                batch_id=batch_id,
                location_id=location_id,
                quantity_on_hand=0,
                quantity_reserved=0,
                quantity_available=0,
            )
            self.session.add(level)
            await self._flush()
            self.stock[(batch_id, location_id)] = level

        before = level.quantity_available
        after = before + delta
        if after < 0:
            return None

        movement = StockMovement(
            movement_type=movement_type,
            batch_id=batch_id,
            location_id=location_id,
            quantity_delta=_qty(delta),
            quantity_before=_qty(before),
            quantity_after=_qty(after),
            unit_cost_snapshot=_money(unit_cost),
            reference_type=reference_type,
            reference_id=reference_id,
            reference_number=reference_number,
            occurred_at=when,
            actor_id=actor_id,
            device_id=None,
            idempotency_key=None,
            notes=None,
        )
        self.session.add(movement)
        await self._flush()

        level.quantity_on_hand = _qty(level.quantity_on_hand + delta)
        level.quantity_available = _qty(after)
        level.version = level.version + 1
        level.last_movement_id = movement.id
        return movement

    async def _financial(
        self,
        *,
        when: date,
        transaction_type: str,
        direction: str,
        amount: Decimal,
        source_type: str,
        source_id: uuid.UUID,
        source_number: str | None,
        description: str,
        actor_id: uuid.UUID,
        party_type: str | None = None,
        party_id: uuid.UUID | None = None,
        payment_method_id: uuid.UUID | None = None,
        session_id: uuid.UUID | None = None,
    ) -> None:
        code = await self._mint("financial_transaction")
        self.session.add(
            FinancialTransaction(
                transaction_code=code,
                transaction_type=transaction_type,
                direction=direction,
                transaction_date=when,
                amount=_money(amount),
                currency_code="BDT",
                source_type=source_type,
                source_id=source_id,
                source_number=source_number,
                party_type=party_type,
                party_id=party_id,
                payment_method_id=payment_method_id,
                cash_register_session_id=session_id,
                description=description,
            )
        )

    # -- reference ---------------------------------------------------------

    async def _load_reference(self) -> None:
        for category in (await self.session.execute(select(Category))).scalars().all():
            self.categories[category.code] = category.id
        for brand in (await self.session.execute(select(Brand))).scalars().all():
            self.brands[brand.code] = brand.id
        for unit in (await self.session.execute(select(Unit))).scalars().all():
            self.units[unit.code] = unit.id
            self.unit_names[unit.code] = unit.name
        for form in (await self.session.execute(select(MedicineForm))).scalars().all():
            self.forms[form.code] = form.id
        for maker in (await self.session.execute(select(Manufacturer))).scalars().all():
            self.manufacturers[maker.code] = maker.id
            self.manufacturer_names[maker.code] = maker.name
        for method in (
            (await self.session.execute(select(PaymentMethod))).scalars().all()
        ):
            self.tenders[method.code] = method
        for group in (
            (await self.session.execute(select(CustomerGroup))).scalars().all()
        ):
            self.groups[group.code] = group
            self.groups_by_id[group.id] = group
        for role in (await self.session.execute(select(Role))).scalars().all():
            self.roles[role.role_key] = role.id

        self.location_id = (
            await self.session.execute(
                select(Location.id).where(Location.is_default.is_(True))
            )
        ).scalar_one()

    # -- settings ----------------------------------------------------------

    async def _seed_settings(self) -> None:
        profile = (
            (await self.session.execute(select(PharmacyProfile))).scalars().first()
        )
        if profile is None:
            raise RuntimeError(
                "The pharmacy_profile row is missing. Run the migrations."
            )
        spec = dataset.PHARMACY
        profile.trade_name = spec.trade_name
        profile.address_line1 = spec.address_line1
        profile.address_line2 = spec.address_line2
        profile.area = spec.area
        profile.city = spec.city
        profile.postal_code = spec.postal_code
        profile.country_code = "BD"
        profile.phone = spec.phone
        profile.email = spec.email
        profile.license_number = spec.license_number
        profile.owner_name = spec.owner_name

        settings = (
            (await self.session.execute(select(BusinessSettings))).scalars().first()
        )
        if settings is not None:
            settings.receipt_footer = spec.receipt_footer
            settings.receipt_terms = spec.receipt_terms
            settings.paper_size = "thermal-80"
            settings.receipt_show_logo = False
            settings.low_stock_alert_enabled = True
            settings.expiry_alert_days = 90
        await self._flush()

    async def _seed_tax_rule(self) -> None:
        existing = (
            (await self.session.execute(select(TaxRule).where(TaxRule.code == "VAT5")))
            .scalars()
            .first()
        )
        if existing is None:
            self.session.add(
                TaxRule(
                    code="VAT5",
                    name="VAT 5%",
                    rate=VAT_RATE,
                    tax_type="sales",
                    tax_included_in_price=False,
                    applies_to_medicine_category_id=None,
                    is_default=True,
                    is_active=True,
                    effective_from=date(2024, 1, 1),
                    created_by=None,
                )
            )
            await self._flush()
        self.tax_rule_id = (
            await self.session.execute(select(TaxRule.id).where(TaxRule.code == "VAT5"))
        ).scalar_one()

    async def _seed_bank_accounts(self) -> None:
        count = (
            await self.session.execute(select(func.count()).select_from(BankAccount))
        ).scalar_one()
        if count:
            return
        for spec in dataset.BANK_ACCOUNTS:
            self.session.add(
                BankAccount(
                    bank_name=spec.bank_name,
                    account_name=spec.account_name,
                    account_number=spec.account_number,
                    routing_number=spec.routing_number,
                    branch=spec.branch,
                    is_default=spec.is_default,
                    is_active=True,
                )
            )
        await self._flush()
        self.summary.counts["bank_accounts"] = len(dataset.BANK_ACCOUNTS)

    # -- people ------------------------------------------------------------

    async def _seed_staff(self) -> None:
        owner = (
            (
                await self.session.execute(
                    select(StaffMember).where(StaffMember.email == self.owner_email)
                )
            )
            .scalars()
            .first()
        )

        if owner is None:
            owner = StaffMember(
                staff_code="OWNER-001",
                full_name="Yunus Rahman",
                email=self.owner_email,
                username="owner",
                phone="+8801711223344",
                password_hash=hash_password(self.password),
                password_changed_at=datetime.now(UTC),
                must_change_password=False,
                language="en",
                status="active",
                is_owner=True,
                two_factor_enabled=False,
                notification_preferences={},
            )
            self.session.add(owner)
            await self._flush()
        else:
            # Make the demo owner sign-in-able with the documented password.
            owner.password_hash = hash_password(self.password)
            owner.password_changed_at = datetime.now(UTC)
            owner.must_change_password = False
            owner.status = "active"

        self.owner_id = owner.id
        self.staff_ids["administrator"] = owner.id

        if (
            not (
                await self.session.execute(
                    select(StaffRole).where(StaffRole.staff_member_id == owner.id)
                )
            )
            .scalars()
            .first()
        ):
            self.session.add(
                StaffRole(
                    staff_member_id=owner.id,
                    role_id=self.roles["administrator"],
                    assigned_by=owner.id,
                )
            )

        for spec in dataset.STAFF:
            existing = (
                (
                    await self.session.execute(
                        select(StaffMember).where(StaffMember.email == spec.email)
                    )
                )
                .scalars()
                .first()
            )
            if existing is not None:
                self.staff_ids[spec.role_key] = existing.id
                continue
            member = StaffMember(
                staff_code=spec.staff_code,
                full_name=spec.full_name,
                email=spec.email,
                username=spec.username,
                phone=spec.phone,
                password_hash=hash_password(self.password),
                password_changed_at=datetime.now(UTC),
                must_change_password=False,
                language=spec.language,
                status="active",
                is_owner=False,
                two_factor_enabled=False,
                notification_preferences={},
                created_by=owner.id,
            )
            self.session.add(member)
            await self._flush()
            self.session.add(
                StaffRole(
                    staff_member_id=member.id,
                    role_id=self.roles[spec.role_key],
                    assigned_by=owner.id,
                )
            )
            self.staff_ids[spec.role_key] = member.id
            await audit_service.record_audit(
                self.session,
                action="staff.created",
                entity_type="staff_member",
                entity_id=member.id,
                actor_id=owner.id,
                actor_role="administrator",
                after_data={"email": spec.email, "role": spec.role_key},
            )

        await self._seed_device(owner.id)
        self.summary.counts["staff"] = len(dataset.STAFF) + 1

    async def _seed_device(self, owner_id: uuid.UUID) -> None:
        count = (
            await self.session.execute(select(func.count()).select_from(Device))
        ).scalar_one()
        if count:
            return
        device = Device(
            device_name="Counter Terminal 1",
            device_type="pos",
            device_key_hash=hash_password("demo-device-key"),
            serial_number="POS-DHK-0001",
            registered_by=owner_id,
            approved_by=owner_id,
            approved_at=datetime.now(UTC),
            status="active",
            is_offline_enabled=True,
            last_seen_at=datetime.now(UTC),
            last_sync_at=datetime.now(UTC),
        )
        self.session.add(device)
        await self._flush()
        await audit_service.record_audit(
            self.session,
            action="device.registered",
            entity_type="device",
            entity_id=device.id,
            actor_id=owner_id,
            actor_role="administrator",
        )
        await audit_service.record_security_event(
            self.session,
            event_type="device_approved",
            staff_member_id=owner_id,
            actor_id=owner_id,
            severity="info",
            metadata={"device_name": device.device_name},
        )
        self.summary.counts["devices"] = 1

    # -- suppliers and catalogue ------------------------------------------

    async def _seed_suppliers(self) -> list[Supplier]:
        suppliers: list[Supplier] = []
        for spec in dataset.SUPPLIERS:
            row = Supplier(
                supplier_code=spec.supplier_code,
                name=spec.name,
                legal_name=spec.name,
                contact_person=spec.contact_person,
                phone=spec.phone,
                email=spec.email,
                address=spec.address,
                license_number=spec.license_number,
                payment_terms_days=spec.payment_terms_days,
                credit_limit=Decimal(spec.credit_limit),
                is_active=True,
                created_by=self._owner,
            )
            self.session.add(row)
            suppliers.append(row)
        await self._flush()
        self.summary.counts["suppliers"] = len(suppliers)
        return suppliers

    async def _create_medicine(
        self, spec: dataset.MedicineSpec, suppliers: list[Supplier], index: int
    ) -> _Medicine:
        supplier = suppliers[index % len(suppliers)]
        row = Medicine(
            medicine_code=await self._mint("medicine"),
            name=spec.name,
            generic_name=spec.generic,
            strength=spec.strength,
            form_id=self.forms.get(spec.form),
            brand_id=self.brands.get(spec.brand),
            category_id=self.categories.get(spec.category),
            manufacturer_id=self.manufacturers.get(spec.manufacturer),
            base_unit_id=self.units[spec.unit],
            sale_unit_id=self.units[spec.unit],
            pack_size=Decimal(spec.pack_size),
            requires_prescription=spec.requires_prescription,
            is_controlled=spec.controlled,
            is_narcotic=False,
            reorder_level=int(spec.reorder),
            default_purchase_price=Decimal(spec.cost),
            default_selling_price=Decimal(spec.price),
            default_mrp=Decimal(spec.mrp),
            tax_rule_id=self.tax_rule_id,
            is_active=True,
            created_by=self._owner,
        )
        self.session.add(row)
        await self._flush()

        self.session.add(
            MedicineBarcode(
                medicine_id=row.id,
                barcode=f"89012345{index + 1:05d}",
                barcode_type="ean13",
                is_primary=True,
                is_active=True,
            )
        )
        await self._flush()

        return _Medicine(
            spec=spec,
            row=row,
            unit_id=self.units[spec.unit],
            unit_name=self.unit_names[spec.unit],
            manufacturer_name=self.manufacturer_names.get(
                spec.manufacturer, spec.manufacturer
            ),
            supplier_id=supplier.id,
        )

    async def _seed_catalogue(self) -> None:
        suppliers = await self._seed_suppliers()
        for index, spec in enumerate(dataset.MEDICINES):
            self.medicines.append(await self._create_medicine(spec, suppliers, index))
        await self._flush()

        warehouse = Location(
            code="WH1",
            name="Central Warehouse",
            type="warehouse",
            address="Savar, Dhaka",
            is_default=False,
            is_active=True,
        )
        self.session.add(warehouse)
        await self._flush()
        self.warehouse_id = warehouse.id

        batches = (
            (
                await self.session.execute(
                    select(MedicineBatch).where(
                        MedicineBatch.medicine_id.in_(
                            [m.row.id for m in self.medicines]
                        )
                    )
                )
            )
            .scalars()
            .all()
        )
        for batch in batches:
            self._batch_medicine[batch.id] = batch.medicine_id
            self._batch_row[batch.id] = batch

        await self._seed_opening_stock()
        await self._seed_out_of_stock_batches()
        await self._flush()
        self.summary.counts["medicines"] = len(self.medicines)
        self.summary.counts["batches"] = len(self._batch_row) + sum(
            1 for m in self.medicines if m.spec.profile == dataset.PROFILE_OUT
        )

    def _purchase_line_plan(
        self, medicine: _Medicine
    ) -> tuple[int, date, str] | None:
        """The quantity and expiry a purchase line should carry, by profile."""
        spec = medicine.spec
        today = _today()
        if spec.profile == dataset.PROFILE_OUT:
            return None
        if spec.profile == dataset.PROFILE_LOW:
            quantity = max(
                Decimal("5"), (Decimal(spec.reorder) / 2).quantize(Decimal("1"))
            )
            return _qty(quantity), today + timedelta(days=300), "B"
        if spec.profile == dataset.PROFILE_NEAR_EXPIRY:
            return _qty("500"), today + timedelta(days=45), "B"
        if spec.extra_lot:
            return _qty("2000"), today + timedelta(days=540), "C"
        return _qty("1500"), today + timedelta(days=420), "A"

    async def _seed_opening_stock(self) -> None:
        """Bring every medicine onto the shelf before the first sale.

        The purchases are dated in the fortnight before the sales window,
        so the ledger opens with stock and every later sale draws on a
        batch that existed at the time.
        """
        today = _today()
        start = today - timedelta(days=SALES_DAYS - 1)
        purchasable = [
            m for m in self.medicines if m.spec.profile != dataset.PROFILE_OUT
        ]
        groups: list[list[_Medicine]] = [
            purchasable[i : i + 3] for i in range(0, len(purchasable), 3)
        ]
        purchase_count = 0
        for group_index, group in enumerate(groups):
            day = start - timedelta(days=len(groups) - group_index + 2)
            purchase, items = await self._write_purchase(group, day)
            await self._write_receipt(purchase, items, day)
            purchase_count += 1

        for extra in [m for m in self.medicines if m.spec.extra_lot]:
            day = start - timedelta(days=20)
            purchase, items = await self._write_purchase([extra], day)
            await self._write_receipt(purchase, items, day)
            purchase_count += 1

        await self._flush()
        self.summary.counts["purchases"] = purchase_count
        self.summary.counts["goods_receipts"] = purchase_count

    async def _restock(self, day: date, medicines: list[_Medicine]) -> None:
        """A mid-window delivery, received before that day's sales start."""
        purchase, items = await self._write_purchase(medicines, day, restock=True)
        await self._write_receipt(purchase, items, day)
        self.summary.counts["purchases"] = self.summary.counts.get("purchases", 0) + 1
        self.summary.counts["goods_receipts"] = (
            self.summary.counts.get("goods_receipts", 0) + 1
        )

    async def _write_purchase(
        self, medicines: list[_Medicine], day: date, *, restock: bool = False
    ) -> tuple[Purchase, list[tuple[_Medicine, PurchaseItem]]]:
        supplier = (
            await self.session.execute(
                select(Supplier).where(Supplier.id == medicines[0].supplier_id)
            )
        ).scalar_one()
        number = await self._mint("purchase")
        posted_at = _at(day, 9, 0)

        purchase = Purchase(
            purchase_number=number,
            supplier_id=supplier.id,
            purchase_order_id=None,
            location_id=self.location_id,
            status="posted",
            payment_status="paid",
            goods_receipt_status="received",
            invoice_number=f"INV-{number[4:]}",
            invoice_date=day,
            purchase_date=day,
            currency_code="BDT",
            subtotal=Decimal("0"),
            discount_total=Decimal("0"),
            tax_total=Decimal("0"),
            rounding_amount=Decimal("0"),
            total_amount=Decimal("0"),
            paid_amount=Decimal("0"),
            balance_due=Decimal("0"),
            notes=None,
            idempotency_key=None,
            posted_at=posted_at,
            created_by=self._staff("inventory-clerk"),
            created_at=posted_at,
            updated_at=posted_at,
        )
        self.session.add(purchase)
        await self._flush()

        subtotal = Decimal("0")
        lines: list[tuple[_Medicine, PurchaseItem]] = []
        for medicine in medicines:
            plan = self._purchase_line_plan(medicine)
            if plan is None:
                continue
            quantity, expiry, batch_number = plan
            if restock:
                quantity = _qty("300")
                batch_number = "R"
            unit_cost = Decimal(medicine.spec.cost)
            line_total = _money(quantity * unit_cost)
            item = PurchaseItem(
                purchase_id=purchase.id,
                medicine_id=medicine.row.id,
                batch_number=f"{medicine.spec.brand[:3]}-{batch_number}{self.rng.randint(1000, 9999)}",
                expiry_date=expiry,
                quantity=quantity,
                received_quantity=quantity,
                unit_id=medicine.unit_id,
                unit_cost=unit_cost,
                selling_price=Decimal(medicine.spec.price),
                mrp=Decimal(medicine.spec.mrp),
                discount_percent=Decimal("0"),
                discount_amount=Decimal("0"),
                tax_rate=Decimal("0"),
                tax_amount=Decimal("0"),
                line_total=line_total,
                medicine_name_snapshot=medicine.row.name,
                notes=None,
                sort_order=len(lines),
                created_at=posted_at,
            )
            self.session.add(item)
            await self._flush()
            lines.append((medicine, item))
            subtotal += line_total

        purchase.subtotal = _money(subtotal)
        purchase.total_amount = _money(subtotal)
        purchase.paid_amount = _money(subtotal)
        purchase.balance_due = Decimal("0.00")

        await self._financial(
            when=day,
            transaction_type="purchase",
            direction=DIRECTION_OUT,
            amount=subtotal,
            source_type="purchase",
            source_id=purchase.id,
            source_number=purchase.purchase_number,
            description=f"Purchase {purchase.purchase_number}",
            actor_id=self._staff("inventory-clerk"),
            party_type="supplier",
            party_id=supplier.id,
        )
        return purchase, lines

    async def _write_receipt(
        self,
        purchase: Purchase,
        lines: list[tuple[_Medicine, PurchaseItem]],
        day: date,
    ) -> None:
        if not lines:
            return
        receipt_day = day
        posted_at = _at(receipt_day, 9, 30)
        number = await self._mint("goods_receipt")

        receipt = GoodsReceipt(
            grn_number=number,
            purchase_order_id=None,
            purchase_id=purchase.id,
            supplier_id=purchase.supplier_id,
            location_id=self.location_id,
            status="posted",
            receipt_date=receipt_day,
            supplier_delivery_note_number=f"DN-{self.rng.randint(10000, 99999)}",
            total_quantity=0,
            total_value=Decimal("0"),
            notes=None,
            posted_at=posted_at,
            posted_by=self._staff("inventory-clerk"),
            created_by=self._staff("inventory-clerk"),
            created_at=posted_at,
            updated_at=posted_at,
        )
        self.session.add(receipt)
        await self._flush()

        total_qty = Decimal("0")
        total_value = Decimal("0")
        for medicine, item in lines:
            batch = MedicineBatch(
                medicine_id=medicine.row.id,
                supplier_id=purchase.supplier_id,
                manufacturer_id=medicine.row.manufacturer_id,
                batch_number=item.batch_number or f"B-{self.rng.randint(10000, 99999)}",
                manufacture_date=receipt_day - timedelta(days=60),
                expiry_date=item.expiry_date or (receipt_day + timedelta(days=365)),
                status="active",
                unit_cost=item.unit_cost,
                selling_price=item.selling_price,
                mrp=item.mrp,
                purchase_id=purchase.id,
                goods_receipt_item_id=None,
                notes=None,
                is_active=True,
                created_by=self._owner,
            )
            self.session.add(batch)
            await self._flush()
            self._batch_medicine[batch.id] = medicine.row.id
            self._batch_row[batch.id] = batch

            grn_item = GoodsReceiptItem(
                goods_receipt_id=receipt.id,
                medicine_id=medicine.row.id,
                purchase_item_id=item.id,
                batch_number=batch.batch_number,
                manufacture_date=batch.manufacture_date,
                expiry_date=batch.expiry_date,
                quantity=item.quantity,
                unit_id=medicine.unit_id,
                unit_cost=item.unit_cost,
                selling_price=item.selling_price,
                mrp=item.mrp,
                manufactured_batch_id=batch.id,
                rejection_quantity=0,
                notes=None,
                created_at=posted_at,
            )
            self.session.add(grn_item)
            await self._flush()
            batch.goods_receipt_item_id = grn_item.id

            await self._apply_stock(
                batch_id=batch.id,
                location_id=self.location_id,
                delta=item.quantity,
                when=posted_at,
                movement_type=MOVEMENT_PURCHASE_RECEIPT,
                reference_type=REFERENCE_GOODS_RECEIPT,
                reference_id=receipt.id,
                reference_number=receipt.grn_number,
                unit_cost=item.unit_cost,
                actor_id=self._staff("inventory-clerk"),
                create_missing=True,
            )
            total_qty += item.quantity
            total_value += item.line_total

        receipt.total_quantity = _qty(total_qty)
        receipt.total_value = _money(total_value)

    async def _seed_out_of_stock_batches(self) -> None:
        """Give the `out` profile medicines a batch on the shelf, empty."""
        today = _today()
        for medicine in self.medicines:
            if medicine.spec.profile != dataset.PROFILE_OUT:
                continue
            batch = MedicineBatch(
                medicine_id=medicine.row.id,
                supplier_id=medicine.supplier_id,
                manufacturer_id=medicine.row.manufacturer_id,
                batch_number=f"{medicine.spec.brand[:3]}-OLD{self.rng.randint(1000, 9999)}",
                manufacture_date=today - timedelta(days=300),
                expiry_date=today + timedelta(days=300),
                status="active",
                unit_cost=Decimal(medicine.spec.cost),
                selling_price=Decimal(medicine.spec.price),
                mrp=Decimal(medicine.spec.mrp),
                purchase_id=None,
                goods_receipt_item_id=None,
                notes="Opening batch — sold out.",
                is_active=True,
                created_by=self._owner,
            )
            self.session.add(batch)
            await self._flush()
            self._batch_medicine[batch.id] = medicine.row.id
            self._batch_row[batch.id] = batch
            level = StockLevel(
                batch_id=batch.id,
                location_id=self.location_id,
                quantity_on_hand=0,
                quantity_reserved=0,
                quantity_available=0,
                version=1,
            )
            self.session.add(level)
            await self._flush()
            self.stock[(batch.id, self.location_id)] = level

    # -- customers ---------------------------------------------------------

    async def _seed_customers(self) -> None:
        existing = (
            await self.session.execute(
                select(func.count())
                .select_from(Customer)
                .where(Customer.customer_type != "walk_in")
            )
        ).scalar_one()
        if existing:
            self.customers = list(
                (
                    await self.session.execute(
                        select(Customer).where(Customer.customer_type != "walk_in")
                    )
                )
                .scalars()
                .all()
            )
            return
        for spec in dataset.CUSTOMERS:
            group = self.groups.get(spec.group_code)
            customer = Customer(
                customer_code=await self._mint("customer"),
                name=spec.name,
                customer_type=spec.customer_type,
                customer_group_id=group.id if group else None,
                phone=spec.phone,
                email=None,
                address=spec.address,
                date_of_birth=None,
                gender=None,
                credit_limit=Decimal(spec.credit_limit),
                notes=None,
                is_active=True,
                created_by=self._owner,
            )
            self.session.add(customer)
            self.customers.append(customer)
        await self._flush()
        self.summary.counts["customers"] = len(self.customers)

    # -- purchase orders and returns --------------------------------------

    async def _seed_purchase_orders(self, suppliers: list[Supplier]) -> None:
        today = _today()
        specs = [
            ("draft", -2, False),
            ("pending_approval", -5, False),
            ("approved", -9, True),
            ("in_transit", -14, True),
            ("received", -21, True),
        ]
        for index, (status, offset, approved) in enumerate(specs):
            supplier = suppliers[index % len(suppliers)]
            day = today + timedelta(days=offset)
            lines = self.rng.sample(self.medicines, 3)
            order = PurchaseOrder(
                po_number=await self._mint("purchase_order"),
                supplier_id=supplier.id,
                location_id=self.location_id,
                status=status,
                order_date=day,
                expected_delivery_date=day + timedelta(days=10),
                currency_code="BDT",
                subtotal=Decimal("0"),
                tax_total=Decimal("0"),
                total_amount=Decimal("0"),
                notes=None,
                approved_by=self._owner if approved else None,
                approved_at=_at(day, 15, 0) if approved else None,
                created_by=self._staff("inventory-clerk"),
                created_at=_at(day, 9, 0),
                updated_at=_at(day, 9, 0),
            )
            self.session.add(order)
            await self._flush()
            subtotal = Decimal("0")
            for sort_order, medicine in enumerate(lines):
                quantity = _qty(self.rng.choice(["200", "300", "500"]))
                unit_cost = Decimal(medicine.spec.cost)
                line_total = _money(quantity * unit_cost)
                self.session.add(
                    PurchaseOrderItem(
                        purchase_order_id=order.id,
                        medicine_id=medicine.row.id,
                        quantity=quantity,
                        unit_id=medicine.unit_id,
                        unit_cost=unit_cost,
                        discount_percent=Decimal("0"),
                        tax_rate=Decimal("0"),
                        tax_amount=Decimal("0"),
                        line_total=line_total,
                        received_quantity=quantity
                        if status == "received"
                        else Decimal("0"),
                        notes=None,
                        sort_order=sort_order,
                    )
                )
                subtotal += line_total
            order.subtotal = _money(subtotal)
            order.total_amount = _money(subtotal)
        await self._flush()
        self.summary.counts["purchase_orders"] = len(specs)

    async def _seed_purchase_returns(self) -> None:
        start = _today() - timedelta(days=SALES_DAYS - 1)
        purchases = (
            (
                await self.session.execute(
                    select(Purchase).order_by(Purchase.purchase_date.desc()).limit(2)
                )
            )
            .scalars()
            .all()
        )
        count = 0
        for index, purchase in enumerate(purchases):
            items = (
                (
                    await self.session.execute(
                        select(PurchaseItem)
                        .where(PurchaseItem.purchase_id == purchase.id)
                        .limit(1)
                    )
                )
                .scalars()
                .all()
            )
            if not items:
                continue
            item = items[0]
            batch = (
                (
                    await self.session.execute(
                        select(MedicineBatch).where(
                            MedicineBatch.purchase_id == purchase.id,
                            MedicineBatch.medicine_id == item.medicine_id,
                        )
                    )
                )
                .scalars()
                .first()
            )
            if batch is None:
                continue
            day = start + timedelta(days=index - 2)
            quantity = _qty("20")
            return_row = PurchaseReturn(
                return_number=await self._mint("purchase_return"),
                purchase_id=purchase.id,
                supplier_id=purchase.supplier_id,
                status="completed",
                return_date=day,
                reason_code="damaged" if index == 0 else "expired",
                reason_note="Returned to supplier on inspection.",
                total_amount=_money(quantity * item.unit_cost),
                credit_note_number=f"CN-{self.rng.randint(10000, 99999)}",
                credit_issued_at=_at(day, 12, 0),
                approved_by=self._staff("manager"),
                approved_at=_at(day, 12, 0),
                idempotency_key=None,
                created_by=self._staff("inventory-clerk"),
            )
            self.session.add(return_row)
            await self._flush()
            self.session.add(
                PurchaseReturnItem(
                    purchase_return_id=return_row.id,
                    purchase_item_id=item.id,
                    medicine_id=item.medicine_id,
                    batch_id=batch.id,
                    quantity=quantity,
                    unit_id=item.unit_id,
                    unit_cost=item.unit_cost,
                    line_total=_money(quantity * item.unit_cost),
                    restock_quantity=0,
                    disposition="dispose",
                )
            )
            await self._apply_stock(
                batch_id=batch.id,
                location_id=self.location_id,
                delta=-quantity,
                when=_at(day, 12, 0),
                movement_type=MOVEMENT_PURCHASE_RETURN,
                reference_type=REFERENCE_PURCHASE_RETURN,
                reference_id=return_row.id,
                reference_number=return_row.return_number,
                unit_cost=item.unit_cost,
                actor_id=self._staff("inventory-clerk"),
            )
            count += 1
        await self._flush()
        self.summary.counts["purchase_returns"] = count

    # -- sales -------------------------------------------------------------

    async def _seed_sales(self) -> None:
        register = (
            (await self.session.execute(select(CashRegister).limit(1)))
            .scalars()
            .first()
        )
        if register is None:
            raise RuntimeError("No cash register is seeded. Run the migrations.")
        today = _today()
        start = today - timedelta(days=SALES_DAYS - 1)
        cashier = self._staff("cashier")
        sellable = [
            m
            for m in self.medicines
            if m.spec.profile not in (dataset.PROFILE_LOW, dataset.PROFILE_OUT)
        ]
        total_sales = 0

        for offset in range(SALES_DAYS):
            day = start + timedelta(days=offset)

            # A mid-window delivery every third week, before the doors open.
            if offset >= 21 and (offset - 21) % 21 == 0:
                await self._restock(day, self.rng.sample(sellable, 4))

            opened = _at(day, 9, 0)
            session_row = CashRegisterSession(
                cash_register_id=register.id,
                opened_by=cashier,
                status="open",
                opened_at=opened,
                opening_float=_money("5000"),
                total_cash_in=_money("5000"),
                total_cash_out=Decimal("0"),
                total_sales_amount=Decimal("0"),
                expected_cash=_money("5000"),
                variance_amount=Decimal("0"),
            )
            self.session.add(session_row)
            await self._flush()
            self.sessions[day] = session_row
            self.session.add(
                CashMovement(
                    cash_register_session_id=session_row.id,
                    movement_type=MOVEMENT_OPENING_FLOAT,
                    amount=_money("5000"),
                    direction=DIRECTION_IN,
                    description="Opening float",
                    reference_type=None,
                    reference_id=None,
                    reference_number=None,
                    occurred_at=opened,
                    balance_after=_money("5000"),
                    created_by=cashier,
                )
            )

            sale_count = self.rng.randint(2, 6)
            minutes = sorted(self.rng.sample(range(600, 1200), k=sale_count))
            for minute in minutes:
                built = self._build_sale_lines(sellable)
                if not built:
                    continue
                tender = self._pick_tender()
                customer = self._pick_customer()
                if customer is not None and self.rng.random() < 0.15:
                    tender = "credit"
                result = await self._create_sale(
                    when=_at(day, 0, 0) + timedelta(minutes=minute),
                    cashier_id=cashier,
                    lines=built,
                    tender_code=tender,
                    customer=customer,
                    session_row=session_row,
                )
                if result is not None:
                    total_sales += 1

            if day != today:
                closed = _at(day, 21, 0)
                expected = _money(
                    session_row.total_cash_in - session_row.total_cash_out
                )
                variance = _money(
                    self.rng.choice(["0", "0", "0", "0", "5", "-5", "10"])
                )
                counted = _money(expected + variance)
                session_row.status = "closed"
                session_row.closed_by = cashier
                session_row.closed_at = closed
                session_row.closing_counted = counted
                session_row.expected_cash = expected
                session_row.variance_amount = variance
                session_row.variance_note = (
                    "Cashier count." if variance == 0 else "Minor count difference."
                )
                if variance != 0:
                    self.session.add(
                        CashMovement(
                            cash_register_session_id=session_row.id,
                            movement_type=MOVEMENT_CLOSING_ADJUSTMENT,
                            amount=_money(abs(variance)),
                            direction=DIRECTION_IN if variance > 0 else DIRECTION_OUT,
                            description="Closing count adjustment",
                            reference_type=None,
                            reference_id=None,
                            reference_number=None,
                            occurred_at=closed,
                            balance_after=counted,
                            created_by=cashier,
                        )
                    )
            else:
                session_row.expected_cash = _money(
                    session_row.total_cash_in - session_row.total_cash_out
                )
            await self._flush()

        self.summary.counts["sales"] = total_sales
        self.summary.counts["cash_register_sessions"] = len(self.sessions)

    def _pick_tender(self) -> str:
        return self.rng.choices(
            ["cash", "card", "mobile_banking", "bank_transfer"],
            weights=[55, 20, 20, 5],
        )[0]

    def _pick_customer(self) -> Customer | None:
        if not self.customers or self.rng.random() > 0.4:
            return None
        return self.rng.choice(self.customers)

    def _build_sale_lines(self, pool: list[_Medicine]) -> list[dict[str, Any]]:
        if not pool:
            return []
        picked = self.rng.sample(pool, k=min(len(pool), self.rng.randint(1, 4)))
        lines: list[dict[str, Any]] = []
        for medicine in picked:
            batch, level = self._pick_batch(medicine.row.id)
            if batch is None or level is None or level.quantity_available < 1:
                continue
            quantity = _qty(self.rng.randint(2, 12))
            if level.quantity_available < quantity:
                quantity = _qty(level.quantity_available)
            lines.append(
                {
                    "medicine": medicine,
                    "batch": batch,
                    "level": level,
                    "quantity": quantity,
                }
            )
        return lines

    def _pick_batch(
        self, medicine_id: uuid.UUID
    ) -> tuple[MedicineBatch | None, StockLevel | None]:
        matching = [
            (batch_id, level)
            for (batch_id, location_id), level in self.stock.items()
            if location_id == self.location_id
            and level.quantity_available > 0
            and self._batch_medicine.get(batch_id) == medicine_id
        ]
        if not matching:
            return None, None
        batch_id, level = self.rng.choice(matching)
        return self._batch_row[batch_id], level

    async def _create_sale(
        self,
        *,
        when: datetime,
        cashier_id: uuid.UUID,
        lines: list[dict[str, Any]],
        tender_code: str,
        customer: Customer | None,
        session_row: CashRegisterSession | None,
        note: str | None = None,
        prescription_id: uuid.UUID | None = None,
    ) -> tuple[Sale, list[SaleItem]] | None:
        if not lines:
            return None
        for line in lines:
            if line["level"].quantity_available < line["quantity"]:
                return None

        group = (
            self.groups_by_id.get(customer.customer_group_id)
            if customer is not None and customer.customer_group_id is not None
            else None
        )
        group_discount = group.discount_percent if group is not None else Decimal("0")

        subtotal = Decimal("0")
        discount_total = Decimal("0")
        tax_total = Decimal("0")
        priced: list[dict[str, Any]] = []
        for line in lines:
            line_medicine: _Medicine = line["medicine"]
            quantity: Decimal = line["quantity"]
            unit_price = _money(line_medicine.row.default_selling_price)
            gross = _money(quantity * unit_price)
            discount_amount = _money(gross * group_discount / Decimal("100"))
            base = _money(gross - discount_amount)
            tax_amount = _money(base * VAT_RATE)
            line_total = _money(base + tax_amount)
            subtotal += gross
            discount_total += discount_amount
            tax_total += tax_amount
            priced.append(
                {
                    **line,
                    "unit_price": unit_price,
                    "discount_percent": group_discount,
                    "discount_amount": discount_amount,
                    "tax_amount": tax_amount,
                    "line_total": line_total,
                }
            )

        grand_total = _money(subtotal - discount_total + tax_total)
        on_account = customer is not None and tender_code == "credit"
        paid_amount = Decimal("0.00") if on_account else grand_total
        balance_due = _money(grand_total - paid_amount)
        payment_status = (
            "unpaid"
            if paid_amount == 0
            else ("paid" if balance_due == 0 else "partial")
        )

        sale = Sale(
            sale_number=await self._mint("sale"),
            local_sale_id=None,
            customer_id=customer.id if customer else None,
            location_id=self.location_id,
            cash_register_session_id=session_row.id if session_row else None,
            status="posted",
            payment_status=payment_status,
            source="online",
            device_id=None,
            client_created_at=None,
            subtotal=_money(subtotal),
            line_discount_total=_money(discount_total),
            invoice_discount_amount=Decimal("0.00"),
            tax_total=_money(tax_total),
            rounding_amount=Decimal("0.00"),
            grand_total=grand_total,
            paid_amount=_money(paid_amount),
            change_amount=Decimal("0.00"),
            balance_due=balance_due,
            currency_code="BDT",
            prescription_id=prescription_id,
            customer_note=note,
            idempotency_key=None,
            posted_at=when,
            created_by=cashier_id,
            created_at=when,
            updated_at=when,
        )
        self.session.add(sale)
        await self._flush()

        sale_items: list[SaleItem] = []
        for index, line in enumerate(priced):
            medicine: _Medicine = line["medicine"]
            batch: MedicineBatch = line["batch"]
            item = SaleItem(
                sale_id=sale.id,
                medicine_id=medicine.row.id,
                batch_id=batch.id,
                quantity=line["quantity"],
                unit_id=medicine.unit_id,
                unit_price=line["unit_price"],
                unit_cost_snapshot=_money(batch.unit_cost),
                discount_percent=line["discount_percent"],
                discount_amount=line["discount_amount"],
                tax_rule_id=self.tax_rule_id,
                tax_rate_snapshot=VAT_RATE,
                tax_amount=line["tax_amount"],
                line_total=line["line_total"],
                medicine_name_snapshot=medicine.row.name,
                generic_name_snapshot=medicine.row.generic_name,
                batch_number_snapshot=batch.batch_number,
                expiry_date_snapshot=batch.expiry_date,
                manufacturer_snapshot=medicine.manufacturer_name,
                unit_name_snapshot=medicine.unit_name,
                is_prescription_item=medicine.spec.requires_prescription,
                line_index=index,
                created_at=when,
            )
            self.session.add(item)
            await self._flush()
            sale_items.append(item)

            await self._apply_stock(
                batch_id=batch.id,
                location_id=self.location_id,
                delta=-line["quantity"],
                when=when,
                movement_type=MOVEMENT_SALE,
                reference_type=REFERENCE_SALE,
                reference_id=sale.id,
                reference_number=sale.sale_number,
                unit_cost=batch.unit_cost,
                actor_id=cashier_id,
            )

        if session_row is not None:
            session_row.total_sales_amount = _money(
                session_row.total_sales_amount + grand_total
            )

        if not on_account:
            tender = self.tenders[tender_code]
            change = Decimal("0.00")
            amount = grand_total
            if tender_code == "cash":
                amount = (grand_total / Decimal("10")).quantize(
                    Decimal("1"), rounding=ROUND_CEILING
                ) * Decimal("10")
                change = _money(amount - grand_total)
            self.session.add(
                SalePayment(
                    sale_id=sale.id,
                    payment_method_id=tender.id,
                    amount=_money(amount),
                    applied_amount=grand_total,
                    change_amount=change,
                    reference_number=(
                        f"APPR-{self.rng.randint(100000, 999999)}"
                        if tender.requires_reference
                        else None
                    ),
                    is_store_credit=False,
                    credit_amount=Decimal("0"),
                    status="captured",
                    idempotency_key=None,
                    processed_at=when,
                    created_by=cashier_id,
                    created_at=when,
                )
            )
            if tender_code == "cash" and session_row is not None:
                session_row.total_cash_in = _money(
                    session_row.total_cash_in + grand_total
                )
                self.session.add(
                    CashMovement(
                        cash_register_session_id=session_row.id,
                        movement_type=MOVEMENT_SALE,
                        amount=grand_total,
                        direction=DIRECTION_IN,
                        description=f"Sale {sale.sale_number}",
                        reference_type="sale",
                        reference_id=sale.id,
                        reference_number=sale.sale_number,
                        occurred_at=when,
                        balance_after=_money(
                            session_row.total_cash_in - session_row.total_cash_out
                        ),
                        created_by=cashier_id,
                    )
                )

        if customer is not None and balance_due > 0:
            balance = (
                self.customer_balance.get(customer.id, Decimal("0.00")) + balance_due
            )
            self.customer_balance[customer.id] = balance
            self.session.add(
                CustomerTransaction(
                    transaction_number=await self._mint("customer_transaction"),
                    customer_id=customer.id,
                    transaction_type="sale",
                    debit_amount=balance_due,
                    credit_amount=Decimal("0.00"),
                    balance_after=_money(balance),
                    reference_type="sale",
                    reference_id=str(sale.id),
                    reference_number=sale.sale_number,
                    business_date=when.date(),
                    occurred_at=when,
                    notes=None,
                    created_by=cashier_id,
                    created_at=when,
                )
            )

        if paid_amount > 0:
            await self._financial(
                when=when.date(),
                transaction_type="sale",
                direction=DIRECTION_IN,
                amount=paid_amount,
                source_type="sale",
                source_id=sale.id,
                source_number=sale.sale_number,
                description=f"Sale {sale.sale_number}",
                actor_id=cashier_id,
                party_type="customer" if customer else "none",
                party_id=customer.id if customer else None,
                payment_method_id=self.tenders[tender_code].id,
                session_id=session_row.id if session_row else None,
            )
        return sale, sale_items

    # -- returns and voids -------------------------------------------------

    async def _seed_sale_returns(self) -> None:
        today = _today()
        sales = (
            (
                await self.session.execute(
                    select(Sale)
                    .where(
                        Sale.status == "posted",
                        Sale.created_at >= _at(today - timedelta(days=60), 0, 0),
                    )
                    .order_by(Sale.created_at.desc())
                    .limit(6)
                )
            )
            .scalars()
            .all()
        )
        count = 0
        for sale in sales:
            items = (
                (
                    await self.session.execute(
                        select(SaleItem).where(SaleItem.sale_id == sale.id).limit(1)
                    )
                )
                .scalars()
                .all()
            )
            if not items:
                continue
            item = items[0]
            quantity = _qty("1")
            when = self._late()
            return_day = when.date()
            refund = _money(item.unit_price * quantity)
            sale_return = SaleReturn(
                return_number=await self._mint("sales_return"),
                sale_id=sale.id,
                customer_id=sale.customer_id,
                location_id=self.location_id,
                status="completed",
                return_date=return_day,
                reason_code="customer_request",
                reason_note="Customer returned an unopened pack.",
                subtotal=refund,
                tax_total=Decimal("0"),
                discount_total=Decimal("0"),
                total_amount=refund,
                refund_amount=refund,
                refund_method_id=self.tenders["cash"].id,
                restock_approved=True,
                approved_by=self._staff("manager"),
                approved_at=when,
                idempotency_key=None,
                created_by=self._staff("cashier"),
            )
            self.session.add(sale_return)
            await self._flush()
            self.session.add(
                SaleReturnItem(
                    sale_return_id=sale_return.id,
                    sale_item_id=item.id,
                    medicine_id=item.medicine_id,
                    batch_id=item.batch_id,
                    quantity=quantity,
                    unit_id=item.unit_id,
                    unit_price=item.unit_price,
                    unit_cost_snapshot=item.unit_cost_snapshot,
                    discount_amount=Decimal("0"),
                    tax_amount=Decimal("0"),
                    line_total=refund,
                    restock_quantity=quantity,
                    disposition="return_to_stock",
                    reason_note=None,
                )
            )
            await self._apply_stock(
                batch_id=item.batch_id,
                location_id=self.location_id,
                delta=quantity,
                when=when,
                movement_type=MOVEMENT_SALE_RETURN,
                reference_type=REFERENCE_SALE,
                reference_id=sale_return.id,
                reference_number=sale_return.return_number,
                unit_cost=item.unit_cost_snapshot,
                actor_id=self._staff("cashier"),
            )
            sale.status = "partially_returned"
            await self._financial(
                when=return_day,
                transaction_type="sale_return",
                direction=DIRECTION_OUT,
                amount=refund,
                source_type="sale_return",
                source_id=sale_return.id,
                source_number=sale_return.return_number,
                description=f"Refund {sale_return.return_number}",
                actor_id=self._staff("cashier"),
            )
            count += 1
        await self._flush()
        self.summary.counts["sale_returns"] = count

    async def _seed_voids(self) -> None:
        sales = (
            (
                await self.session.execute(
                    select(Sale)
                    .where(Sale.status == "posted")
                    .order_by(Sale.created_at.desc())
                    .offset(10)
                    .limit(2)
                )
            )
            .scalars()
            .all()
        )
        for sale in sales:
            items = (
                (
                    await self.session.execute(
                        select(SaleItem).where(SaleItem.sale_id == sale.id)
                    )
                )
                .scalars()
                .all()
            )
            when = self._late()
            for item in items:
                await self._apply_stock(
                    batch_id=item.batch_id,
                    location_id=self.location_id,
                    delta=item.quantity,
                    when=when,
                    movement_type=MOVEMENT_SALE_RETURN,
                    reference_type=REFERENCE_SALE,
                    reference_id=sale.id,
                    reference_number=sale.sale_number,
                    unit_cost=item.unit_cost_snapshot,
                    actor_id=self._staff("manager"),
                )
            sale.status = "voided"
            sale.voided_at = when
            sale.void_reason = "Entered in error — voided by the manager."
        await self._flush()
        self.summary.counts["voided_sales"] = len(sales)

    # -- prescriptions -----------------------------------------------------

    async def _seed_prescriptions(self) -> None:
        today = _today()
        if (
            await self.session.execute(select(func.count()).select_from(Prescription))
        ).scalar_one():
            return
        by_generic: dict[str, list[_Medicine]] = {}
        for medicine in self.medicines:
            by_generic.setdefault(medicine.row.generic_name or "", []).append(medicine)

        for index, spec in enumerate(dataset.PRESCRIPTIONS):
            issue = today - timedelta(days=self.rng.randint(1, 25))
            customer = self.customers[index % len(self.customers)]
            prescription = Prescription(
                prescription_number=await self._mint("prescription"),
                customer_id=customer.id,
                patient_name=spec.patient_name,
                patient_age=spec.patient_age,
                patient_gender=spec.patient_gender,
                patient_contact=customer.phone,
                doctor_name=spec.doctor_name,
                doctor_registration_no=f"BMDC-{self.rng.randint(10000, 99999)}",
                hospital_or_clinic=spec.hospital,
                issue_date=issue,
                validity_days=30,
                valid_until=issue + timedelta(days=30),
                status="received",
                priority=spec.priority,
                notes=None,
                clinical_notes=f"Advised follow-up for {spec.patient_name}.",
                diagnosed_condition=None,
                idempotency_key=None,
                created_by=self._staff("pharmacist"),
            )
            self.session.add(prescription)
            await self._flush()

            items: list[PrescriptionItem] = []
            for sort_order, generic in enumerate(spec.generics):
                candidates = by_generic.get(generic) or []
                if not candidates:
                    continue
                medicine = candidates[0]
                item = PrescriptionItem(
                    prescription_id=prescription.id,
                    medicine_id=medicine.row.id,
                    quantity=_qty(self.rng.randint(10, 30)),
                    unit_id=medicine.unit_id,
                    dosage="1+0+1",
                    frequency="Twice daily",
                    duration="7 days",
                    instructions="Take after meals.",
                    dispensed_quantity=0,
                    status="pending",
                    notes=None,
                    sort_order=sort_order,
                )
                self.session.add(item)
                await self._flush()
                items.append(item)

            if index < 6 and items:
                await self._dispense(prescription, items, customer)

        await self._flush()
        self.summary.counts["prescriptions"] = len(dataset.PRESCRIPTIONS)

    async def _dispense(
        self,
        prescription: Prescription,
        items: list[PrescriptionItem],
        customer: Customer,
    ) -> None:
        when = self._late()
        lines = []
        for item in items:
            medicine = next(m for m in self.medicines if m.row.id == item.medicine_id)
            batch, level = self._pick_batch(item.medicine_id)
            if batch is None or level is None:
                continue
            quantity = min(item.quantity, level.quantity_available)
            if quantity < 1:
                continue
            lines.append(
                {
                    "medicine": medicine,
                    "batch": batch,
                    "level": level,
                    "quantity": _qty(quantity),
                }
            )
        if not lines:
            return

        result = await self._create_sale(
            when=when,
            cashier_id=self._staff("pharmacist"),
            lines=lines,
            tender_code="cash",
            customer=customer,
            session_row=self.sessions.get(_today()),
            note=f"Dispensed against {prescription.prescription_number}",
            prescription_id=prescription.id,
        )
        if result is None:
            return
        sale, sale_items = result

        dispensing = Dispensing(
            prescription_id=prescription.id,
            sale_id=sale.id,
            dispensed_by=self._staff("pharmacist"),
            dispensed_at=when,
            status="completed",
            note=None,
        )
        self.session.add(dispensing)
        await self._flush()

        by_medicine = {item.medicine_id: item for item in sale_items}
        for item in items:
            sale_item = by_medicine.get(item.medicine_id)
            if sale_item is None:
                continue
            item.dispensed_quantity = sale_item.quantity
            item.status = "dispensed"
            self.session.add(
                DispensingItem(
                    dispensing_id=dispensing.id,
                    prescription_item_id=item.id,
                    medicine_id=item.medicine_id,
                    batch_id=sale_item.batch_id,
                    sale_item_id=sale_item.id,
                    quantity=sale_item.quantity,
                    unit_id=item.unit_id,
                    unit_price=sale_item.unit_price,
                    unit_cost_snapshot=sale_item.unit_cost_snapshot,
                    tax_amount=sale_item.tax_amount,
                    line_total=sale_item.line_total,
                )
            )
        remaining = [item for item in items if item.status != "dispensed"]
        prescription.status = "partially_dispensed" if remaining else "dispensed"
        await self._flush()
        self.summary.counts["dispensings"] = (
            self.summary.counts.get("dispensings", 0) + 1
        )

    # -- quotations --------------------------------------------------------

    async def _seed_quotations(self) -> None:
        today = _today()
        statuses = ["draft", "sent", "accepted", "rejected", "expired", "sent"]
        for index, status in enumerate(statuses):
            day = today - timedelta(days=self.rng.randint(2, 20) + index)
            customer = self.customers[index % len(self.customers)]
            lines = self.rng.sample(self.medicines, 2)
            items: list[QuotationItem] = []
            subtotal = Decimal("0")
            for sort_order, medicine in enumerate(lines):
                quantity = _qty(self.rng.choice(["50", "100", "200"]))
                unit_price = _money(medicine.row.default_selling_price)
                gross = _money(quantity * unit_price)
                tax_amount = _money(gross * VAT_RATE)
                items.append(
                    QuotationItem(
                        quotation_id=None,
                        medicine_id=medicine.row.id,
                        batch_id=None,
                        quantity=quantity,
                        unit_id=medicine.unit_id,
                        unit_price=unit_price,
                        discount_percent=Decimal("0"),
                        discount_amount=Decimal("0"),
                        tax_rate=VAT_RATE,
                        tax_amount=tax_amount,
                        line_total=_money(gross + tax_amount),
                        medicine_name_snapshot=medicine.row.name,
                        available_quantity=None,
                        notes=None,
                        sort_order=sort_order,
                    )
                )
                subtotal += gross
            quotation = Quotation(
                quotation_number=await self._mint("quotation"),
                customer_id=customer.id,
                location_id=self.location_id,
                status=status,
                quotation_date=day,
                valid_until=day + timedelta(days=14),
                currency_code="BDT",
                subtotal=_money(subtotal),
                discount_total=Decimal("0"),
                tax_total=_money(subtotal * VAT_RATE),
                grand_total=_money(subtotal + _money(subtotal * VAT_RATE)),
                converted_sale_id=None,
                notes="Bulk order enquiry.",
                terms="Prices valid for 14 days.",
                rejection_reason="Customer found a cheaper supplier."
                if status == "rejected"
                else None,
                created_by=self._staff("manager"),
                sent_at=_at(day, 12, 0) if status != "draft" else None,
                responded_at=(
                    _at(day + timedelta(days=1), 12, 0)
                    if status in ("accepted", "rejected")
                    else None
                ),
                converted_at=None,
            )
            self.session.add(quotation)
            await self._flush()
            for item in items:
                item.quotation_id = quotation.id
                self.session.add(item)
            await self._flush()
        self.summary.counts["quotations"] = len(statuses)

    # -- stock documents ---------------------------------------------------

    async def _seed_stock_documents(self) -> None:
        await self._seed_adjustment(
            MOVEMENT_ADJUSTMENT_EXPIRY, "expiry", "expired_in_storage"
        )
        await self._seed_adjustment(
            MOVEMENT_ADJUSTMENT_DAMAGE, "damage", "damaged_in_transit"
        )
        await self._seed_adjustment(
            MOVEMENT_ADJUSTMENT_ADDITION, "addition", "found_in_stock"
        )
        await self._seed_transfer()
        await self._seed_count()
        await self._flush()

    async def _seed_adjustment(
        self, movement_type: str, adj_type: str, reason: str
    ) -> None:
        when = self._late()
        day = when.date()
        increasing = movement_type == MOVEMENT_ADJUSTMENT_ADDITION
        line = self.rng.choice(self.medicines)
        batch, level = self._pick_batch(line.row.id)
        if batch is None or level is None:
            return
        quantity = _qty(self.rng.randint(2, 10))
        delta = quantity if increasing else -quantity
        if not increasing and level.quantity_available < quantity:
            quantity = _qty("1")
            delta = -quantity
            if level.quantity_available < quantity:
                return

        adjustment = StockAdjustment(
            adjustment_number=await self._mint("stock_adjustment"),
            location_id=self.location_id,
            adjustment_type=adj_type,
            reason_code=reason,
            reason_note="Recorded during routine shelf check.",
            status="posted",
            business_date=day,
            total_quantity=_qty(abs(delta)),
            total_value=_money(abs(delta) * batch.unit_cost),
            idempotency_key=None,
            created_by=self._staff("inventory-clerk"),
            approved_by=self._staff("manager"),
        )
        self.session.add(adjustment)
        await self._flush()

        before = level.quantity_available
        after = before + delta
        self.session.add(
            StockAdjustmentItem(
                stock_adjustment_id=adjustment.id,
                medicine_id=line.row.id,
                batch_id=batch.id,
                quantity=_qty(delta),
                quantity_before=_qty(before),
                quantity_after=_qty(after),
                unit_cost=_money(batch.unit_cost),
                total_value=_money(abs(delta) * batch.unit_cost),
                reason_note=None,
            )
        )
        await self._apply_stock(
            batch_id=batch.id,
            location_id=self.location_id,
            delta=delta,
            when=when,
            movement_type=movement_type,
            reference_type=REFERENCE_STOCK_ADJUSTMENT,
            reference_id=adjustment.id,
            reference_number=adjustment.adjustment_number,
            unit_cost=batch.unit_cost,
            actor_id=self._staff("inventory-clerk"),
        )
        self.summary.counts["stock_adjustments"] = (
            self.summary.counts.get("stock_adjustments", 0) + 1
        )

    async def _seed_transfer(self) -> None:
        dispatched = self._late()
        received = self._late()
        day = dispatched.date()
        pool = [m for m in self.medicines if m.spec.profile == dataset.PROFILE_NORMAL]
        if not pool:
            return
        line = self.rng.choice(pool)
        batch, level = self._pick_batch(line.row.id)
        if batch is None or level is None:
            return
        quantity = _qty("50")
        if level.quantity_available < quantity:
            return

        transfer = StockTransfer(
            transfer_number=await self._mint("stock_transfer"),
            from_location_id=self.location_id,
            to_location_id=self.warehouse_id,
            status="received",
            transfer_date=day,
            dispatched_at=dispatched,
            received_at=received,
            total_quantity=quantity,
            total_value=_money(quantity * batch.unit_cost),
            notes="Reserve stock to the warehouse.",
            idempotency_key=None,
            created_by=self._staff("inventory-clerk"),
        )
        self.session.add(transfer)
        await self._flush()
        self.session.add(
            StockTransferItem(
                stock_transfer_id=transfer.id,
                medicine_id=line.row.id,
                batch_id=batch.id,
                quantity=quantity,
                quantity_received=quantity,
                unit_id=line.unit_id,
                unit_cost=_money(batch.unit_cost),
                line_total=_money(quantity * batch.unit_cost),
            )
        )
        await self._apply_stock(
            batch_id=batch.id,
            location_id=self.location_id,
            delta=-quantity,
            when=dispatched,
            movement_type=MOVEMENT_TRANSFER_OUT,
            reference_type=REFERENCE_STOCK_TRANSFER,
            reference_id=transfer.id,
            reference_number=transfer.transfer_number,
            unit_cost=batch.unit_cost,
            actor_id=self._staff("inventory-clerk"),
        )
        await self._apply_stock(
            batch_id=batch.id,
            location_id=self.warehouse_id,
            delta=quantity,
            when=received,
            movement_type=MOVEMENT_TRANSFER_IN,
            reference_type=REFERENCE_STOCK_TRANSFER,
            reference_id=transfer.id,
            reference_number=transfer.transfer_number,
            unit_cost=batch.unit_cost,
            actor_id=self._staff("inventory-clerk"),
            create_missing=True,
        )
        self.summary.counts["stock_transfers"] = 1

    async def _seed_count(self) -> None:
        when = self._late()
        day = when.date()
        lines: list[tuple[_Medicine, MedicineBatch, int, int, int]] = []
        total_variance = Decimal("0")
        total_value = Decimal("0")
        for line in self.rng.sample(self.medicines, 3):
            batch, level = self._pick_batch(line.row.id)
            if batch is None or level is None:
                continue
            expected = level.quantity_available
            counted = expected + _qty(self.rng.choice(["0", "0", "-2", "-1", "1"]))
            if counted < 0:
                counted = 0
            variance = _qty(counted - expected)
            lines.append((line, batch, expected, counted, variance))
            total_variance += variance
            total_value += _money(variance * batch.unit_cost)

        count = StockCount(
            count_number=await self._mint("stock_count"),
            location_id=self.location_id,
            status="posted",
            count_date=day,
            counted_by=self._staff("inventory-clerk"),
            posted_by=self._staff("manager"),
            posted_at=when,
            total_variance_quantity=_qty(total_variance),
            total_variance_value=_money(total_value),
            notes="Monthly cycle count.",
            idempotency_key=None,
        )
        self.session.add(count)
        await self._flush()

        for line, batch, expected, counted, variance in lines:
            self.session.add(
                StockCountItem(
                    stock_count_id=count.id,
                    medicine_id=line.row.id,
                    batch_id=batch.id,
                    expected_quantity=_qty(expected),
                    counted_quantity=_qty(counted),
                    variance_quantity=variance,
                    unit_cost=_money(batch.unit_cost),
                    variance_value=_money(variance * batch.unit_cost),
                    note=None,
                )
            )
            if variance != 0:
                await self._apply_stock(
                    batch_id=batch.id,
                    location_id=self.location_id,
                    delta=variance,
                    when=when,
                    movement_type=MOVEMENT_STOCK_COUNT,
                    reference_type=REFERENCE_STOCK_COUNT,
                    reference_id=count.id,
                    reference_number=count.count_number,
                    unit_cost=batch.unit_cost,
                    actor_id=self._staff("inventory-clerk"),
                )
        self.summary.counts["stock_counts"] = 1

    # -- finance -----------------------------------------------------------

    async def _seed_finance(self) -> None:
        today = _today()
        first_of_month = today.replace(day=1)
        expense_count = 0
        income_count = 0
        for month_offset in range(6):
            anchor = _add_months(first_of_month, -month_offset)
            for spec in dataset.MONTHLY_EXPENSES:
                day = anchor + timedelta(days=self.rng.randint(0, 6))
                if day > today:
                    continue
                when = _at(day, 17, 0)
                session_row = self.sessions.get(day)
                expense = Expense(
                    expense_number=await self._mint("expense"),
                    expense_date=day,
                    category=spec.category,
                    description=spec.description,
                    payment_method_id=self.tenders[
                        "cash" if spec.cash else "bank_transfer"
                    ].id,
                    amount=Decimal(spec.amount),
                    tax_amount=Decimal("0"),
                    vendor_name=spec.vendor,
                    receipt_number=f"RC-{self.rng.randint(10000, 99999)}",
                    cash_register_session_id=session_row.id
                    if (spec.cash and session_row)
                    else None,
                    status="posted",
                    idempotency_key=None,
                    notes=None,
                    created_by=self._staff("manager"),
                    created_at=when,
                    updated_at=when,
                )
                self.session.add(expense)
                await self._flush()
                await self._financial(
                    when=day,
                    transaction_type="expense",
                    direction=DIRECTION_OUT,
                    amount=Decimal(spec.amount),
                    source_type="expense",
                    source_id=expense.id,
                    source_number=expense.expense_number,
                    description=spec.description,
                    actor_id=self._staff("manager"),
                    session_id=expense.cash_register_session_id,
                )
                expense_count += 1

        for index, income_spec in enumerate(dataset.INCOME_ENTRIES):
            day = today - timedelta(days=20 + index * 25)
            income = IncomeEntry(
                income_number=await self._mint("income"),
                income_date=day,
                source=income_spec.source,
                description=income_spec.description,
                amount=Decimal(income_spec.amount),
                payment_method_id=self.tenders["cash"].id,
                reference_type=None,
                reference_id=None,
                cash_register_session_id=None,
                status="posted",
                idempotency_key=None,
                notes=None,
                created_by=self._staff("manager"),
                created_at=_at(day, 15, 0),
                updated_at=_at(day, 15, 0),
            )
            self.session.add(income)
            await self._flush()
            await self._financial(
                when=day,
                transaction_type="income",
                direction=DIRECTION_IN,
                amount=Decimal(income_spec.amount),
                source_type="income",
                source_id=income.id,
                source_number=income.income_number,
                description=income_spec.description,
                actor_id=self._staff("manager"),
            )
            income_count += 1

        for customer in self.customers[:3]:
            balance = self.customer_balance.get(customer.id, Decimal("0"))
            if balance <= 0:
                continue
            amount = _money(balance / 2)
            day = today - timedelta(days=self.rng.randint(5, 30))
            self.customer_balance[customer.id] = _money(balance - amount)
            self.session.add(
                CustomerTransaction(
                    transaction_number=await self._mint("customer_transaction"),
                    customer_id=customer.id,
                    transaction_type="payment",
                    debit_amount=Decimal("0"),
                    credit_amount=amount,
                    balance_after=self.customer_balance[customer.id],
                    reference_type="payment",
                    reference_id=None,
                    reference_number=None,
                    business_date=day,
                    occurred_at=_at(day, 14, 0),
                    notes="Part payment received.",
                    created_by=self._staff("cashier"),
                )
            )

        await self._flush()
        self.summary.counts["expenses"] = expense_count
        self.summary.counts["income_entries"] = income_count

    # -- inbox and audit ---------------------------------------------------

    async def _seed_notifications(self) -> None:
        generated = await notification_service.generate_notifications(self.session)
        written = await notification_service.publish_notifications(
            self.session, generated
        )
        self.summary.counts["notifications"] = written

    async def _seed_audit(self) -> None:
        await audit_service.record_audit(
            self.session,
            action="settings.updated",
            entity_type="business_settings",
            entity_id=None,
            actor_id=self._owner,
            actor_role="administrator",
            after_data={"receipt_footer": dataset.PHARMACY.receipt_footer},
        )
        await self._flush()

    # -- the run -----------------------------------------------------------

    async def run(self) -> SeedSummary:
        await self._load_reference()
        await self._seed_settings()
        await self._seed_tax_rule()
        await self._seed_staff()
        await self._seed_bank_accounts()
        await self._seed_catalogue()
        await self._seed_customers()
        suppliers = list((await self.session.execute(select(Supplier))).scalars().all())
        await self._seed_purchase_orders(suppliers)
        await self._seed_purchase_returns()
        await self._seed_sales()
        await self._seed_sale_returns()
        await self._seed_voids()
        await self._seed_prescriptions()
        await self._seed_quotations()
        await self._seed_stock_documents()
        await self._seed_finance()
        await self._seed_notifications()
        await self._seed_audit()
        await self._flush()
        return self.summary


async def seed_demo(
    session: AsyncSession,
    *,
    owner_email: str,
    password: str,
) -> SeedSummary:
    """Seed the demo dataset, or report that it is already present."""
    existing = (
        (
            await session.execute(
                select(Supplier).where(
                    Supplier.supplier_code == dataset.SUPPLIERS[0].supplier_code
                )
            )
        )
        .scalars()
        .first()
    )
    if existing is not None:
        return SeedSummary(owner_email=owner_email, already_seeded=True)

    seeder = _Seeder(session, owner_email=owner_email, password=password)
    return await seeder.run()
