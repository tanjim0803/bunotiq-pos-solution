import {
  ChartColumnBig,
  CircleDollarSign,
  Package,
  Pill,
  Settings,
  ShoppingCart,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type Permission = {
  id: string;
  label: string;
};

export type PermissionGroup = {
  id: string;
  label: string;
  icon: LucideIcon;
  permissions: Permission[];
};

export type PermissionRole = {
  id: string;
  label: string;
};

export const permissionRoles: PermissionRole[] = [
  { id: "administrator", label: "Administrator" },
  { id: "pharmacist", label: "Pharmacist" },
  { id: "cashier", label: "Cashier" },
  { id: "inventory-clerk", label: "Inventory Clerk" },
  { id: "manager", label: "Manager" },
];

export const permissionGroups: PermissionGroup[] = [
  {
    id: "inventory",
    label: "Inventory",
    icon: Pill,
    permissions: [
      { id: "inventory.viewMedicines", label: "View Medicines" },
      { id: "inventory.addMedicine", label: "Add medicine" },
      { id: "inventory.editMedicine", label: "Edit Medicine" },
      { id: "inventory.deleteMedicine", label: "Delete Medicine" },
      { id: "inventory.manageCategories", label: "Manage Categories" },
      { id: "inventory.manageBatches", label: "Manage Batches" },
      { id: "inventory.stockAdjustments", label: "Stock Adjustments" },
      { id: "inventory.stockTransfers", label: "Stock Transfers" },
      { id: "inventory.barcodeManagement", label: "Barcode Management" },
    ],
  },
  {
    id: "sales",
    label: "Sales",
    icon: ShoppingCart,
    permissions: [
      { id: "sales.posAccess", label: "POS Access" },
      { id: "sales.viewSales", label: "View Sales" },
      { id: "sales.createSales", label: "Create Sales" },
      { id: "sales.editSales", label: "Edit Sales" },
      { id: "sales.processReturns", label: "Process Returns" },
      { id: "sales.manageInvoices", label: "Manage Invoices" },
      { id: "sales.manageQuotations", label: "Manage Quotations" },
    ],
  },
  {
    id: "purchases",
    label: "Purchases",
    icon: Package,
    permissions: [
      { id: "purchases.viewPurchases", label: "View Purchases" },
      { id: "purchases.createPurchaseOrders", label: "Create Purchase Orders" },
      { id: "purchases.approveOrders", label: "Approve Orders" },
      { id: "purchases.manageSuppliers", label: "Manage Suppliers" },
      { id: "purchases.processReturns", label: "Process Returns" },
    ],
  },
  {
    id: "customers",
    label: "Customers",
    icon: Users,
    permissions: [
      { id: "customers.viewCustomers", label: "View Customers" },
      { id: "customers.addCustomer", label: "Add customer" },
      { id: "customers.editCustomer", label: "Edit Customer" },
      { id: "customers.manageGroups", label: "Manage Groups" },
      { id: "customers.viewTransactions", label: "View Transactions" },
    ],
  },
  {
    id: "finance",
    label: "Finance",
    icon: CircleDollarSign,
    permissions: [
      { id: "finance.viewPayments", label: "View Payments" },
      { id: "finance.recordPayments", label: "Record Payments" },
      { id: "finance.manageExpenses", label: "Manage Expenses" },
      { id: "finance.cashRegister", label: "Cash Register" },
      { id: "finance.viewTransactions", label: "View Transactions" },
    ],
  },
  {
    id: "reports",
    label: "Reports",
    icon: ChartColumnBig,
    permissions: [
      { id: "reports.salesReports", label: "Sales Reports" },
      { id: "reports.purchaseReports", label: "Purchase Reports" },
      { id: "reports.inventoryReports", label: "Inventory Reports" },
      { id: "reports.profitLoss", label: "Profit & Loss" },
      { id: "reports.taxReports", label: "Tax Reports" },
    ],
  },
  {
    id: "settings",
    label: "Settings",
    icon: Settings,
    permissions: [
      { id: "settings.generalSettings", label: "General Settings" },
      { id: "settings.manageStaff", label: "Manage Staff" },
      { id: "settings.manageRoles", label: "Manage Roles" },
      { id: "settings.paymentSettings", label: "Payment Settings" },
      { id: "settings.invoiceSettings", label: "Invoice Settings" },
    ],
  },
];

export const rolePermissionDefaults: Record<string, string[]> = {
  administrator: [
    "inventory.viewMedicines",
    "inventory.addMedicine",
    "inventory.editMedicine",
    "inventory.manageCategories",
    "inventory.manageBatches",
    "inventory.stockAdjustments",
    "inventory.barcodeManagement",
    "sales.posAccess",
    "sales.viewSales",
    "sales.createSales",
    "sales.processReturns",
    "sales.manageInvoices",
    "purchases.viewPurchases",
    "purchases.manageSuppliers",
    "customers.viewCustomers",
    "customers.addCustomer",
    "customers.editCustomer",
    "customers.viewTransactions",
    "finance.viewPayments",
    "finance.recordPayments",
    "finance.viewTransactions",
    "reports.salesReports",
    "reports.purchaseReports",
    "reports.inventoryReports",
  ],
  pharmacist: [
    "inventory.viewMedicines",
    "inventory.addMedicine",
    "inventory.editMedicine",
    "inventory.manageBatches",
    "inventory.stockAdjustments",
    "sales.posAccess",
    "sales.viewSales",
    "sales.createSales",
    "sales.processReturns",
    "customers.viewCustomers",
    "customers.addCustomer",
    "customers.viewTransactions",
    "finance.viewPayments",
    "finance.recordPayments",
    "reports.salesReports",
    "reports.inventoryReports",
  ],
  cashier: [
    "sales.posAccess",
    "sales.viewSales",
    "sales.createSales",
    "customers.viewCustomers",
    "customers.addCustomer",
    "finance.viewPayments",
    "finance.recordPayments",
  ],
  "inventory-clerk": [
    "inventory.viewMedicines",
    "inventory.addMedicine",
    "inventory.editMedicine",
    "inventory.manageCategories",
    "inventory.manageBatches",
    "inventory.stockAdjustments",
    "inventory.stockTransfers",
    "inventory.barcodeManagement",
    "purchases.viewPurchases",
    "purchases.createPurchaseOrders",
    "purchases.manageSuppliers",
    "reports.inventoryReports",
  ],
  manager: [
    "inventory.viewMedicines",
    "inventory.stockAdjustments",
    "sales.viewSales",
    "sales.processReturns",
    "sales.manageInvoices",
    "purchases.viewPurchases",
    "purchases.approveOrders",
    "purchases.manageSuppliers",
    "customers.viewCustomers",
    "customers.viewTransactions",
    "finance.viewPayments",
    "finance.viewTransactions",
    "reports.salesReports",
    "reports.purchaseReports",
    "reports.inventoryReports",
    "reports.profitLoss",
    "reports.taxReports",
  ],
};
