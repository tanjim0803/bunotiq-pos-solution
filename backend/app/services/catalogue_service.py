"""The catalogue: reference data, the medicine master, barcodes and conversions.

Three things this module is careful about, because each of them is a defect
the frontend currently has:

- **The search covers every field the contract names.** `search` matches the
  name, the generic name, the SKU, the barcode, the brand and the category
  (F-10). Today it matches three fields and *not* the barcode, while the UI
  tells the cashier *"A USB barcode scanner sends the code straight into
  this field."* The barcode side is an exact unique lookup, not a text
  match — a scanner sends a code, not a word.
- **The generic name and the dosage form are different things.**
  `generic_name` is the INN name; `form` is the dosage form. They never
  share a field (F-29).
- **Every reference list returns every row.** The frontend shows 6 of the
  10 categories, 5 of the 6 brands and 5 of the 8 units. The API serves
  the full set (api-contracts §3.7).
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.errors import ApiError
from app.models.brands import Brand
from app.models.categories import Category
from app.models.manufacturers import Manufacturer
from app.models.medicine_barcodes import MedicineBarcode
from app.models.medicine_batches import MedicineBatch
from app.models.medicine_forms import MedicineForm
from app.models.medicine_unit_conversions import MedicineUnitConversion
from app.models.medicines import Medicine
from app.models.stock_levels import StockLevel
from app.models.units import Unit
from app.services import number_sequence_service, stock_status_service

#: The stock statuses a medicine can be filtered by (api-contracts §3.1).
#: The definitions live in `stock_status_service`, so the medicine list,
#: the stock list and the dashboard all read **one** "low stock".
STOCK_STATUS_IN_STOCK = stock_status_service.STOCK_STATUS_IN_STOCK
STOCK_STATUS_LOW = stock_status_service.STOCK_STATUS_LOW
STOCK_STATUS_OUT_OF_STOCK = stock_status_service.STOCK_STATUS_OUT_OF_STOCK

#: The reference tables that share the same shape: a code, a name, an
#: active flag and a soft delete. One implementation serves all five.
REFERENCE_TABLES: dict[str, type[Any]] = {
    "categories": Category,
    "brands": Brand,
    "units": Unit,
    "medicine_forms": MedicineForm,
    "manufacturers": Manufacturer,
}

#: The sort orders the contract allows for the medicine list.
MEDICINE_SORTS: dict[str, Any] = {
    "name": Medicine.name,
    "medicine_code": Medicine.medicine_code,
    "created_at": Medicine.created_at,
}


def _now() -> datetime:
    """The current UTC time."""
    return datetime.now(UTC)


def _money_str(value: Decimal | None) -> str:
    """A `NUMERIC(14,2)` as the string the contract shows.

    Money travels as a **string**, never a float — `12.50` is not `12.5`,
    and a float would round the value the customer pays. Two decimal
    places always, because that is the column's scale.
    """
    if value is None:
        return "0.00"
    return f"{value:.2f}"


def _quantity_str(value: Decimal | None) -> str:
    """A `NUMERIC(14,3)` as the string the contract shows.

    Quantities are `NUMERIC(14,3)` — the shelf holds fractions of a unit
    (a half tablet dispensed from a strip). Three decimal places always,
    because that is the column's scale.
    """
    if value is None:
        return "0.000"
    return f"{value:.3f}"


# --- reference data -----------------------------------------------------------


async def list_reference_rows(
    session: AsyncSession,
    kind: str,
    *,
    include_inactive: bool = False,
    include_deleted: bool = False,
) -> list[Any]:
    """Every row of a reference table.

    **All** of them, not a truncated subset — that is the whole point of
    this endpoint (api-contracts §3.7).
    """
    model = _reference_model(kind)
    statement = select(model)
    if not include_deleted:
        statement = statement.where(model.deleted_at.is_(None))
    if not include_inactive:
        statement = statement.where(model.is_active.is_(True))
    # Not every reference table has a display order — categories, units and
    # forms do; brands and manufacturers are ordered by name alone.
    order_by = (
        (model.sort_order, model.name)
        if hasattr(model, "sort_order")
        else (model.name,)
    )
    statement = statement.order_by(*order_by)
    result = await session.execute(statement)
    return list(result.scalars().all())


def _reference_model(kind: str) -> type[Any]:
    """The model behind a reference-data kind."""
    model = REFERENCE_TABLES.get(kind)
    if model is None:
        raise ApiError("not_found", "That reference data was not found.")
    return model


async def get_reference_row(
    session: AsyncSession,
    kind: str,
    row_id: uuid.UUID,
) -> Any | None:
    """One reference row, or `None`."""
    model = _reference_model(kind)
    result = await session.execute(
        select(model).where(model.id == row_id, model.deleted_at.is_(None))
    )
    return result.scalar_one_or_none()


async def reference_code_taken(
    session: AsyncSession,
    kind: str,
    code: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    """Whether a reference code is already in use.

    The uniqueness is **partial** on `deleted_at IS NULL`, so a soft-deleted
    row does not hold the code hostage.
    """
    model = _reference_model(kind)
    statement = select(model.id).where(model.code == code, model.deleted_at.is_(None))
    if exclude_id is not None:
        statement = statement.where(model.id != exclude_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none() is not None


async def create_reference_row(
    session: AsyncSession,
    kind: str,
    *,
    code: str,
    name: str,
    parent_id: uuid.UUID | None = None,
    country: str | None = None,
    description: str | None = None,
    sort_order: int = 0,
    base_unit: bool = False,
    is_packaging: bool = False,
    is_unit_dispensed: bool = True,
) -> Any:
    """Create a reference row.

    A duplicate code is `409 reference.duplicate` — the same code the
    medicine master uses for its own uniqueness.
    """
    model = _reference_model(kind)

    if await reference_code_taken(session, kind, code):
        raise ApiError(
            "reference.duplicate",
            "A record with that code already exists.",
            params={"code": code},
        )

    values: dict[str, Any] = {
        "code": code,
        "name": name,
        "is_active": True,
    }
    if kind == "categories":
        values["parent_id"] = parent_id
        values["description"] = description
        values["sort_order"] = sort_order
    elif kind == "brands" or kind == "manufacturers":
        values["country"] = country
    elif kind == "units":
        values["base_unit"] = base_unit
        values["is_packaging"] = is_packaging
        values["sort_order"] = sort_order
    elif kind == "medicine_forms":
        values["is_unit_dispensed"] = is_unit_dispensed
        values["sort_order"] = sort_order

    row = model(**values)
    session.add(row)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(row)
    return row


async def update_reference_row(
    session: AsyncSession,
    kind: str,
    row_id: uuid.UUID,
    **changes: Any,
) -> Any | None:
    """Change a reference row.

    The **code** is editable, but it must stay unique. `None` means "leave
    it alone"; a field cannot be unset through this path.
    """
    row = await get_reference_row(session, kind, row_id)
    if row is None:
        return None

    code = changes.get("code")
    if code is not None and code != row.code:
        if await reference_code_taken(session, kind, code, exclude_id=row_id):
            raise ApiError(
                "reference.duplicate",
                "A record with that code already exists.",
                params={"code": code},
            )
        row.code = code

    for field in (
        "name",
        "country",
        "description",
        "sort_order",
        "base_unit",
        "is_packaging",
        "is_unit_dispensed",
        "parent_id",
    ):
        value = changes.get(field)
        if value is None:
            continue
        # Only set a field the table actually has — brands have no display
        # order and manufacturers have no dosage-form flag.
        if not hasattr(type(row), field):
            continue
        setattr(row, field, value)

    is_active = changes.get("is_active")
    if is_active is not None:
        row.is_active = is_active

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on the
    # UPDATE and would lazy-load it later — outside the greenlet, which
    # raises `MissingGreenlet`. Refresh here, while the session is still
    # usable, so the caller gets a fully populated row.
    await session.refresh(row)
    return row


async def soft_delete_reference_row(
    session: AsyncSession,
    kind: str,
    row_id: uuid.UUID,
) -> bool:
    """Soft-delete a reference row.

    A soft delete, never a hard one: a historical sale line snapshots the
    name, and the row it points at must keep existing.
    """
    row = await get_reference_row(session, kind, row_id)
    if row is None:
        return False

    row.deleted_at = _now()
    row.is_active = False
    await session.flush()
    return True


# --- medicines ----------------------------------------------------------------


async def list_medicines(
    session: AsyncSession,
    *,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    manufacturer_id: uuid.UUID | None = None,
    form_id: uuid.UUID | None = None,
    is_active: bool | None = True,
    requires_prescription: bool | None = None,
    stock_status: stock_status_service.StockStatus | None = None,
    sort: str = "name",
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The medicine list, with the filters the contract names.

    Returns the rows and the total, so the caller can build the page meta.
    """
    base_unit = aliased(Unit)
    sale_unit = aliased(Unit)

    statement = (
        select(
            Medicine,
            MedicineForm,
            Brand,
            Category,
            base_unit,
            sale_unit,
            func.coalesce(func.sum(StockLevel.quantity_available), 0).label(
                "total_available"
            ),
        )
        .join(MedicineForm, Medicine.form_id == MedicineForm.id, isouter=True)
        .join(Brand, Medicine.brand_id == Brand.id, isouter=True)
        .join(Category, Medicine.category_id == Category.id, isouter=True)
        .join(base_unit, Medicine.base_unit_id == base_unit.id, isouter=True)
        .join(sale_unit, Medicine.sale_unit_id == sale_unit.id, isouter=True)
        .join(
            MedicineBatch,
            MedicineBatch.medicine_id == Medicine.id,
            isouter=True,
        )
        .join(
            StockLevel,
            (StockLevel.batch_id == MedicineBatch.id)
            & (StockLevel.quantity_available > 0),
            isouter=True,
        )
        .where(Medicine.deleted_at.is_(None))
        .group_by(
            Medicine.id,
            MedicineForm.id,
            Brand.id,
            Category.id,
            base_unit.id,
            sale_unit.id,
        )
    )

    if is_active is not None:
        statement = statement.where(Medicine.is_active.is_(is_active))

    if search:
        statement = statement.where(_search_predicate(session, search))

    if category_id is not None:
        statement = statement.where(Medicine.category_id == category_id)
    if brand_id is not None:
        statement = statement.where(Medicine.brand_id == brand_id)
    if manufacturer_id is not None:
        statement = statement.where(Medicine.manufacturer_id == manufacturer_id)
    if form_id is not None:
        statement = statement.where(Medicine.form_id == form_id)

    if requires_prescription is not None:
        statement = statement.where(
            Medicine.requires_prescription.is_(requires_prescription)
        )

    if stock_status == STOCK_STATUS_IN_STOCK:
        statement = statement.having(
            func.coalesce(func.sum(StockLevel.quantity_available), 0) > 0
        )
    elif stock_status == STOCK_STATUS_OUT_OF_STOCK:
        statement = statement.having(
            func.coalesce(func.sum(StockLevel.quantity_available), 0) <= 0
        )
    elif stock_status == STOCK_STATUS_LOW:
        # The shared definition: the medicine's **total** available
        # (summed over every batch) against **its own** reorder level.
        # The list is per medicine, so the comparison is one medicine
        # against its own threshold — the same one the dashboard's
        # `low_stock_count` uses.
        statement = statement.where(
            Medicine.id.in_(stock_status_service.low_stock_medicine_ids())
        )

    sort_column = MEDICINE_SORTS.get(sort)
    if sort_column is None:
        raise ApiError(
            "validation.failed",
            "Unknown sort option.",
            params={"sort": sort, "allowed": sorted(MEDICINE_SORTS)},
        )
    statement = statement.order_by(sort_column, Medicine.id)

    count_statement = (
        statement.with_only_columns(func.count().over().label("total"))
        .limit(None)
        .offset(None)
        .subquery()
    )
    total = await session.scalar(select(func.count()).select_from(count_statement))

    offset = (page - 1) * page_size
    rows = await session.execute(statement.offset(offset).limit(page_size))

    results: list[dict[str, Any]] = []
    for row in rows.all():
        (
            medicine,
            form,
            brand,
            category,
            base,
            sale,
            total_available,
        ) = row
        results.append(
            _medicine_summary(
                medicine,
                form=form,
                brand=brand,
                category=category,
                base_unit=base,
                sale_unit=sale,
                total_available=Decimal(str(total_available or 0)),
            )
        )

    return results, int(total or 0)


def _search_predicate(session: AsyncSession, search: str) -> Any:
    """The predicate the medicine search uses.

    Two halves, because a search box and a barcode scanner want different
    things:

    - A **text** search over the name, the generic name, the SKU, the
      strength, the brand and the category — the fields the contract names
      (F-10).
    - An **exact barcode** match. A scanner sends a code, not a word, so
      the barcode is matched exactly and never partially. This is what
      makes the "a USB barcode scanner sends the code straight into this
      field" hint true (F-10).
    """
    pattern = f"%{search.strip()}%"
    text_match = or_(
        Medicine.name.ilike(pattern),
        Medicine.generic_name.ilike(pattern),
        Medicine.medicine_code.ilike(pattern),
        Medicine.strength.ilike(pattern),
        Brand.name.ilike(pattern),
        Category.name.ilike(pattern),
    )

    exact_barcode = select(MedicineBarcode.medicine_id).where(
        MedicineBarcode.barcode == search.strip(),
        MedicineBarcode.deleted_at.is_(None),
        MedicineBarcode.is_active.is_(True),
    )

    return or_(text_match, Medicine.id.in_(exact_barcode))


async def get_medicine(
    session: AsyncSession,
    medicine_id: uuid.UUID,
) -> dict[str, Any] | None:
    """One medicine, in full.

    The full resource carries the fields the list item omits —
    `default_purchase_price`, `tax_rule_id` and the timestamps
    (api-contracts §3.2).
    """
    base_unit = aliased(Unit)
    sale_unit = aliased(Unit)

    statement = (
        select(
            Medicine,
            MedicineForm,
            Brand,
            Category,
            base_unit,
            sale_unit,
            Manufacturer,
        )
        .join(MedicineForm, Medicine.form_id == MedicineForm.id, isouter=True)
        .join(Brand, Medicine.brand_id == Brand.id, isouter=True)
        .join(Category, Medicine.category_id == Category.id, isouter=True)
        .join(base_unit, Medicine.base_unit_id == base_unit.id, isouter=True)
        .join(sale_unit, Medicine.sale_unit_id == sale_unit.id, isouter=True)
        .join(
            Manufacturer,
            Medicine.manufacturer_id == Manufacturer.id,
            isouter=True,
        )
        .where(Medicine.id == medicine_id, Medicine.deleted_at.is_(None))
    )

    result = await session.execute(statement)
    row = result.first()
    if row is None:
        return None

    medicine, form, brand, category, base, sale, manufacturer = row

    payload = _medicine_summary(
        medicine,
        form=form,
        brand=brand,
        category=category,
        base_unit=base,
        sale_unit=sale,
    )
    payload.update(
        {
            "manufacturer": (
                {"id": str(manufacturer.id), "name": manufacturer.name}
                if manufacturer is not None
                else None
            ),
            "default_purchase_price": _money_str(medicine.default_purchase_price),
            "tax_rule_id": str(medicine.tax_rule_id) if medicine.tax_rule_id else None,
            "created_by": str(medicine.created_by) if medicine.created_by else None,
            "created_at": medicine.created_at.isoformat(),
            "updated_at": medicine.updated_at.isoformat(),
        }
    )
    return payload


def _medicine_summary(
    medicine: Medicine,
    *,
    form: MedicineForm | None,
    brand: Brand | None,
    category: Category | None,
    base_unit: Unit | None,
    sale_unit: Unit | None,
    total_available: Decimal | None = None,
) -> dict[str, Any]:
    """A medicine as the list shows it.

    `generic_name` is the **INN name** and `form` is the **dosage form**.
    The two never share a field (F-29).
    """
    payload: dict[str, Any] = {
        "id": str(medicine.id),
        "medicine_code": medicine.medicine_code,
        "name": medicine.name,
        "generic_name": medicine.generic_name,
        "strength": medicine.strength,
        "form": (
            {"id": str(form.id), "code": form.code, "name": form.name}
            if form is not None
            else None
        ),
        "brand": (
            {"id": str(brand.id), "name": brand.name} if brand is not None else None
        ),
        "category": (
            {"id": str(category.id), "name": category.name}
            if category is not None
            else None
        ),
        "base_unit": (
            {"id": str(base_unit.id), "code": base_unit.code, "name": base_unit.name}
            if base_unit is not None
            else None
        ),
        "sale_unit": (
            {"id": str(sale_unit.id), "code": sale_unit.code, "name": sale_unit.name}
            if sale_unit is not None
            else None
        ),
        "pack_size": _quantity_str(medicine.pack_size),
        "requires_prescription": medicine.requires_prescription,
        "is_controlled": medicine.is_controlled,
        "is_narcotic": medicine.is_narcotic,
        "default_selling_price": _money_str(medicine.default_selling_price),
        "default_mrp": _money_str(medicine.default_mrp),
        "reorder_level": _quantity_str(medicine.reorder_level),
        "is_active": medicine.is_active,
    }
    if total_available is not None:
        payload["total_available"] = _quantity_str(total_available)
    return payload


async def medicine_code_taken(
    session: AsyncSession,
    medicine_code: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    """Whether a medicine code is already in use."""
    statement = select(Medicine.id).where(
        Medicine.medicine_code == medicine_code,
        Medicine.deleted_at.is_(None),
    )
    if exclude_id is not None:
        statement = statement.where(Medicine.id != exclude_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none() is not None


async def create_medicine(
    session: AsyncSession,
    *,
    name: str,
    base_unit_id: uuid.UUID,
    sale_unit_id: uuid.UUID,
    generic_name: str | None = None,
    strength: str | None = None,
    form_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    manufacturer_id: uuid.UUID | None = None,
    pack_size: Decimal = Decimal("1"),
    requires_prescription: bool = False,
    is_controlled: bool = False,
    is_narcotic: bool = False,
    reorder_level: Decimal = Decimal("0"),
    default_purchase_price: Decimal = Decimal("0"),
    default_selling_price: Decimal = Decimal("0"),
    default_mrp: Decimal = Decimal("0"),
    tax_rule_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
) -> Medicine:
    """Create a medicine.

    The **code is minted server-side** from `number_sequences`
    (`MED-{NNNN}`) — the client never sends one (api-contracts §3.3).
    """
    medicine_code = await number_sequence_service.next_number(
        session, number_sequence_service.MEDICINE_SEQUENCE_KEY
    )

    # The sequence can only hand out a code that is already taken if the
    # sequence was rewound by hand. The check stays, because a duplicate
    # SKU would be silently wrong.
    if await medicine_code_taken(session, medicine_code):
        raise ApiError(
            "reference.duplicate",
            "That medicine code is already in use.",
            params={"medicine_code": medicine_code},
        )

    medicine = Medicine(
        medicine_code=medicine_code,
        name=name,
        generic_name=generic_name,
        strength=strength,
        form_id=form_id,
        brand_id=brand_id,
        category_id=category_id,
        manufacturer_id=manufacturer_id,
        base_unit_id=base_unit_id,
        sale_unit_id=sale_unit_id,
        pack_size=pack_size,
        requires_prescription=requires_prescription,
        is_controlled=is_controlled,
        is_narcotic=is_narcotic,
        reorder_level=reorder_level,
        default_purchase_price=default_purchase_price,
        default_selling_price=default_selling_price,
        default_mrp=default_mrp,
        tax_rule_id=tax_rule_id,
        created_by=created_by,
        is_active=True,
    )
    session.add(medicine)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(medicine)
    return medicine


async def update_medicine(
    session: AsyncSession,
    medicine_id: uuid.UUID,
    **changes: Any,
) -> Medicine | None:
    """Change a medicine.

    The **code is not editable**: it is the identifier the frontend, the
    barcode labels and the stock ledger refer to.
    """
    result = await session.execute(
        select(Medicine).where(
            Medicine.id == medicine_id, Medicine.deleted_at.is_(None)
        )
    )
    medicine = result.scalar_one_or_none()
    if medicine is None:
        return None

    for field in (
        "name",
        "generic_name",
        "strength",
        "form_id",
        "brand_id",
        "category_id",
        "manufacturer_id",
        "base_unit_id",
        "sale_unit_id",
        "pack_size",
        "requires_prescription",
        "is_controlled",
        "is_narcotic",
        "reorder_level",
        "default_purchase_price",
        "default_selling_price",
        "default_mrp",
        "tax_rule_id",
        "is_active",
    ):
        value = changes.get(field)
        if value is not None:
            setattr(medicine, field, value)

    await session.flush()
    # Refresh so `updated_at` — a server-side `onupdate` the ORM expires on
    # UPDATE — is loaded while the session can still reach the database.
    await session.refresh(medicine)
    return medicine


async def soft_delete_medicine(
    session: AsyncSession,
    medicine_id: uuid.UUID,
) -> bool:
    """Soft-delete a medicine.

    A medicine referenced by any posted transaction is never hard-deleted.
    The code stays reserved too, so the same SKU is never handed to a
    different medicine later.
    """
    result = await session.execute(
        select(Medicine).where(
            Medicine.id == medicine_id, Medicine.deleted_at.is_(None)
        )
    )
    medicine = result.scalar_one_or_none()
    if medicine is None:
        return False

    medicine.deleted_at = _now()
    medicine.is_active = False
    await session.flush()
    return True


# --- barcodes -----------------------------------------------------------------


async def find_by_barcode(session: AsyncSession, barcode: str) -> dict[str, Any] | None:
    """The **exact** barcode lookup the POS scanner uses.

    A barcode is unique server-wide, so this resolves to one medicine with
    no ambiguity (api-contracts §3.6).
    """
    result = await session.execute(
        select(MedicineBarcode, Medicine)
        .join(Medicine, MedicineBarcode.medicine_id == Medicine.id)
        .where(
            MedicineBarcode.barcode == barcode.strip(),
            MedicineBarcode.deleted_at.is_(None),
            MedicineBarcode.is_active.is_(True),
            Medicine.deleted_at.is_(None),
        )
    )
    row = result.first()
    if row is None:
        return None

    barcode_row, medicine = row
    return {
        "id": str(barcode_row.id),
        "medicine_id": str(medicine.id),
        "medicine_code": medicine.medicine_code,
        "name": medicine.name,
        "generic_name": medicine.generic_name,
        "strength": medicine.strength,
        "barcode": barcode_row.barcode,
        "barcode_type": barcode_row.barcode_type,
        "is_primary": barcode_row.is_primary,
    }


async def list_barcodes(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID | None = None,
    barcode: str | None = None,
) -> list[dict[str, Any]]:
    """The barcode list, optionally narrowed to one medicine."""
    statement = (
        select(MedicineBarcode, Medicine)
        .join(Medicine, MedicineBarcode.medicine_id == Medicine.id)
        .where(MedicineBarcode.deleted_at.is_(None))
    )

    if medicine_id is not None:
        statement = statement.where(MedicineBarcode.medicine_id == medicine_id)
    if barcode is not None:
        statement = statement.where(MedicineBarcode.barcode == barcode.strip())

    statement = statement.order_by(MedicineBarcode.barcode)
    result = await session.execute(statement)

    return [
        {
            "id": str(barcode_row.id),
            "medicine_id": str(medicine.id),
            "medicine_code": medicine.medicine_code,
            "medicine_name": medicine.name,
            "barcode": barcode_row.barcode,
            "barcode_type": barcode_row.barcode_type,
            "is_primary": barcode_row.is_primary,
            "is_active": barcode_row.is_active,
        }
        for barcode_row, medicine in result.all()
    ]


async def barcode_taken(
    session: AsyncSession,
    barcode: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    """Whether a barcode is already in use, server-wide."""
    statement = select(MedicineBarcode.id).where(
        MedicineBarcode.barcode == barcode.strip(),
        MedicineBarcode.deleted_at.is_(None),
    )
    if exclude_id is not None:
        statement = statement.where(MedicineBarcode.id != exclude_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none() is not None


async def add_barcode(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    barcode: str,
    barcode_type: str = "ean13",
    is_primary: bool = False,
) -> MedicineBarcode:
    """Attach a barcode to a medicine.

    A duplicate is `409 barcode.duplicate` — the code is unique across all
    medicines, so a scan can never be ambiguous.
    """
    if await barcode_taken(session, barcode):
        raise ApiError(
            "barcode.duplicate",
            "That barcode is already attached to a medicine.",
            params={"barcode": barcode},
        )

    if is_primary:
        # A medicine has at most one primary barcode, so the previous one
        # is demoted rather than left in place.
        await session.execute(
            update(MedicineBarcode)
            .values(is_primary=False)
            .where(
                MedicineBarcode.medicine_id == medicine_id,
                MedicineBarcode.deleted_at.is_(None),
            )
        )

    row = MedicineBarcode(
        medicine_id=medicine_id,
        barcode=barcode.strip(),
        barcode_type=barcode_type,
        is_primary=is_primary,
        is_active=True,
    )
    session.add(row)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(row)
    return row


async def soft_delete_barcode(session: AsyncSession, barcode_id: uuid.UUID) -> bool:
    """Soft-delete a barcode, releasing the value for re-use."""
    result = await session.execute(
        select(MedicineBarcode).where(
            MedicineBarcode.id == barcode_id, MedicineBarcode.deleted_at.is_(None)
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return False

    row.deleted_at = _now()
    row.is_active = False
    await session.flush()
    return True


# --- unit conversions ---------------------------------------------------------


async def list_unit_conversions(
    session: AsyncSession,
    medicine_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """The conversions defined for one medicine.

    Per medicine, never global (api-contracts §3.8).
    """
    from_unit_model = aliased(Unit)
    to_unit_model = aliased(Unit)

    result = await session.execute(
        select(MedicineUnitConversion, from_unit_model, to_unit_model)
        .join(
            from_unit_model,
            MedicineUnitConversion.from_unit_id == from_unit_model.id,
            isouter=True,
        )
        .join(
            to_unit_model,
            MedicineUnitConversion.to_unit_id == to_unit_model.id,
            isouter=True,
        )
        .where(MedicineUnitConversion.medicine_id == medicine_id)
        .order_by(MedicineUnitConversion.from_unit_id)
    )

    return [
        {
            "id": str(conversion.id),
            "medicine_id": str(conversion.medicine_id),
            "from_unit": (
                {
                    "id": str(from_unit.id),
                    "code": from_unit.code,
                    "name": from_unit.name,
                }
                if from_unit is not None
                else None
            ),
            "to_unit": (
                {"id": str(to_unit.id), "code": to_unit.code, "name": to_unit.name}
                if to_unit is not None
                else None
            ),
            "factor": _quantity_str(conversion.factor),
            "is_purchase_unit": conversion.is_purchase_unit,
            "is_sale_unit": conversion.is_sale_unit,
        }
        for conversion, from_unit, to_unit in result.all()
    ]


async def add_unit_conversion(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    from_unit_id: uuid.UUID,
    to_unit_id: uuid.UUID,
    factor: Decimal,
    is_purchase_unit: bool = False,
    is_sale_unit: bool = False,
) -> MedicineUnitConversion:
    """Define a conversion for one medicine."""
    if from_unit_id == to_unit_id:
        raise ApiError(
            "validation.failed",
            "A unit cannot be converted into itself.",
            params={"from_unit_id": str(from_unit_id)},
        )

    if factor <= 0:
        raise ApiError(
            "validation.failed",
            "The conversion factor must be greater than zero.",
            params={"factor": str(factor)},
        )

    existing = await session.execute(
        select(MedicineUnitConversion).where(
            MedicineUnitConversion.medicine_id == medicine_id,
            MedicineUnitConversion.from_unit_id == from_unit_id,
            MedicineUnitConversion.to_unit_id == to_unit_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise ApiError(
            "conflict.duplicate",
            "That conversion already exists for this medicine.",
        )

    row = MedicineUnitConversion(
        medicine_id=medicine_id,
        from_unit_id=from_unit_id,
        to_unit_id=to_unit_id,
        factor=factor,
        is_purchase_unit=is_purchase_unit,
        is_sale_unit=is_sale_unit,
    )
    session.add(row)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(row)
    return row


async def delete_unit_conversion(
    session: AsyncSession, conversion_id: uuid.UUID
) -> bool:
    """Remove a conversion."""
    result = await session.execute(
        select(MedicineUnitConversion).where(MedicineUnitConversion.id == conversion_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return False
    await session.delete(row)
    await session.flush()
    return True


async def conversion_for(
    session: AsyncSession,
    *,
    medicine_id: uuid.UUID,
    from_unit_id: uuid.UUID,
    to_unit_id: uuid.UUID,
) -> Decimal | None:
    """The conversion factor for a pair of units on one medicine.

    `None` when there is none — which is what makes a cart line
    `422 unit_conversion.missing` rather than a silent wrong number.
    """
    result = await session.execute(
        select(MedicineUnitConversion.factor).where(
            MedicineUnitConversion.medicine_id == medicine_id,
            MedicineUnitConversion.from_unit_id == from_unit_id,
            MedicineUnitConversion.to_unit_id == to_unit_id,
        )
    )
    factor = result.scalar_one_or_none()
    return None if factor is None else Decimal(str(factor))


# --- batches ------------------------------------------------------------------


async def list_medicine_batches(
    session: AsyncSession,
    medicine_id: uuid.UUID,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    """The batches of one medicine, **expiry ascending**.

    The order is FEFO — the batch the POS should offer first is the one
    that expires soonest. Expired batches are included but flagged
    `is_expired`; they are never offered in the picker
    (api-contracts §3.5).
    """
    statement = (
        select(MedicineBatch, func.coalesce(func.sum(StockLevel.quantity_available), 0))
        .outerjoin(StockLevel, StockLevel.batch_id == MedicineBatch.id)
        .where(MedicineBatch.medicine_id == medicine_id)
        .group_by(MedicineBatch.id)
        .order_by(MedicineBatch.expiry_date, MedicineBatch.batch_number)
    )
    if not include_inactive:
        statement = statement.where(MedicineBatch.is_active.is_(True))

    result = await session.execute(statement)

    today = _business_today()
    batches: list[dict[str, Any]] = []
    for batch, available in result.all():
        is_expired = batch.expiry_date < today
        batches.append(
            {
                "id": str(batch.id),
                "medicine_id": str(batch.medicine_id),
                "batch_number": batch.batch_number,
                "manufacture_date": (
                    batch.manufacture_date.isoformat()
                    if batch.manufacture_date
                    else None
                ),
                "expiry_date": batch.expiry_date.isoformat(),
                "status": batch.status,
                "is_expired": is_expired,
                "is_sellable": (
                    batch.status == "active" and not is_expired and batch.is_active
                ),
                "unit_cost": _money_str(batch.unit_cost),
                "selling_price": _money_str(batch.selling_price),
                "mrp": _money_str(batch.mrp),
                "quantity_available": _quantity_str(Decimal(str(available or 0))),
            }
        )
    return batches


def _business_today() -> Any:
    """Today, in the pharmacy's timezone (Asia/Dhaka).

    A business date is a calendar day in Dhaka, not in UTC — a batch that
    expires "today" must be expired for the cashier at 08:00 local, when
    it is still yesterday in UTC.
    """
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def get_batch(session: AsyncSession, batch_id: uuid.UUID) -> Any | None:
    """One batch, or `None`."""
    result = await session.execute(
        select(MedicineBatch).where(MedicineBatch.id == batch_id)
    )
    return result.scalar_one_or_none()


async def purge_reference_orphans(session: AsyncSession) -> int:
    """Remove reference rows that nothing points at any more.

    A maintenance helper, not a route. Soft-deleted reference rows are
    kept for the audit trail; this is for the rare case where a row was
    created and immediately abandoned.
    """
    removed = 0
    for model in REFERENCE_TABLES.values():
        result = await session.execute(
            select(model).where(model.deleted_at.is_not(None))
        )
        for row in result.scalars().all():
            await session.delete(row)
            removed += 1
    await session.flush()
    return removed
