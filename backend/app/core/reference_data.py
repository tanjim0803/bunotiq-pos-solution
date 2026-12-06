"""The canonical reference data that is seeded into the catalogue.

These lists are the **full** sets, not the truncated subsets the frontend
currently ships (api-contracts §3.7): the inventory dropdowns show 6 of the
10 categories, 5 of the 6 brands and 5 of the 8 units. The API must serve
every row, so the seed has to hold every row.

The lists live here rather than inside the migration because the frontend
needs to show the same names, and because a list that is defined twice
drifts. This module is the single definition; the migration imports it.

**Nothing here is business data.** No fake medicines, suppliers, customers
or sales are seeded (database-planning §6) — only the reference vocabulary
a pharmacy needs before it can trade.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CategorySeed:
    """One seeded medicine category."""

    code: str
    name: str
    sort_order: int
    description: str


@dataclass(frozen=True)
class BrandSeed:
    """One seeded brand."""

    code: str
    name: str
    country: str | None = None


@dataclass(frozen=True)
class UnitSeed:
    """One seeded unit of measure."""

    code: str
    name: str
    base_unit: bool
    is_packaging: bool
    sort_order: int


@dataclass(frozen=True)
class MedicineFormSeed:
    """One seeded dosage form."""

    code: str
    name: str
    is_unit_dispensed: bool
    sort_order: int


@dataclass(frozen=True)
class ManufacturerSeed:
    """One seeded manufacturer."""

    code: str
    name: str
    country: str | None = None


#: The ten medicine categories (database-planning §6).
CATEGORY_SEEDS: tuple[CategorySeed, ...] = (
    CategorySeed(
        code="ANALGESIC",
        name="Analgesic",
        sort_order=10,
        description="Pain relief and anti-inflammatory medicines.",
    ),
    CategorySeed(
        code="ANTIBIOTIC",
        name="Antibiotic",
        sort_order=20,
        description="Medicines used to treat bacterial infections.",
    ),
    CategorySeed(
        code="CARDIOVASCULAR",
        name="Cardiovascular",
        sort_order=30,
        description="Heart and blood pressure medications.",
    ),
    CategorySeed(
        code="DIABETES",
        name="Diabetes",
        sort_order=40,
        description="Blood sugar management medications.",
    ),
    CategorySeed(
        code="RESPIRATORY",
        name="Respiratory",
        sort_order=50,
        description="Asthma, allergy and cough preparations.",
    ),
    CategorySeed(
        code="GASTROINTESTINAL",
        name="Gastrointestinal",
        sort_order=60,
        description="Stomach, liver and bowel preparations.",
    ),
    CategorySeed(
        code="DERMATOLOGY",
        name="Dermatology",
        sort_order=70,
        description="Skin, hair and nail preparations.",
    ),
    CategorySeed(
        code="NEUROLOGY",
        name="Neurology",
        sort_order=80,
        description="Nervous system medications.",
    ),
    CategorySeed(
        code="OPHTHALMOLOGY",
        name="Ophthalmology",
        sort_order=90,
        description="Eye preparations.",
    ),
    CategorySeed(
        code="VITAMINS_SUPPLEMENTS",
        name="Vitamins & Supplements",
        sort_order=100,
        description="Vitamins, minerals and dietary supplements.",
    ),
)


#: The six brands (database-planning §6).
BRAND_SEEDS: tuple[BrandSeed, ...] = (
    BrandSeed(code="SQUARE", name="Square Pharmaceuticals", country="Bangladesh"),
    BrandSeed(code="RENATA", name="Renata Limited", country="Bangladesh"),
    BrandSeed(code="BEACON", name="Beacon Pharmaceuticals", country="Bangladesh"),
    BrandSeed(code="BEXIMCO", name="Beximco Pharmaceuticals", country="Bangladesh"),
    BrandSeed(code="ACME", name="Acme Pharmaceuticals", country="Bangladesh"),
    BrandSeed(code="GLOBAL", name="Global Pharmaceuticals", country="Bangladesh"),
)


#: The eight units of measure (database-planning §6).
UNIT_SEEDS: tuple[UnitSeed, ...] = (
    UnitSeed(
        code="PCS", name="Piece", base_unit=True, is_packaging=False, sort_order=10
    ),
    UnitSeed(
        code="TAB", name="Tablet", base_unit=True, is_packaging=False, sort_order=20
    ),
    UnitSeed(
        code="CAP", name="Capsule", base_unit=True, is_packaging=False, sort_order=30
    ),
    UnitSeed(
        code="BTL", name="Bottle", base_unit=False, is_packaging=True, sort_order=40
    ),
    UnitSeed(
        code="STR", name="Strip", base_unit=False, is_packaging=True, sort_order=50
    ),
    UnitSeed(code="BOX", name="Box", base_unit=False, is_packaging=True, sort_order=60),
    UnitSeed(
        code="TUB", name="Tube", base_unit=False, is_packaging=True, sort_order=70
    ),
    UnitSeed(
        code="SACH", name="Sachet", base_unit=False, is_packaging=True, sort_order=80
    ),
)


#: The eight dosage forms (database-planning §6).
MEDICINE_FORM_SEEDS: tuple[MedicineFormSeed, ...] = (
    MedicineFormSeed(code="CAP", name="Capsule", is_unit_dispensed=True, sort_order=10),
    MedicineFormSeed(code="TAB", name="Tablet", is_unit_dispensed=True, sort_order=20),
    MedicineFormSeed(code="SYR", name="Syrup", is_unit_dispensed=False, sort_order=30),
    MedicineFormSeed(
        code="SUS", name="Suspension", is_unit_dispensed=False, sort_order=40
    ),
    MedicineFormSeed(
        code="INJ", name="Injection", is_unit_dispensed=True, sort_order=50
    ),
    MedicineFormSeed(
        code="OINT", name="Ointment", is_unit_dispensed=False, sort_order=60
    ),
    MedicineFormSeed(code="CRM", name="Cream", is_unit_dispensed=False, sort_order=70),
    MedicineFormSeed(code="DRP", name="Drops", is_unit_dispensed=True, sort_order=80),
)


#: The manufacturers (database-planning §6).
MANUFACTURER_SEEDS: tuple[ManufacturerSeed, ...] = (
    ManufacturerSeed(
        code="SQUARE", name="Square Pharmaceuticals Ltd.", country="Bangladesh"
    ),
    ManufacturerSeed(code="RENATA", name="Renata Limited", country="Bangladesh"),
    ManufacturerSeed(
        code="BEACON", name="Beacon Pharmaceuticals Ltd.", country="Bangladesh"
    ),
    ManufacturerSeed(
        code="BEXIMCO", name="Beximco Pharmaceuticals Ltd.", country="Bangladesh"
    ),
    ManufacturerSeed(
        code="ACME", name="Acme Pharmaceuticals Ltd.", country="Bangladesh"
    ),
    ManufacturerSeed(
        code="GLOBAL", name="Global Pharmaceuticals Ltd.", country="Bangladesh"
    ),
    ManufacturerSeed(code="GENERIC", name="Generic Manufacturer", country="Bangladesh"),
)
