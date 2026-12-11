"""The demo dataset — the shop's people, suppliers, medicines and customers.

Everything here is **fictional but plausible**: a Bangladeshi pharmacy in
Dhaka, real manufacturer names (they are the shipped brand reference
data), real generic names, and prices in BDT at a scale a counter would
actually charge.

The shapes are declarative dataclasses, and the seeder in
`app.demo.seed` turns them into rows. Keeping the data here rather than
inline in the writer keeps the writer about *how* rows are written and
this module about *what* the shop looks like.
"""

from dataclasses import dataclass

# --- the shop ----------------------------------------------------------------


@dataclass(frozen=True)
class PharmacySpec:
    """The identity printed on a receipt."""

    trade_name: str
    address_line1: str
    address_line2: str
    area: str
    city: str
    postal_code: str
    phone: str
    email: str
    license_number: str
    owner_name: str
    receipt_footer: str
    receipt_terms: str


PHARMACY = PharmacySpec(
    trade_name="BunotiQ Pharmacy — Dhanmondi",
    address_line1="House 42, Road 27 (Old), Dhanmondi",
    address_line2="Beside Dhanmondi Lake, Dhanmondi R/A",
    area="Dhanmondi",
    city="Dhaka",
    postal_code="1209",
    phone="+8801711223344",
    email="owner@ybunotiq-pharmacy.com",
    license_number="DGDA-DH-2019-008412",
    owner_name="Yunus Rahman",
    receipt_footer="Thank you — get well soon. Keep this receipt for returns.",
    receipt_terms=(
        "Medicines are not returnable once opened. Prescription medicines "
        "require a valid prescription. Keep all medicines out of reach of "
        "children."
    ),
)


@dataclass(frozen=True)
class BankAccountSpec:
    """One of the shop's own bank accounts."""

    bank_name: str
    account_name: str
    account_number: str
    routing_number: str
    branch: str
    is_default: bool


BANK_ACCOUNTS: tuple[BankAccountSpec, ...] = (
    BankAccountSpec(
        bank_name="BRAC Bank",
        account_name="BunotiQ Pharmacy",
        account_number="1501203456789001",
        routing_number="060261726",
        branch="Dhanmondi Branch",
        is_default=True,
    ),
    BankAccountSpec(
        bank_name="Dutch-Bangla Bank",
        account_name="BunotiQ Pharmacy",
        account_number="1011500098765",
        routing_number="090261726",
        branch="Satmasjid Road Branch",
        is_default=False,
    ),
)


# --- the people --------------------------------------------------------------


@dataclass(frozen=True)
class StaffSpec:
    """One demo staff account."""

    staff_code: str
    full_name: str
    email: str
    username: str
    phone: str
    role_key: str
    language: str = "en"


STAFF: tuple[StaffSpec, ...] = (
    StaffSpec(
        staff_code="PHR-001",
        full_name="Dr. Farhana Akter",
        email="farhana.akter@ybunotiq-pharmacy.com",
        username="farhana",
        phone="+8801812345670",
        role_key="pharmacist",
    ),
    StaffSpec(
        staff_code="MGR-001",
        full_name="Rakibul Hasan",
        email="rakibul.hasan@ybunotiq-pharmacy.com",
        username="rakibul",
        phone="+8801812345671",
        role_key="manager",
    ),
    StaffSpec(
        staff_code="CSH-001",
        full_name="Sumaiya Islam",
        email="sumaiya.islam@ybunotiq-pharmacy.com",
        username="sumaiya",
        phone="+8801812345672",
        role_key="cashier",
    ),
    StaffSpec(
        staff_code="CSH-002",
        full_name="Jahid Hossain",
        email="jahid.hossain@ybunotiq-pharmacy.com",
        username="jahid",
        phone="+8801812345673",
        role_key="cashier",
        language="bn",
    ),
    StaffSpec(
        staff_code="INV-001",
        full_name="Nusrat Jahan",
        email="nusrat.jahan@ybunotiq-pharmacy.com",
        username="nusrat",
        phone="+8801812345674",
        role_key="inventory-clerk",
    ),
)


# --- the suppliers -----------------------------------------------------------


@dataclass(frozen=True)
class SupplierSpec:
    """One supplier, with the terms the shop buys on."""

    supplier_code: str
    name: str
    contact_person: str
    phone: str
    email: str
    address: str
    license_number: str
    payment_terms_days: int
    credit_limit: str


SUPPLIERS: tuple[SupplierSpec, ...] = (
    SupplierSpec(
        supplier_code="SUP-0001",
        name="Square Pharmaceuticals Distribution",
        contact_person="Mahbub Alam",
        phone="+8809612345678",
        email="orders@square-dist.com.bd",
        address="Plot 12, Gulshan Avenue, Dhaka 1212",
        license_number="DGDA-WH-2017-1123",
        payment_terms_days=30,
        credit_limit="500000.00",
    ),
    SupplierSpec(
        supplier_code="SUP-0002",
        name="Renata Distribution Network",
        contact_person="Shamim Reza",
        phone="+8809612345679",
        email="supply@renata-dist.com.bd",
        address="Mirpur DOHS, Dhaka 1216",
        license_number="DGDA-WH-2016-2210",
        payment_terms_days=45,
        credit_limit="400000.00",
    ),
    SupplierSpec(
        supplier_code="SUP-0003",
        name="Beximco Pharma Depot",
        contact_person="Tanvir Ahmed",
        phone="+8809612345680",
        email="depot@beximco-dist.com.bd",
        address="Tongi Industrial Area, Gazipur",
        license_number="DGDA-WH-2015-3390",
        payment_terms_days=30,
        credit_limit="350000.00",
    ),
    SupplierSpec(
        supplier_code="SUP-0004",
        name="Beacon Medicare Supplies",
        contact_person="Nazmul Karim",
        phone="+8809612345681",
        email="sales@beacon-med.com.bd",
        address="Uttara Sector 7, Dhaka 1230",
        license_number="DGDA-WH-2018-4402",
        payment_terms_days=21,
        credit_limit="250000.00",
    ),
    SupplierSpec(
        supplier_code="SUP-0005",
        name="Acme Laboratories Depot",
        contact_person="Rubina Sheikh",
        phone="+8809612345682",
        email="orders@acme-depot.com.bd",
        address="Savar EPZ, Dhaka",
        license_number="DGDA-WH-2014-5510",
        payment_terms_days=30,
        credit_limit="300000.00",
    ),
    SupplierSpec(
        supplier_code="SUP-0006",
        name="Global Pharma Traders",
        contact_person="Arif Mahmud",
        phone="+8809612345683",
        email="info@global-pharma.com.bd",
        address="Motijheel C/A, Dhaka 1000",
        license_number="DGDA-WH-2013-6608",
        payment_terms_days=15,
        credit_limit="200000.00",
    ),
)


# --- the catalogue -----------------------------------------------------------

#: The stock profile of a medicine, and how the seeder lot-ifies it.
#:
#: - ``normal``      — two lots: a deep one far from expiry, a shallow one nearer.
#: - ``near_expiry`` — one lot inside the 90-day window, for the expiry report.
#: - ``low``         — one shallow lot that sits at or below its reorder level.
#: - ``out``         — one batch on the shelf with nothing left in it.
PROFILE_NORMAL = "normal"
PROFILE_NEAR_EXPIRY = "near_expiry"
PROFILE_LOW = "low"
PROFILE_OUT = "out"


@dataclass(frozen=True)
class MedicineSpec:
    """One medicine in the demo catalogue."""

    name: str
    generic: str
    strength: str | None
    form: str
    brand: str
    category: str
    manufacturer: str
    unit: str
    pack_size: str
    cost: str
    price: str
    mrp: str
    reorder: str
    requires_prescription: bool = False
    controlled: bool = False
    profile: str = PROFILE_NORMAL
    #: An extra deep lot, for a medicine that sells in volume.
    extra_lot: bool = False


MEDICINES: tuple[MedicineSpec, ...] = (
    # --- analgesics ----------------------------------------------------------
    MedicineSpec(
        "Napa 500mg Tablet",
        "Paracetamol",
        "500mg",
        "TAB",
        "SQUARE",
        "ANALGESIC",
        "SQUARE",
        "TAB",
        "10",
        "0.45",
        "0.80",
        "1.00",
        "600",
        extra_lot=True,
    ),
    MedicineSpec(
        "Napa Extend 665mg Tablet",
        "Paracetamol",
        "665mg",
        "TAB",
        "SQUARE",
        "ANALGESIC",
        "SQUARE",
        "TAB",
        "10",
        "0.90",
        "1.50",
        "1.80",
        "400",
    ),
    MedicineSpec(
        "Ace 500mg Tablet",
        "Paracetamol",
        "500mg",
        "TAB",
        "SQUARE",
        "ANALGESIC",
        "SQUARE",
        "TAB",
        "10",
        "0.40",
        "0.75",
        "0.90",
        "600",
    ),
    MedicineSpec(
        "Clofenac 50mg Tablet",
        "Diclofenac Sodium",
        "50mg",
        "TAB",
        "SQUARE",
        "ANALGESIC",
        "SQUARE",
        "TAB",
        "10",
        "0.60",
        "1.10",
        "1.30",
        "400",
    ),
    MedicineSpec(
        "Naprosyn 500mg Tablet",
        "Naproxen",
        "500mg",
        "TAB",
        "RENATA",
        "ANALGESIC",
        "RENATA",
        "TAB",
        "10",
        "1.20",
        "2.00",
        "2.40",
        "250",
    ),
    MedicineSpec(
        "Brufen 400mg Tablet",
        "Ibuprofen",
        "400mg",
        "TAB",
        "ACME",
        "ANALGESIC",
        "ACME",
        "TAB",
        "10",
        "0.70",
        "1.20",
        "1.50",
        "400",
    ),
    MedicineSpec(
        "Tramal 50mg Capsule",
        "Tramadol",
        "50mg",
        "CAP",
        "RENATA",
        "ANALGESIC",
        "RENATA",
        "CAP",
        "10",
        "2.00",
        "3.50",
        "4.00",
        "120",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Pethidine 50mg Injection",
        "Pethidine",
        "50mg",
        "INJ",
        "GLOBAL",
        "ANALGESIC",
        "GLOBAL",
        "PCS",
        "1",
        "25.00",
        "40.00",
        "45.00",
        "20",
        requires_prescription=True,
        controlled=True,
        profile=PROFILE_LOW,
    ),
    # --- antibiotics ---------------------------------------------------------
    MedicineSpec(
        "Moxacil 500mg Capsule",
        "Amoxicillin",
        "500mg",
        "CAP",
        "SQUARE",
        "ANTIBIOTIC",
        "SQUARE",
        "CAP",
        "10",
        "2.00",
        "3.00",
        "3.50",
        "400",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Fimoxyl 250mg Capsule",
        "Amoxicillin",
        "250mg",
        "CAP",
        "BEXIMCO",
        "ANTIBIOTIC",
        "BEXIMCO",
        "CAP",
        "10",
        "1.20",
        "2.00",
        "2.30",
        "400",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Ciprocin 500mg Tablet",
        "Ciprofloxacin",
        "500mg",
        "TAB",
        "SQUARE",
        "ANTIBIOTIC",
        "SQUARE",
        "TAB",
        "10",
        "3.00",
        "5.00",
        "5.50",
        "300",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Zimax 500mg Tablet",
        "Azithromycin",
        "500mg",
        "TAB",
        "SQUARE",
        "ANTIBIOTIC",
        "SQUARE",
        "TAB",
        "6",
        "20.00",
        "30.00",
        "34.00",
        "150",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Amodis 400mg Tablet",
        "Metronidazole",
        "400mg",
        "TAB",
        "SQUARE",
        "ANTIBIOTIC",
        "SQUARE",
        "TAB",
        "10",
        "0.80",
        "1.40",
        "1.60",
        "400",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Doxy 100mg Capsule",
        "Doxycycline",
        "100mg",
        "CAP",
        "ACME",
        "ANTIBIOTIC",
        "ACME",
        "CAP",
        "10",
        "1.00",
        "1.80",
        "2.00",
        "400",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Cef-3 1g Injection",
        "Ceftriaxone",
        "1g",
        "INJ",
        "SQUARE",
        "ANTIBIOTIC",
        "SQUARE",
        "PCS",
        "1",
        "60.00",
        "95.00",
        "105.00",
        "60",
        requires_prescription=True,
    ),
    # --- gastrointestinal ----------------------------------------------------
    MedicineSpec(
        "Seclo 20mg Capsule",
        "Omeprazole",
        "20mg",
        "CAP",
        "SQUARE",
        "GASTROINTESTINAL",
        "SQUARE",
        "CAP",
        "10",
        "3.50",
        "5.50",
        "6.00",
        "400",
    ),
    MedicineSpec(
        "Maxpro 20mg Tablet",
        "Esomeprazole",
        "20mg",
        "TAB",
        "RENATA",
        "GASTROINTESTINAL",
        "RENATA",
        "TAB",
        "10",
        "5.00",
        "8.00",
        "9.00",
        "250",
    ),
    MedicineSpec(
        "Motilium 10mg Tablet",
        "Domperidone",
        "10mg",
        "TAB",
        "BEXIMCO",
        "GASTROINTESTINAL",
        "BEXIMCO",
        "TAB",
        "10",
        "1.50",
        "2.50",
        "2.80",
        "250",
    ),
    MedicineSpec(
        "Antacid Plus Suspension 200ml",
        "Antacid",
        "200ml",
        "SUS",
        "ACME",
        "GASTROINTESTINAL",
        "ACME",
        "BTL",
        "1",
        "45.00",
        "65.00",
        "72.00",
        "120",
    ),
    MedicineSpec(
        "Oral Saline Sachet",
        "Oral Rehydration Salts",
        "20.5g",
        "SUS",
        "GLOBAL",
        "GASTROINTESTINAL",
        "GLOBAL",
        "SACH",
        "1",
        "6.00",
        "9.00",
        "10.00",
        "400",
        extra_lot=True,
    ),
    # --- cardiovascular ------------------------------------------------------
    MedicineSpec(
        "Amlopres 5mg Tablet",
        "Amlodipine",
        "5mg",
        "TAB",
        "SQUARE",
        "CARDIOVASCULAR",
        "SQUARE",
        "TAB",
        "10",
        "1.00",
        "1.80",
        "2.00",
        "400",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Concor 5mg Tablet",
        "Bisoprolol",
        "5mg",
        "TAB",
        "RENATA",
        "CARDIOVASCULAR",
        "RENATA",
        "TAB",
        "10",
        "1.50",
        "2.50",
        "2.80",
        "250",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Losar 50mg Tablet",
        "Losartan Potassium",
        "50mg",
        "TAB",
        "SQUARE",
        "CARDIOVASCULAR",
        "SQUARE",
        "TAB",
        "10",
        "2.00",
        "3.00",
        "3.40",
        "300",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Atova 20mg Tablet",
        "Atorvastatin",
        "20mg",
        "TAB",
        "SQUARE",
        "CARDIOVASCULAR",
        "SQUARE",
        "TAB",
        "10",
        "3.00",
        "5.00",
        "5.50",
        "300",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Rosuvas 10mg Tablet",
        "Rosuvastatin",
        "10mg",
        "TAB",
        "RENATA",
        "CARDIOVASCULAR",
        "RENATA",
        "TAB",
        "10",
        "6.00",
        "9.00",
        "10.00",
        "200",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Metocard 50mg Tablet",
        "Metoprolol",
        "50mg",
        "TAB",
        "BEXIMCO",
        "CARDIOVASCULAR",
        "BEXIMCO",
        "TAB",
        "10",
        "2.00",
        "3.00",
        "3.30",
        "250",
        requires_prescription=True,
    ),
    # --- diabetes ------------------------------------------------------------
    MedicineSpec(
        "Comet 500mg Tablet",
        "Metformin",
        "500mg",
        "TAB",
        "SQUARE",
        "DIABETES",
        "SQUARE",
        "TAB",
        "10",
        "1.50",
        "2.50",
        "2.80",
        "400",
        requires_prescription=True,
        extra_lot=True,
    ),
    MedicineSpec(
        "Secrin 80mg Tablet",
        "Gliclazide",
        "80mg",
        "TAB",
        "SQUARE",
        "DIABETES",
        "SQUARE",
        "TAB",
        "10",
        "3.00",
        "5.00",
        "5.50",
        "250",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Amaryl 2mg Tablet",
        "Glimepiride",
        "2mg",
        "TAB",
        "RENATA",
        "DIABETES",
        "RENATA",
        "TAB",
        "10",
        "4.00",
        "6.00",
        "7.00",
        "200",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Insugen 100IU Injection",
        "Human Insulin",
        "100IU/ml",
        "INJ",
        "BEACON",
        "DIABETES",
        "BEACON",
        "PCS",
        "1",
        "250.00",
        "320.00",
        "350.00",
        "40",
        requires_prescription=True,
        profile=PROFILE_LOW,
    ),
    # --- respiratory ---------------------------------------------------------
    MedicineSpec(
        "Fexo 120mg Tablet",
        "Fexofenadine",
        "120mg",
        "TAB",
        "SQUARE",
        "RESPIRATORY",
        "SQUARE",
        "TAB",
        "10",
        "5.00",
        "8.00",
        "9.00",
        "250",
    ),
    MedicineSpec(
        "Alatrol 10mg Tablet",
        "Cetirizine",
        "10mg",
        "TAB",
        "SQUARE",
        "RESPIRATORY",
        "SQUARE",
        "TAB",
        "10",
        "0.80",
        "1.40",
        "1.60",
        "400",
    ),
    MedicineSpec(
        "Deslor 5mg Tablet",
        "Desloratadine",
        "5mg",
        "TAB",
        "RENATA",
        "RESPIRATORY",
        "RENATA",
        "TAB",
        "10",
        "4.00",
        "6.00",
        "7.00",
        "200",
    ),
    MedicineSpec(
        "Ventolin 2mg Tablet",
        "Salbutamol",
        "2mg",
        "TAB",
        "GLOBAL",
        "RESPIRATORY",
        "GLOBAL",
        "TAB",
        "10",
        "1.00",
        "1.80",
        "2.00",
        "250",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Prednisolone 5mg Tablet",
        "Prednisolone",
        "5mg",
        "TAB",
        "ACME",
        "RESPIRATORY",
        "ACME",
        "TAB",
        "10",
        "0.60",
        "1.00",
        "1.20",
        "250",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Deriphyllin 100mg Tablet",
        "Etophylline",
        "100mg",
        "TAB",
        "BEXIMCO",
        "RESPIRATORY",
        "BEXIMCO",
        "TAB",
        "10",
        "1.50",
        "2.30",
        "2.50",
        "200",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Monas 10mg Tablet",
        "Montelukast",
        "10mg",
        "TAB",
        "SQUARE",
        "RESPIRATORY",
        "SQUARE",
        "TAB",
        "10",
        "8.00",
        "11.00",
        "13.00",
        "150",
        requires_prescription=True,
    ),
    # --- dermatology ---------------------------------------------------------
    MedicineSpec(
        "Betnovate-N Cream 15g",
        "Betamethasone + Neomycin",
        "15g",
        "CRM",
        "GLOBAL",
        "DERMATOLOGY",
        "GLOBAL",
        "TUB",
        "1",
        "55.00",
        "80.00",
        "90.00",
        "100",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Miconazole Cream 15g",
        "Miconazole",
        "15g",
        "CRM",
        "ACME",
        "DERMATOLOGY",
        "ACME",
        "TUB",
        "1",
        "40.00",
        "60.00",
        "68.00",
        "100",
    ),
    MedicineSpec(
        "Fusiderm Ointment 10g",
        "Fusidic Acid",
        "10g",
        "OINT",
        "BEACON",
        "DERMATOLOGY",
        "BEACON",
        "TUB",
        "1",
        "90.00",
        "130.00",
        "145.00",
        "80",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Calamine Lotion 100ml",
        "Calamine",
        "100ml",
        "SUS",
        "GLOBAL",
        "DERMATOLOGY",
        "GLOBAL",
        "BTL",
        "1",
        "35.00",
        "55.00",
        "60.00",
        "120",
        profile=PROFILE_NEAR_EXPIRY,
    ),
    # --- neurology -----------------------------------------------------------
    MedicineSpec(
        "Gabapin 300mg Capsule",
        "Gabapentin",
        "300mg",
        "CAP",
        "RENATA",
        "NEUROLOGY",
        "RENATA",
        "CAP",
        "10",
        "5.00",
        "8.00",
        "9.00",
        "150",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Epilim 200mg Tablet",
        "Sodium Valproate",
        "200mg",
        "TAB",
        "BEACON",
        "NEUROLOGY",
        "BEACON",
        "TAB",
        "10",
        "3.00",
        "5.00",
        "5.50",
        "200",
        requires_prescription=True,
    ),
    # --- ophthalmology -------------------------------------------------------
    MedicineSpec(
        "Moxiflox Eye Drops 5ml",
        "Moxifloxacin",
        "5ml",
        "DRP",
        "ACME",
        "OPHTHALMOLOGY",
        "ACME",
        "BTL",
        "1",
        "110.00",
        "150.00",
        "165.00",
        "100",
        requires_prescription=True,
    ),
    MedicineSpec(
        "Timolol Eye Drops 5ml",
        "Timolol",
        "5ml",
        "DRP",
        "GLOBAL",
        "OPHTHALMOLOGY",
        "GLOBAL",
        "BTL",
        "1",
        "90.00",
        "130.00",
        "145.00",
        "80",
        requires_prescription=True,
        profile=PROFILE_NEAR_EXPIRY,
    ),
    # --- vitamins & supplements ---------------------------------------------
    MedicineSpec(
        "Ceevit 250mg Tablet",
        "Vitamin C",
        "250mg",
        "TAB",
        "SQUARE",
        "VITAMINS_SUPPLEMENTS",
        "SQUARE",
        "TAB",
        "10",
        "0.50",
        "0.90",
        "1.00",
        "500",
        extra_lot=True,
    ),
    MedicineSpec(
        "Zinko 20mg Tablet",
        "Zinc Sulphate",
        "20mg",
        "TAB",
        "SQUARE",
        "VITAMINS_SUPPLEMENTS",
        "SQUARE",
        "TAB",
        "10",
        "0.70",
        "1.20",
        "1.40",
        "400",
    ),
    MedicineSpec(
        "Calbo-D Tablet",
        "Calcium + Vitamin D3",
        "500mg",
        "TAB",
        "SQUARE",
        "VITAMINS_SUPPLEMENTS",
        "SQUARE",
        "TAB",
        "10",
        "2.00",
        "3.00",
        "3.40",
        "400",
    ),
    MedicineSpec(
        "Fefol Z Capsule",
        "Iron + Folic Acid + Zinc",
        "150mg",
        "CAP",
        "RENATA",
        "VITAMINS_SUPPLEMENTS",
        "RENATA",
        "CAP",
        "10",
        "2.50",
        "4.00",
        "4.50",
        "300",
    ),
    MedicineSpec(
        "B-50 Forte Capsule",
        "Vitamin B Complex",
        None,
        "CAP",
        "ACME",
        "VITAMINS_SUPPLEMENTS",
        "ACME",
        "CAP",
        "10",
        "1.50",
        "2.50",
        "2.80",
        "250",
    ),
    MedicineSpec(
        "Becosules Capsule",
        "Vitamin B Complex",
        None,
        "CAP",
        "BEXIMCO",
        "VITAMINS_SUPPLEMENTS",
        "BEXIMCO",
        "CAP",
        "10",
        "1.20",
        "2.00",
        "2.30",
        "250",
        profile=PROFILE_OUT,
    ),
    MedicineSpec(
        "Neuro-B Tablet",
        "Vitamin B Complex",
        None,
        "TAB",
        "GLOBAL",
        "VITAMINS_SUPPLEMENTS",
        "GLOBAL",
        "TAB",
        "10",
        "2.00",
        "3.00",
        "3.50",
        "200",
        profile=PROFILE_LOW,
    ),
)


# --- the customers -----------------------------------------------------------


@dataclass(frozen=True)
class CustomerSpec:
    """One demo customer."""

    name: str
    phone: str
    address: str
    group_code: str
    credit_limit: str
    customer_type: str = "customer"


CUSTOMERS: tuple[CustomerSpec, ...] = (
    CustomerSpec(
        "Abdul Karim", "+8801711000001", "Dhanmondi 27, Dhaka", "REGULAR", "5000.00"
    ),
    CustomerSpec(
        "Shirin Sultana", "+8801711000002", "Mohammadpur, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Rezaul Haque", "+8801711000003", "Lalmatia, Dhaka", "SENIOR", "8000.00"
    ),
    CustomerSpec(
        "Nazia Sultana", "+8801711000004", "Jigatola, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Kamrul Islam", "+8801711000005", "Azimpur, Dhaka", "REGULAR", "5000.00"
    ),
    CustomerSpec(
        "Dr. Selina Parvin",
        "+8801711000006",
        "Dhanmondi 9/A, Dhaka",
        "HEALTH_CARE",
        "15000.00",
    ),
    CustomerSpec(
        "Mizanur Rahman", "+8801711000007", "Shyamoli, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Hasina Begum", "+8801711000008", "Hazaribagh, Dhaka", "SENIOR", "3000.00"
    ),
    CustomerSpec(
        "Tofazzal Hossain", "+8801711000009", "Kalabagan, Dhaka", "REGULAR", "5000.00"
    ),
    CustomerSpec(
        "Ayesha Siddika",
        "+8801711000010",
        "Dhanmondi 15, Dhaka",
        "STUDENT",
        "2000.00",
        "patient",
    ),
    CustomerSpec(
        "Rafiqul Islam", "+8801711000011", "New Market, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Salma Khatun", "+8801711000012", "Mohammadpur, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Imran Hossain", "+8801711000013", "Rayer Bazar, Dhaka", "REGULAR", "4000.00"
    ),
    CustomerSpec(
        "Ferdousi Akter", "+8801711000014", "Dhanmondi 32, Dhaka", "GENERAL", "0.00"
    ),
    CustomerSpec(
        "Mokbul Hossain", "+8801711000015", "Zigatola, Dhaka", "SENIOR", "6000.00"
    ),
    CustomerSpec("Shahida Begum", "+8801711000016", "Adabor, Dhaka", "GENERAL", "0.00"),
    CustomerSpec(
        "Anwar Hossain", "+8801711000017", "Dhanmondi 8/A, Dhaka", "REGULAR", "5000.00"
    ),
    CustomerSpec("Rina Das", "+8801711000018", "Mohammadpur, Dhaka", "GENERAL", "0.00"),
    CustomerSpec(
        "Dr. Aminul Islam",
        "+8801711000019",
        "Dhanmondi 2, Dhaka",
        "HEALTH_CARE",
        "20000.00",
    ),
    CustomerSpec(
        "Sohel Rana", "+8801711000020", "Kamrangirchar, Dhaka", "GENERAL", "0.00"
    ),
)


# --- the finance vocabulary --------------------------------------------------


@dataclass(frozen=True)
class ExpenseSpec:
    """A recurring monthly expense the seeder plants each month."""

    category: str
    description: str
    amount: str
    vendor: str
    cash: bool


MONTHLY_EXPENSES: tuple[ExpenseSpec, ...] = (
    ExpenseSpec("rent", "Shop rent — monthly", "45000.00", "Landlord", False),
    ExpenseSpec("salary", "Staff salaries", "120000.00", "Payroll", False),
    ExpenseSpec("utilities", "Electricity bill (DPDC)", "6800.00", "DPDC", True),
    ExpenseSpec("utilities", "Water bill (WASA)", "1200.00", "WASA", True),
    ExpenseSpec("utilities", "Internet and phone", "2500.00", "Link3", False),
    ExpenseSpec("transport", "Delivery and courier", "3200.00", "Pathao", True),
    ExpenseSpec("supplies", "Packaging and bags", "4200.00", "Local supplier", True),
    ExpenseSpec(
        "maintenance", "Air conditioner servicing", "3000.00", "Cool Care", True
    ),
)


@dataclass(frozen=True)
class IncomeSpec:
    """An occasional non-sale income entry."""

    source: str
    description: str
    amount: str


INCOME_ENTRIES: tuple[IncomeSpec, ...] = (
    IncomeSpec("services", "Blood pressure and sugar screening", "3500.00"),
    IncomeSpec("services", "Health check-up camp", "12000.00"),
    IncomeSpec("other", "Scrap packaging sale", "800.00"),
    IncomeSpec("refunds", "Supplier rebate", "5000.00"),
)


#: The prescription vocabulary the demo prescriptions use.
@dataclass(frozen=True)
class PrescriptionSpec:
    """One demo prescription."""

    patient_name: str
    patient_age: int
    patient_gender: str
    doctor_name: str
    hospital: str
    priority: str
    #: The generic names the prescription calls for.
    generics: tuple[str, ...]


PRESCRIPTIONS: tuple[PrescriptionSpec, ...] = (
    PrescriptionSpec(
        "Rahima Begum",
        54,
        "female",
        "Dr. A. K. M. Mohsin",
        "Dhaka Medical College",
        "normal",
        ("Amlodipine", "Losartan Potassium"),
    ),
    PrescriptionSpec(
        "Jashim Uddin",
        61,
        "male",
        "Dr. Selina Parvin",
        "Ibn Sina Hospital",
        "urgent",
        ("Metformin", "Gliclazide"),
    ),
    PrescriptionSpec(
        "Sultana Razia",
        38,
        "female",
        "Dr. Nusrat Jahan",
        "Square Hospital",
        "normal",
        ("Amoxicillin", "Paracetamol"),
    ),
    PrescriptionSpec(
        "Habibur Rahman",
        47,
        "male",
        "Dr. A. K. M. Mohsin",
        "Dhaka Medical College",
        "normal",
        ("Omeprazole", "Domperidone"),
    ),
    PrescriptionSpec(
        "Morium Akter",
        29,
        "female",
        "Dr. Tanvir Ahmed",
        "Popular Diagnostic",
        "normal",
        ("Cetirizine", "Montelukast"),
    ),
    PrescriptionSpec(
        "Abdus Sattar",
        66,
        "male",
        "Dr. Selina Parvin",
        "Ibn Sina Hospital",
        "urgent",
        ("Atorvastatin", "Bisoprolol"),
    ),
    PrescriptionSpec(
        "Feroza Khatun",
        44,
        "female",
        "Dr. Nusrat Jahan",
        "Square Hospital",
        "normal",
        ("Ciprofloxacin", "Metronidazole"),
    ),
    PrescriptionSpec(
        "Shahjahan Ali",
        52,
        "male",
        "Dr. Tanvir Ahmed",
        "Popular Diagnostic",
        "normal",
        ("Gabapentin", "Paracetamol"),
    ),
    PrescriptionSpec(
        "Nasrin Sultana",
        33,
        "female",
        "Dr. A. K. M. Mohsin",
        "Dhaka Medical College",
        "normal",
        ("Azithromycin", "Salbutamol"),
    ),
    PrescriptionSpec(
        "Kamal Hossain",
        58,
        "male",
        "Dr. Selina Parvin",
        "Ibn Sina Hospital",
        "normal",
        ("Metoprolol", "Amlodipine"),
    ),
    PrescriptionSpec(
        "Rokeya Begum",
        71,
        "female",
        "Dr. Tanvir Ahmed",
        "Popular Diagnostic",
        "urgent",
        ("Human Insulin", "Metformin"),
    ),
    PrescriptionSpec(
        "Alamgir Kabir",
        40,
        "male",
        "Dr. Nusrat Jahan",
        "Square Hospital",
        "normal",
        ("Doxycycline", "Omeprazole"),
    ),
)
