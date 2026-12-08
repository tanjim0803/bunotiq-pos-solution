"""The canonical permission catalogue.

This module is the single source of truth for what a staff member may do. The
`permissions` table is seeded from it, the `RequirePermission` dependency
validates against it, and the seeded `permissions` table is checked
against it by a test (DEC-34).

**A permission key is a dotted, snake_case identifier.** `sales.create`,
`prescriptions.clinical_notes.view`, `audit_logs.view`. The group is the first
dotted segment, so `group_key` is always derivable from `permission_key`.

The catalogue is **70 permissions in 15 groups** (spec §6): 41 that already
existed, 6 for Prescriptions, 14 that were missing entirely,
`sales.batch.override`, added in Phase 4 for DEC-5, the four `sync.*`
keys added in Phase 5 for the offline group, the `audit_logs.verify` key
added in Phase 8 for the hash chain, and `devices.view` and
`settings.view_roles` added in Phase 8's security review so that reading
the terminal list and reading the role catalogue are rights in their own
right rather than a side effect of approving or changing something. The
earlier "8 groups" figure in the docs was arithmetically impossible — the
keys span 15 distinct first segments — and has been corrected.

`notifications.view` was added in Phase 9's Wave 6 for the same reason:
the inbox is **per person**, so reading your own alerts is a right in its
own right rather than a side effect of being allowed to configure what
the shop is told. `notifications.manage` — configuring notifications and
their recipients — stays with the Administrator alone.

Two permissions are deliberately separate:

- `prescriptions.view` — the fact that a prescription exists and what it
  dispenses.
- `prescriptions.clinical_notes.view` — the diagnosis, the notes and the
  patient's age and gender.

A cashier may legitimately need to ring up a prescribed medicine without
reading why the doctor prescribed it (DEC-9). Granting general prescription
access must not imply clinical-note access, so the check is separate at every
call site.

`is_sensitive` marks the permissions whose grant and revoke are audited and
whose use is worth noticing: clinical data, money movement, stock movement
and access control itself.
"""

from dataclasses import dataclass

# The five roles that ship with the system (data-dictionary §4.2). The keys
# are kebab-case identifiers, never display strings — the label lives in the
# frontend message catalogue so that it follows the UI language.
SYSTEM_ROLE_KEYS: tuple[str, ...] = (
    "administrator",
    "pharmacist",
    "cashier",
    "inventory-clerk",
    "manager",
)


@dataclass(frozen=True)
class PermissionSpec:
    """One permission in the catalogue.

    `key` is the contract with the frontend and the database.
    `group_key` is always `key.split(".")[0]` — it is stored so that the
    settings screen can group permissions without parsing every key.
    """

    key: str
    group_key: str
    label: str
    description: str
    is_sensitive: bool = False

    def __post_init__(self) -> None:
        if self.group_key != self.key.split(".")[0]:
            raise ValueError(
                f"Permission {self.key!r} has group_key {self.group_key!r}, "
                f"which is not its first dotted segment."
            )


def _spec(
    key: str,
    label: str,
    description: str,
    *,
    sensitive: bool = False,
) -> PermissionSpec:
    """Build a spec, deriving the group from the key."""
    return PermissionSpec(
        key=key,
        group_key=key.split(".")[0],
        label=label,
        description=description,
        is_sensitive=sensitive,
    )


# --- Inventory (9) -----------------------------------------------------------

_INVENTORY: tuple[PermissionSpec, ...] = (
    _spec(
        "inventory.view_medicines",
        "View Medicines",
        "See the medicine catalogue and its details.",
    ),
    _spec(
        "inventory.add_medicine",
        "Add Medicine",
        "Create a new medicine in the catalogue.",
    ),
    _spec(
        "inventory.edit_medicine",
        "Edit Medicine",
        "Change a medicine's details.",
    ),
    _spec(
        "inventory.delete_medicine",
        "Delete Medicine",
        "Remove a medicine from the catalogue.",
        sensitive=True,
    ),
    _spec(
        "inventory.manage_categories",
        "Manage Categories",
        "Create, rename and deactivate medicine categories.",
    ),
    _spec(
        "inventory.manage_batches",
        "Manage Batches",
        "Create and edit medicine batches and their expiry dates.",
    ),
    _spec(
        "inventory.stock_adjustments",
        "Stock Adjustments",
        "Adjust stock levels outside the normal purchase and sale flow.",
        sensitive=True,
    ),
    _spec(
        "inventory.stock_transfers",
        "Stock Transfers",
        "Move stock between locations.",
        sensitive=True,
    ),
    _spec(
        "inventory.barcode_management",
        "Barcode Management",
        "Attach and remove barcodes from a medicine.",
    ),
)

# --- Sales (10) --------------------------------------------------------------

_SALES: tuple[PermissionSpec, ...] = (
    _spec(
        "sales.access",
        "POS Access",
        "Open the point-of-sale screen and ring up a sale.",
    ),
    _spec("sales.view", "View Sales", "See the sales ledger and sale details."),
    _spec("sales.create", "Create Sales", "Post a sale and take payment."),
    _spec("sales.edit", "Edit Sales", "Amend a posted sale."),
    _spec(
        "sales.process_returns",
        "Process Returns",
        "Process a sale return and refund a customer.",
    ),
    _spec(
        "sales.manage_invoices",
        "Manage Invoices",
        "Reprint and manage sale invoices.",
    ),
    _spec(
        "sales.manage_quotations",
        "Manage Quotations",
        "Create and convert quotations.",
    ),
    _spec(
        "sales.discount.apply",
        "Apply Discount",
        "Apply a discount to a sale, above or below the configured cap.",
        sensitive=True,
    ),
    _spec(
        "sales.batch.override",
        "Override Batch Selection",
        "Sell a batch other than the one FEFO selected, with a written reason.",
        sensitive=True,
    ),
    _spec(
        "sales.void",
        "Void Sale",
        "Void a posted sale.",
        sensitive=True,
    ),
)

# --- Purchases (5) -----------------------------------------------------------

_PURCHASES: tuple[PermissionSpec, ...] = (
    _spec(
        "purchases.view_purchases",
        "View Purchases",
        "See purchase orders, purchases and receipts.",
    ),
    _spec(
        "purchases.create_purchase_orders",
        "Create Purchase Orders",
        "Raise a purchase order for a supplier.",
    ),
    _spec(
        "purchases.approve_orders",
        "Approve Orders",
        "Approve a purchase order before it is placed.",
        sensitive=True,
    ),
    _spec(
        "purchases.manage_suppliers",
        "Manage Suppliers",
        "Create and edit suppliers.",
    ),
    _spec(
        "purchases.process_returns",
        "Process Purchase Returns",
        "Return purchased goods to a supplier.",
    ),
)

# --- Customers (5) -----------------------------------------------------------

_CUSTOMERS: tuple[PermissionSpec, ...] = (
    _spec(
        "customers.view_customers",
        "View Customers",
        "See the customer list and a customer's profile.",
    ),
    _spec(
        "customers.add_customer",
        "Add Customer",
        "Create a customer record.",
    ),
    _spec(
        "customers.edit_customer",
        "Edit Customer",
        "Change a customer's details.",
    ),
    _spec(
        "customers.manage_groups",
        "Manage Groups",
        "Create and edit customer groups and their discounts.",
    ),
    _spec(
        "customers.view_transactions",
        "View Transactions",
        "See a customer's transaction ledger.",
    ),
)

# --- Finance (5) -------------------------------------------------------------

_FINANCE: tuple[PermissionSpec, ...] = (
    _spec(
        "finance.view_payments",
        "View Payments",
        "See the payments taken at the till.",
    ),
    _spec(
        "finance.record_payments",
        "Record Payments",
        "Record a payment against a sale or an account.",
    ),
    _spec(
        "finance.manage_expenses",
        "Manage Expenses",
        "Record and edit expenses.",
        sensitive=True,
    ),
    _spec(
        "finance.cash_register",
        "Cash Register",
        "Open, review and close a cash register session.",
        sensitive=True,
    ),
    _spec(
        "finance.view_transactions",
        "View Transactions",
        "See the financial transaction ledger.",
    ),
)

# --- Reports (7) -------------------------------------------------------------

_REPORTS: tuple[PermissionSpec, ...] = (
    _spec("reports.sales_reports", "Sales Reports", "Run the sales reports."),
    _spec(
        "reports.purchase_reports",
        "Purchase Reports",
        "Run the purchase and supplier reports.",
    ),
    _spec(
        "reports.inventory_reports",
        "Inventory Reports",
        "Run the inventory and stock valuation reports.",
    ),
    _spec(
        "reports.profit_loss",
        "Profit & Loss",
        "Run the profit and loss report.",
    ),
    _spec(
        "reports.tax_reports",
        "Tax Reports",
        "Run the tax summary reports.",
    ),
    _spec(
        "reports.customers.view",
        "Customer Reports",
        "Run the customer and outstanding-balance reports.",
    ),
    _spec(
        "reports.expiry.view",
        "Expiry Reports",
        "Run the near-expiry and expired-stock reports.",
    ),
)

# --- Settings (6) ------------------------------------------------------------

_SETTINGS: tuple[PermissionSpec, ...] = (
    _spec(
        "settings.general_settings",
        "General Settings",
        "Change the pharmacy's general settings.",
    ),
    _spec(
        "settings.manage_staff",
        "Manage Staff",
        "Create, edit, disable staff and assign their roles.",
        sensitive=True,
    ),
    _spec(
        "settings.view_roles",
        "View Roles",
        "Read the roles and the permission catalogue.",
        sensitive=True,
    ),
    _spec(
        "settings.manage_roles",
        "Manage Roles",
        "Create roles and change what each role may do.",
        sensitive=True,
    ),
    _spec(
        "settings.payment_settings",
        "Payment Settings",
        "Change the payment methods and their configuration.",
    ),
    _spec(
        "settings.invoice_settings",
        "Invoice Settings",
        "Change the invoice and receipt settings.",
    ),
)

# --- Prescriptions (6) -------------------------------------------------------

_PRESCRIPTIONS: tuple[PermissionSpec, ...] = (
    _spec(
        "prescriptions.view",
        "View Prescriptions",
        "See that a prescription exists, what it prescribes and whether it "
        "has been dispensed.",
    ),
    _spec(
        "prescriptions.create",
        "Create Prescriptions",
        "Record a new prescription.",
    ),
    _spec(
        "prescriptions.dispense",
        "Dispense Prescriptions",
        "Dispense against a prescription and record what was given.",
    ),
    _spec(
        "prescriptions.clinical_notes.view",
        "View Clinical Notes",
        "Read the clinical notes, the patient's age and gender, and print a "
        "prescription that carries them.",
        sensitive=True,
    ),
    _spec(
        "prescriptions.attach",
        "Attach Documents",
        "Upload a prescription image or document.",
    ),
    _spec(
        "prescriptions.print",
        "Print Prescriptions",
        "Print a prescription.",
    ),
)

# --- Sync (4) ------------------------------------------------------------------
#
# The offline group. `sync.push` and `sync.pull` are what a terminal needs
# to trade while disconnected; `sync.view_conflicts` and
# `sync.resolve_conflicts` are what a **manager** needs, because a conflict
# is never auto-resolved — a human decides (spec §8).

_SYNC: tuple[PermissionSpec, ...] = (
    _spec(
        "sync.push",
        "Push Sync Operations",
        "Submit locally-recorded offline operations to the server.",
    ),
    _spec(
        "sync.pull",
        "Pull Sync Changes",
        "Download catalogue, stock and reference changes for offline use.",
    ),
    _spec(
        "sync.view_conflicts",
        "View Sync Conflicts",
        "Review operations that the server refused and need a human decision.",
        sensitive=True,
    ),
    _spec(
        "sync.resolve_conflicts",
        "Resolve Sync Conflicts",
        "Decide what happens to a refused or conflicting offline operation.",
        sensitive=True,
    ),
)

# --- The remaining groups (6) ------------------------------------------------

_MISC: tuple[PermissionSpec, ...] = (
    _spec("dashboard.view", "View Dashboard", "See the aggregated dashboard."),
    _spec("stock.view", "View Stock", "See stock levels and their movements."),
    _spec(
        "stock.adjust",
        "Adjust Stock",
        "Adjust stock levels and post stock adjustments.",
        sensitive=True,
    ),
    _spec(
        "stock.transfer",
        "Transfer Stock",
        "Move stock between locations.",
        sensitive=True,
    ),
    _spec(
        "stock.count",
        "Stock Count",
        "Run and post a physical stock count.",
        sensitive=True,
    ),
    _spec(
        "devices.view",
        "View Devices",
        "Read the list of registered terminals and their status.",
        sensitive=True,
    ),
    _spec(
        "devices.approve",
        "Approve Devices",
        "Approve a registered terminal and let it operate.",
        sensitive=True,
    ),
    _spec(
        "devices.revoke",
        "Revoke Devices",
        "Revoke a registered terminal.",
        sensitive=True,
    ),
    _spec(
        "audit_logs.view",
        "View Audit Log",
        "Read the audit trail and the security event log.",
        sensitive=True,
    ),
    _spec(
        "audit_logs.verify",
        "Verify Audit Log",
        "Check the audit trail's hash chain for tampering and rebuild it.",
        sensitive=True,
    ),
    _spec(
        "notifications.view",
        "View Notifications",
        "Read your own notifications, and mark them read or dismissed.",
    ),
    _spec(
        "notifications.manage",
        "Manage Notifications",
        "Configure notifications and their recipients.",
    ),
    _spec("help.view", "View Help", "Open the help and documentation pages."),
)

#: Every permission in the catalogue, in group order.
PERMISSION_SPECS: tuple[PermissionSpec, ...] = (
    *_INVENTORY,
    *_SALES,
    *_PURCHASES,
    *_CUSTOMERS,
    *_FINANCE,
    *_REPORTS,
    *_SETTINGS,
    *_PRESCRIPTIONS,
    *_SYNC,
    *_MISC,
)

#: The permission keys, for membership tests.
PERMISSION_KEYS: frozenset[str] = frozenset(spec.key for spec in PERMISSION_SPECS)

#: The 14 permission groups, in catalogue order.
PERMISSION_GROUP_KEYS: tuple[str, ...] = tuple(
    dict.fromkeys(spec.group_key for spec in PERMISSION_SPECS)
)

#: The permission that governs reading clinical notes. Checked separately from
#: `prescriptions.view` everywhere it matters (DEC-9).
CLINICAL_NOTES_PERMISSION = "prescriptions.clinical_notes.view"


def _permissions(*keys: str) -> tuple[str, ...]:
    """A permission set, validated against the catalogue.

    A typo raises at import time rather than becoming a permission that no
    role can hold and no route can require — a silently unreachable
    permission is the failure mode the data dictionary warns about.
    """
    unknown = [key for key in keys if key not in PERMISSION_KEYS]
    if unknown:
        raise ValueError(
            f"Unknown permission key(s): {', '.join(sorted(unknown))}. "
            f"Add them to PERMISSION_SPECS first."
        )
    return keys


# --- The five system roles ---------------------------------------------------

#: The Administrator holds **every** permission. The old default set held 24
#: of 41, which made the "All Access" tag on the Roles page a false
#: statement (spec §6).
ADMINISTRATOR_PERMISSIONS: tuple[str, ...] = _permissions(*sorted(PERMISSION_KEYS))

#: The Pharmacist is the clinical role. They read clinical notes and they
#: dispense (DEC-9).
PHARMACIST_PERMISSIONS: tuple[str, ...] = _permissions(
    "dashboard.view",
    "inventory.view_medicines",
    "inventory.add_medicine",
    "inventory.edit_medicine",
    "inventory.manage_batches",
    "inventory.stock_adjustments",
    "inventory.stock_transfers",
    "stock.view",
    "stock.adjust",
    "stock.transfer",
    "stock.count",
    "sales.access",
    "sales.view",
    "sales.create",
    "sales.process_returns",
    "sales.manage_invoices",
    "sales.manage_quotations",
    "sales.batch.override",
    "purchases.view_purchases",
    "purchases.create_purchase_orders",
    "customers.view_customers",
    "customers.add_customer",
    "customers.edit_customer",
    "customers.view_transactions",
    "finance.view_payments",
    "finance.record_payments",
    "finance.view_transactions",
    "reports.sales_reports",
    "reports.inventory_reports",
    "reports.expiry.view",
    "settings.general_settings",
    "prescriptions.view",
    "prescriptions.create",
    "prescriptions.dispense",
    "prescriptions.clinical_notes.view",
    "prescriptions.attach",
    "prescriptions.print",
    "sync.push",
    "sync.pull",
    "sync.view_conflicts",
    # The inbox is **per person**, so every member who has one needs
    # to be able to read it. Reading your own alerts is not an
    # administrative act — it is part of doing the job.
    "notifications.view",
)

#: The Cashier rings up sales and takes payment. They may see that a
#: prescription exists so that they can sell against it, but **not** the
#: clinical notes, the patient's age or gender (DEC-9).
CASHIER_PERMISSIONS: tuple[str, ...] = _permissions(
    "dashboard.view",
    "sales.access",
    "sales.view",
    "sales.create",
    "sales.process_returns",
    "customers.view_customers",
    "customers.add_customer",
    "finance.view_payments",
    "finance.record_payments",
    "stock.view",
    "prescriptions.view",
    "sync.push",
    "sync.pull",
    "notifications.view",
)

#: The Inventory Clerk looks after the catalogue and the stock.
INVENTORY_CLERK_PERMISSIONS: tuple[str, ...] = _permissions(
    "dashboard.view",
    "inventory.view_medicines",
    "inventory.add_medicine",
    "inventory.edit_medicine",
    "inventory.delete_medicine",
    "inventory.manage_categories",
    "inventory.manage_batches",
    "inventory.stock_adjustments",
    "inventory.stock_transfers",
    "inventory.barcode_management",
    "stock.view",
    "stock.adjust",
    "stock.transfer",
    "stock.count",
    "purchases.view_purchases",
    "purchases.create_purchase_orders",
    "purchases.manage_suppliers",
    "reports.inventory_reports",
    "reports.expiry.view",
    "sync.pull",
    "notifications.view",
)

#: The Manager supervises. They approve purchases, void sales and apply
#: discounts, and they read every report. They do **not** hold
#: `prescriptions.clinical_notes.view` — DEC-9 grants clinical access to the
#: Pharmacist and the Administrator only.
MANAGER_PERMISSIONS: tuple[str, ...] = _permissions(
    "dashboard.view",
    "inventory.view_medicines",
    "inventory.stock_adjustments",
    "stock.view",
    "stock.adjust",
    "stock.transfer",
    "stock.count",
    "sales.view",
    "sales.process_returns",
    "sales.manage_invoices",
    "sales.discount.apply",
    "sales.batch.override",
    "sales.void",
    "purchases.view_purchases",
    "purchases.approve_orders",
    "purchases.manage_suppliers",
    "customers.view_customers",
    "customers.view_transactions",
    "finance.view_payments",
    "finance.view_transactions",
    "reports.sales_reports",
    "reports.purchase_reports",
    "reports.inventory_reports",
    "reports.profit_loss",
    "reports.tax_reports",
    "reports.customers.view",
    "reports.expiry.view",
    "settings.general_settings",
    # The Manager supervises the shop's staff and what they may do.
    # Reading the role and permission catalogue is part of that;
    # changing a role's permissions is not.
    "settings.view_roles",
    "prescriptions.view",
    "sync.push",
    "sync.pull",
    "sync.view_conflicts",
    "sync.resolve_conflicts",
    # The Manager supervises the shop's terminals. Reading which
    # terminals exist and whether they are approved is part of that;
    # approving and revoking them is not — that stays with the
    # Administrator, who owns the access decisions.
    "devices.view",
    # The Manager supervises the shop's records, and verifying the audit
    # chain is part of that. Rebuilding it is a Manager-and-Administrator
    # action because it rewrites the evidence's own hashes.
    "audit_logs.verify",
    # Rebuilding the chain also needs the right to **read** it. A Manager
    # who may rewrite the hashes but not see a single audit row would be
    # able to alter the evidence without being able to inspect it, which
    # is the wrong way round.
    "audit_logs.view",
    # The inbox is per person, so a Manager reads their own alerts like
    # everyone else.
    "notifications.view",
)

#: What each system role may do, keyed by role key.
ROLE_SEEDS: dict[str, tuple[str, ...]] = {
    "administrator": ADMINISTRATOR_PERMISSIONS,
    "pharmacist": PHARMACIST_PERMISSIONS,
    "cashier": CASHIER_PERMISSIONS,
    "inventory-clerk": INVENTORY_CLERK_PERMISSIONS,
    "manager": MANAGER_PERMISSIONS,
}


def is_permission_key(value: str) -> bool:
    """Whether `value` names a permission in the catalogue."""
    return value in PERMISSION_KEYS


def group_of(key: str) -> str:
    """The group a permission key belongs to.

    Raises `ValueError` for an unknown key — a permission that does not exist
    has no group, and a typo must not silently resolve to something.
    """
    if key not in PERMISSION_KEYS:
        raise ValueError(f"Unknown permission key {key!r}.")
    return key.split(".")[0]
