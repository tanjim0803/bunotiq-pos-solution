"""Catalogue request and response bodies.

Two conventions run through this module:

- **Money and quantities are strings.** `12.50` is not `12.5`, and a
  float would round the value the customer pays or the quantity the
  shelf holds. `NUMERIC` travels as a string end to end.
- **`generic_name` and `form` never share a field.** `generic_name` is the
  INN name; `form` is the dosage form. They are different things
  (F-29).
"""

import uuid
from decimal import Decimal

from pydantic import BaseModel, Field

# --- the small reference objects ----------------------------------------------


class ReferenceRef(BaseModel):
    """A reference row as it appears inside another payload."""

    id: uuid.UUID
    code: str | None = None
    name: str


class CategorySummary(BaseModel):
    """One medicine category."""

    id: uuid.UUID
    code: str
    name: str
    parent_id: uuid.UUID | None = None
    sort_order: int
    description: str | None = None
    is_active: bool
    created_at: str
    updated_at: str


class BrandSummary(BaseModel):
    """One brand."""

    id: uuid.UUID
    code: str
    name: str
    country: str | None = None
    is_active: bool
    created_at: str
    updated_at: str


class UnitSummary(BaseModel):
    """One unit of measure."""

    id: uuid.UUID
    code: str
    name: str
    base_unit: bool
    is_packaging: bool
    sort_order: int
    is_active: bool
    created_at: str
    updated_at: str


class MedicineFormSummary(BaseModel):
    """One dosage form."""

    id: uuid.UUID
    code: str
    name: str
    is_unit_dispensed: bool
    sort_order: int
    is_active: bool
    created_at: str
    updated_at: str


class ManufacturerSummary(BaseModel):
    """One manufacturer."""

    id: uuid.UUID
    code: str
    name: str
    country: str | None = None
    is_active: bool
    created_at: str
    updated_at: str


# --- the reference-data request bodies ----------------------------------------


class CategoryCreate(BaseModel):
    """The body for creating a category."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    parent_id: uuid.UUID | None = None
    sort_order: int = 0
    description: str | None = Field(default=None, max_length=2000)


class CategoryUpdate(BaseModel):
    """The body for editing a category."""

    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    parent_id: uuid.UUID | None = None
    sort_order: int | None = None
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class BrandCreate(BaseModel):
    """The body for creating a brand."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    country: str | None = Field(default=None, max_length=80)


class BrandUpdate(BaseModel):
    """The body for editing a brand."""

    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    country: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None


class UnitCreate(BaseModel):
    """The body for creating a unit."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=80)
    base_unit: bool = False
    is_packaging: bool = False
    sort_order: int = 0


class UnitUpdate(BaseModel):
    """The body for editing a unit."""

    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=80)
    base_unit: bool | None = None
    is_packaging: bool | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class MedicineFormCreate(BaseModel):
    """The body for creating a dosage form."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=80)
    is_unit_dispensed: bool = True
    sort_order: int = 0


class MedicineFormUpdate(BaseModel):
    """The body for editing a dosage form."""

    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=80)
    is_unit_dispensed: bool | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class ManufacturerCreate(BaseModel):
    """The body for creating a manufacturer."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=200)
    country: str | None = Field(default=None, max_length=80)


class ManufacturerUpdate(BaseModel):
    """The body for editing a manufacturer."""

    code: str | None = Field(default=None, min_length=1, max_length=30)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    country: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None


# --- medicines ----------------------------------------------------------------


class MedicineSummary(BaseModel):
    """A medicine as the list shows it.

    `generic_name` is the **INN name** and `form` is the **dosage form**.
    The two never share a field (F-29).
    """

    id: uuid.UUID
    medicine_code: str
    name: str
    generic_name: str | None
    strength: str | None
    form: ReferenceRef | None
    brand: ReferenceRef | None
    category: ReferenceRef | None
    base_unit: ReferenceRef | None
    sale_unit: ReferenceRef | None
    pack_size: str
    requires_prescription: bool
    is_controlled: bool
    is_narcotic: bool
    default_selling_price: str
    default_mrp: str
    reorder_level: str
    is_active: bool
    #: The total available across every location and batch. Present on the
    #: list, because the stock filter needs it.
    total_available: str | None = None


class MedicineDetail(MedicineSummary):
    """A medicine in full.

    Carries the fields the list omits — `default_purchase_price`,
    `tax_rule_id` and the timestamps (api-contracts §3.2).
    """

    manufacturer: ReferenceRef | None = None
    default_purchase_price: str
    tax_rule_id: uuid.UUID | None = None
    created_by: uuid.UUID | None = None
    created_at: str
    updated_at: str


class MedicineCreate(BaseModel):
    """The body for creating a medicine.

    There is **no** `medicine_code` field: the code is minted server-side
    from `number_sequences` (`MED-{NNNN}`) — the client never sends one
    (api-contracts §3.3).
    """

    name: str = Field(min_length=1, max_length=250)
    generic_name: str | None = Field(default=None, max_length=250)
    strength: str | None = Field(default=None, max_length=60)
    form_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    manufacturer_id: uuid.UUID | None = None
    base_unit_id: uuid.UUID
    sale_unit_id: uuid.UUID
    pack_size: Decimal = Field(default=Decimal("1"), gt=0)
    requires_prescription: bool = False
    is_controlled: bool = False
    is_narcotic: bool = False
    reorder_level: Decimal = Field(default=Decimal("0"), ge=0)
    default_purchase_price: Decimal = Field(default=Decimal("0"), ge=0)
    default_selling_price: Decimal = Field(default=Decimal("0"), ge=0)
    default_mrp: Decimal = Field(default=Decimal("0"), ge=0)
    tax_rule_id: uuid.UUID | None = None


class MedicineUpdate(BaseModel):
    """The body for editing a medicine.

    The **code is not editable**: it is the identifier the frontend, the
    barcode labels and the stock ledger refer to.
    """

    name: str | None = Field(default=None, min_length=1, max_length=250)
    generic_name: str | None = Field(default=None, max_length=250)
    strength: str | None = Field(default=None, max_length=60)
    form_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    manufacturer_id: uuid.UUID | None = None
    base_unit_id: uuid.UUID | None = None
    sale_unit_id: uuid.UUID | None = None
    pack_size: Decimal | None = Field(default=None, gt=0)
    requires_prescription: bool | None = None
    is_controlled: bool | None = None
    is_narcotic: bool | None = None
    reorder_level: Decimal | None = Field(default=None, ge=0)
    default_purchase_price: Decimal | None = Field(default=None, ge=0)
    default_selling_price: Decimal | None = Field(default=None, ge=0)
    default_mrp: Decimal | None = Field(default=None, ge=0)
    tax_rule_id: uuid.UUID | None = None
    is_active: bool | None = None


# --- barcodes -----------------------------------------------------------------


class BarcodeSummary(BaseModel):
    """One barcode, with the medicine it belongs to."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_code: str
    medicine_name: str
    barcode: str
    barcode_type: str
    is_primary: bool
    is_active: bool


class BarcodeCreate(BaseModel):
    """The body for attaching a barcode to a medicine."""

    barcode: str = Field(min_length=1, max_length=100)
    barcode_type: str = Field(default="ean13")
    is_primary: bool = False


class BarcodeLookup(BaseModel):
    """The answer to an exact barcode lookup.

    The endpoint the POS scanner uses. One barcode resolves to one
    medicine, because a barcode is unique server-wide
    (api-contracts §3.6).
    """

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_code: str
    name: str
    generic_name: str | None
    strength: str | None
    barcode: str
    barcode_type: str
    is_primary: bool


# --- unit conversions ---------------------------------------------------------


class UnitConversionSummary(BaseModel):
    """One conversion, per medicine."""

    id: uuid.UUID
    medicine_id: uuid.UUID
    from_unit: ReferenceRef | None
    to_unit: ReferenceRef | None
    factor: str
    is_purchase_unit: bool
    is_sale_unit: bool


class UnitConversionCreate(BaseModel):
    """The body for defining a conversion."""

    from_unit_id: uuid.UUID
    to_unit_id: uuid.UUID
    factor: Decimal = Field(gt=0)
    is_purchase_unit: bool = False
    is_sale_unit: bool = False


# --- batches ------------------------------------------------------------------


class BatchSummary(BaseModel):
    """One batch of a medicine.

    `is_expired` is **computed** from the expiry date, never stored. The
    `status` column carries only the manually-set states — `recalled` and
    `quarantined` — plus `expired` as a cached marker.
    """

    id: uuid.UUID
    medicine_id: uuid.UUID
    batch_number: str
    manufacture_date: str | None
    expiry_date: str
    status: str
    is_expired: bool
    #: Whether the POS may offer this batch. Only `active`, unexpired
    #: batches are sellable.
    is_sellable: bool
    unit_cost: str
    selling_price: str
    mrp: str
    quantity_available: str
