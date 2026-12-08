import {
  ArrowLeftRight,
  Barcode,
  Bell,
  Boxes,
  Building2,
  CalendarClock,
  ChartColumnBig,
  CircleDollarSign,
  CircleHelp,
  ClipboardCheck,
  ClipboardList,
  Clock,
  CreditCard,
  FileChartColumn,
  FileOutput,
  FileText,
  Landmark,
  LayoutDashboard,
  Layers,
  MonitorSmartphone,
  Package,
  PackageCheck,
  PieChart,
  Pill,
  RefreshCw,
  RotateCcw,
  ScrollText,
  Settings,
  Shield,
  ShoppingCart,
  Stethoscope,
  Store,
  Tag,
  TrendingDown,
  TrendingUp,
  TriangleAlert,
  Truck,
  User,
  UserCheck,
  UserCog,
  Users,
  Wallet,
  Waypoints,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type NavChild = {
  label: string;
  href: string;
  icon: LucideIcon;
  /**
   * The permission this screen needs.
   *
   * A child with **no** permission is visible to everyone — a screen
   * that needs no special right (the profile, the appearance settings)
   * must not disappear because the permission list forgot it.
   */
  permission?: string;
};

export type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string;
  /** The permission this screen needs. See `NavChild.permission`. */
  permission?: string;
  children?: NavChild[];
};

export const navItems: NavItem[] = [
  { label: "Dashboard", icon: LayoutDashboard, href: "/", permission: "dashboard.view" },
  {
    label: "Inventory",
    icon: Pill,
    children: [
      {
        label: "Medicines",
        href: "/inventory/medicines",
        permission: "inventory.view_medicines",
        icon: Pill,
      },
      {
        label: "Categories",
        href: "/inventory/categories",
        permission: "inventory.manage_categories",
        icon: Tag,
      },
      { label: "Brands", href: "/inventory/brands", permission: "inventory.manage_categories", icon: Store },
      { label: "Units", href: "/inventory/units", permission: "inventory.manage_categories", icon: Waypoints },
      {
        label: "Batches",
        href: "/inventory/batches",
        permission: "inventory.manage_batches",
        icon: Layers,
      },
      {
        label: "Stock Levels",
        href: "/inventory/stock",
        permission: "stock.view",
        icon: Boxes,
      },
      {
        label: "Expiry Management",
        href: "/inventory/expiry",
        permission: "stock.view",
        icon: CalendarClock,
      },
      {
        label: "Stock Adjustments",
        href: "/inventory/adjustments",
        permission: "stock.adjust",
        icon: TriangleAlert,
      },
      {
        label: "Stock Transfers",
        href: "/inventory/transfers",
        permission: "stock.transfer",
        icon: ArrowLeftRight,
      },
      {
        label: "Stock Counts",
        href: "/inventory/counts",
        permission: "stock.count",
        icon: ClipboardCheck,
      },
      {
        label: "Barcode Management",
        href: "/inventory/barcodes",
        permission: "inventory.barcode_management",
        icon: Barcode,
      },
    ],
  },
  {
    label: "Sales",
    icon: ShoppingCart,
    children: [
      {
        label: "Point of Sale",
        href: "/sales/pos",
        permission: "sales.access",
        icon: ShoppingCart,
      },
      {
        label: "All Sales",
        href: "/sales",
        permission: "sales.view",
        icon: CircleDollarSign,
      },
      {
        label: "Sales Returns",
        href: "/sales/returns",
        permission: "sales.process_returns",
        icon: RotateCcw,
      },
      {
        label: "Invoices",
        href: "/sales/invoices",
        permission: "sales.manage_invoices",
        icon: ScrollText,
      },
      {
        label: "Quotations",
        href: "/sales/quotations",
        permission: "sales.manage_quotations",
        icon: FileOutput,
      },
    ],
  },
  {
    label: "Purchases",
    icon: Package,
    children: [
      {
        label: "Purchase Orders",
        href: "/purchases/orders",
        permission: "purchases.view_purchases",
        icon: ClipboardList,
      },
      {
        label: "All Purchases",
        href: "/purchases",
        permission: "purchases.view_purchases",
        icon: Package,
      },
      {
        label: "Purchase Returns",
        href: "/purchases/returns",
        permission: "purchases.process_returns",
        icon: RotateCcw,
      },
      {
        label: "Suppliers",
        href: "/purchases/suppliers",
        permission: "purchases.manage_suppliers",
        icon: Truck,
      },
      {
        label: "Goods Received",
        href: "/purchases/goods-received",
        permission: "purchases.view_purchases",
        icon: PackageCheck,
      },
    ],
  },
  {
    label: "Customers",
    icon: Users,
    children: [
      {
        label: "All Customers",
        href: "/customers",
        permission: "customers.view_customers",
        icon: Users,
      },
      {
        label: "Customer Groups",
        href: "/customers/groups",
        permission: "customers.manage_groups",
        icon: UserCheck,
      },
      {
        label: "Transactions",
        href: "/customers/transactions",
        permission: "customers.view_transactions",
        icon: CreditCard,
      },
    ],
  },
  {
    label: "Prescriptions",
    icon: Stethoscope,
    children: [
      {
        label: "All Prescriptions",
        href: "/prescriptions",
        permission: "prescriptions.view",
        icon: FileText,
      },
      {
        label: "Prescription Details",
        href: "/prescriptions/details",
        permission: "prescriptions.view",
        icon: FileChartColumn,
      },
      {
        label: "Prescription History",
        href: "/prescriptions/history",
        permission: "prescriptions.view",
        icon: Clock,
      },
    ],
  },
  {
    label: "Finance",
    icon: CircleDollarSign,
    children: [
      {
        label: "Payments",
        href: "/finance/payments",
        permission: "finance.view_payments",
        icon: CreditCard,
      },
      {
        label: "Expenses",
        href: "/finance/expenses",
        permission: "finance.manage_expenses",
        icon: TrendingDown,
      },
      {
        label: "Income",
        href: "/finance/income",
        permission: "finance.manage_expenses",
        icon: TrendingUp,
      },
      {
        label: "Cash Register",
        href: "/finance/cash-register",
        permission: "finance.cash_register",
        icon: Wallet,
      },
      {
        label: "Transactions",
        href: "/finance/transactions",
        permission: "finance.view_transactions",
        icon: Landmark,
      },
    ],
  },
  {
    label: "Reports",
    icon: ChartColumnBig,
    children: [
      {
        label: "Sales Reports",
        href: "/reports/sales",
        permission: "reports.sales_reports",
        icon: TrendingUp,
      },
      {
        label: "Purchase Reports",
        href: "/reports/purchases",
        permission: "reports.purchase_reports",
        icon: TrendingDown,
      },
      {
        label: "Inventory Reports",
        href: "/reports/inventory",
        permission: "reports.inventory_reports",
        icon: PieChart,
      },
      {
        label: "Expiry Reports",
        href: "/reports/expiry",
        permission: "reports.expiry.view",
        icon: CalendarClock,
      },
      {
        label: "Profit & Loss",
        href: "/reports/profit-loss",
        permission: "reports.profit_loss",
        icon: ChartColumnBig,
      },
      {
        label: "Tax Reports",
        href: "/reports/tax",
        permission: "reports.tax_reports",
        icon: FileText,
      },
      {
        label: "Customer Reports",
        href: "/reports/customers",
        permission: "reports.customers.view",
        icon: Users,
      },
    ],
  },
  {
    label: "Staff & Access",
    icon: UserCog,
    children: [
      {
        label: "Staff Members",
        href: "/staff",
        permission: "settings.manage_staff",
        icon: Users,
      },
      {
        label: "Roles",
        href: "/staff/roles",
        permission: "settings.view_roles",
        icon: Shield,
      },
      {
        label: "Permissions",
        href: "/staff/permissions",
        permission: "settings.view_roles",
        icon: UserCog,
      },
    ],
  },
  { label: "Notifications", icon: Bell, href: "/notifications", permission: "notifications.manage" },
  {
    label: "Settings",
    icon: Settings,
    children: [
      {
        label: "General",
        href: "/settings",
        permission: "settings.general_settings",
        icon: Settings,
      },
      {
        label: "Pharmacy Profile",
        href: "/settings/pharmacy",
        permission: "settings.general_settings",
        icon: Building2,
      },
      {
        label: "Business",
        href: "/settings/business",
        permission: "settings.general_settings",
        icon: Landmark,
      },
      {
        label: "Tax",
        href: "/settings/tax",
        permission: "settings.general_settings",
        icon: FileText,
      },
      {
        label: "Payment",
        href: "/settings/payment",
        permission: "settings.payment_settings",
        icon: CreditCard,
      },
      {
        label: "Invoice",
        href: "/settings/invoice",
        permission: "settings.invoice_settings",
        icon: ScrollText,
      },
      {
        label: "Notifications",
        href: "/settings/notifications",
        permission: "notifications.manage",
        icon: Bell,
      },
      {
        label: "Security",
        href: "/settings/security",
        permission: "settings.general_settings",
        icon: Shield,
      },
      {
        label: "Devices",
        href: "/settings/devices",
        permission: "devices.view",
        icon: MonitorSmartphone,
      },
      {
        label: "Sync",
        href: "/settings/sync",
        permission: "sync.push",
        icon: RefreshCw,
      },
      {
        label: "Appearance",
        href: "/settings/appearance",
        icon: Settings,
      },
    ],
  },
  { label: "Help & Support", icon: CircleHelp, href: "/support", permission: "help.view" },
  {
    label: "Profile",
    href: "/profile",
    icon: User,
  },
];
