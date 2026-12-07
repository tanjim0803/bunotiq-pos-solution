"""The mapping from the older contract permission names to the canonical 69.

The api-contracts document was written before the catalogue settled. It
named permissions in a camelCase style that the catalogue does not use.
This table maps those names onto the canonical dotted snake_case keys, so
the document can be brought into line without losing the earlier names'
meaning.

The mapping is one-way: the canonical key is the real one.
"""

from app.core.permissions import PERMISSION_KEYS

#: The contract name → the canonical key.
CONTRACT_ALIASES: dict[str, str] = {
    # Staff.
    "staff.view": "settings.manage_staff",
    "staff.create": "settings.manage_staff",
    "staff.edit": "settings.manage_staff",
    "staff.disable": "settings.manage_staff",
    "staff.resetPassword": "settings.manage_staff",
    "staff.reset_password": "settings.manage_staff",
    "staff.manageRoles": "settings.manage_staff",
    "staff.manage_roles": "settings.manage_staff",
    # Roles. Reading the catalogue and changing it are separate rights:
    # `roles.view` is the right to see the catalogue, `roles.create` and
    # the rest are the right to change what a role may do.
    "roles.view": "settings.view_roles",
    "roles.create": "settings.manage_roles",
    "roles.edit": "settings.manage_roles",
    "roles.delete": "settings.manage_roles",
    "roles.grantPermission": "settings.manage_roles",
    # Inventory — medicines.
    "inventory.viewMedicines": "inventory.view_medicines",
    "inventory.createMedicine": "inventory.add_medicine",
    "inventory.editMedicine": "inventory.edit_medicine",
    "inventory.deleteMedicine": "inventory.delete_medicine",
    # Inventory — the reference tables fall under the category manager.
    "inventory.viewCategories": "inventory.manage_categories",
    "inventory.createCategory": "inventory.manage_categories",
    "inventory.editCategory": "inventory.manage_categories",
    "inventory.deleteCategory": "inventory.manage_categories",
    "inventory.viewBrands": "inventory.manage_categories",
    "inventory.createBrand": "inventory.manage_categories",
    "inventory.editBrand": "inventory.manage_categories",
    "inventory.deleteBrand": "inventory.manage_categories",
    "inventory.viewUnits": "inventory.manage_categories",
    "inventory.createUnit": "inventory.manage_categories",
    "inventory.editUnit": "inventory.manage_categories",
    "inventory.deleteUnit": "inventory.manage_categories",
    "inventory.viewForms": "inventory.manage_categories",
    "inventory.createForm": "inventory.manage_categories",
    "inventory.viewManufacturers": "inventory.manage_categories",
    "inventory.createManufacturer": "inventory.manage_categories",
    # Inventory — batches, stock, barcodes.
    "inventory.viewBatches": "inventory.manage_batches",
    "inventory.stockAdjustments": "inventory.stock_adjustments",
    "inventory.stockTransfers": "inventory.stock_transfers",
    "inventory.viewBarcodes": "inventory.barcode_management",
    # Purchases.
    "purchases.viewPurchases": "purchases.view_purchases",
    "purchases.createPurchases": "purchases.create_purchase_orders",
    "purchases.editPurchases": "purchases.create_purchase_orders",
    "purchases.viewPurchaseOrders": "purchases.view_purchases",
    "purchases.createPurchaseOrders": "purchases.create_purchase_orders",
    "purchases.editPurchaseOrders": "purchases.create_purchase_orders",
    "purchases.approveOrders": "purchases.approve_orders",
    "purchases.viewSuppliers": "purchases.manage_suppliers",
    "purchases.createSupplier": "purchases.manage_suppliers",
    "purchases.editSupplier": "purchases.manage_suppliers",
    "purchases.processReturns": "purchases.process_returns",
    "purchases.viewReturns": "purchases.process_returns",
    "purchases.viewGoodsReceipts": "purchases.view_purchases",
    "purchases.createGoodsReceipts": "purchases.create_purchase_orders",
    # Sales.
    "sales.editSales": "sales.edit",
    "sales.createPayment": "finance.record_payments",
    "sales.createReturn": "sales.process_returns",
    "sales.manageQuotations": "sales.manage_quotations",
    "sales.manageInvoices": "sales.manage_invoices",
    # Customers.
    "customers.view": "customers.view_customers",
    "customers.create": "customers.add_customer",
    "customers.edit": "customers.edit_customer",
    "customers.viewGroups": "customers.manage_groups",
    "customers.manageGroups": "customers.manage_groups",
    "customers.viewTransactions": "customers.view_transactions",
    # Finance.
    "finance.viewExpenses": "finance.manage_expenses",
    "finance.manageExpenses": "finance.manage_expenses",
    "finance.viewIncome": "finance.view_transactions",
    "finance.manageIncome": "finance.view_transactions",
    "finance.viewTransactions": "finance.view_transactions",
    "finance.cashRegister": "finance.cash_register",
    # Reports.
    "reports.viewSales": "reports.sales_reports",
    "reports.viewPurchases": "reports.purchase_reports",
    "reports.viewInventory": "reports.inventory_reports",
    "reports.viewProfitLoss": "reports.profit_loss",
    "reports.viewTaxReports": "reports.tax_reports",
    "reports.taxReports": "reports.tax_reports",
    "reports.viewCustomers": "reports.customers.view",
    "reports.viewExpiry": "reports.expiry.view",
    # Settings.
    "settings.editPharmacyProfile": "settings.general_settings",
    "settings.editBusinessSettings": "settings.general_settings",
    "settings.editTaxRules": "settings.general_settings",
    "settings.editSecuritySettings": "settings.general_settings",
    "settings.editNotificationSettings": "settings.general_settings",
    "settings.editPaymentMethods": "settings.payment_settings",
    "settings.viewPaymentMethods": "settings.payment_settings",
    "settings.editInvoiceSettings": "settings.invoice_settings",
    "settings.manageDevices": "devices.approve",
    "settings.viewDevices": "devices.view",
}


def canonical_key(contract_name: str) -> str:
    """The canonical key for a contract name.

    A name that is already canonical is returned unchanged, so the
    mapping can be applied to a document that mixes both styles.
    """
    if contract_name in PERMISSION_KEYS:
        return contract_name
    return CONTRACT_ALIASES.get(contract_name, contract_name)
