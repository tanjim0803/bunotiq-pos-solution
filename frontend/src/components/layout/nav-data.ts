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
};

export type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string;
  children?: NavChild[];
};

export const navItems: NavItem[] = [
  { label: "Dashboard", icon: LayoutDashboard, href: "/" },
  {
    label: "Inventory",
    icon: Pill,
    children: [
      {
        label: "Medicines",
        href: "/inventory/medicines",
        icon: Pill,
      },
      {
        label: "Categories",
        href: "/inventory/categories",
        icon: Tag,
      },
      { label: "Brands", href: "/inventory/brands", icon: Store },
      { label: "Units", href: "/inventory/units", icon: Waypoints },
      {
        label: "Batches",
        href: "/inventory/batches",
        icon: Layers,
      },
      {
        label: "Stock Levels",
        href: "/inventory/stock",
        icon: Boxes,
      },
      {
        label: "Expiry Management",
        href: "/inventory/expiry",
        icon: CalendarClock,
      },
      {
        label: "Stock Adjustments",
        href: "/inventory/adjustments",
        icon: TriangleAlert,
      },
      {
        label: "Stock Transfers",
        href: "/inventory/transfers",
        icon: ArrowLeftRight,
      },
      {
        label: "Barcode Management",
        href: "/inventory/barcodes",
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
        icon: ShoppingCart,
      },
      {
        label: "All Sales",
        href: "/sales",
        icon: CircleDollarSign,
      },
      {
        label: "Sales Returns",
        href: "/sales/returns",
        icon: RotateCcw,
      },
      {
        label: "Invoices",
        href: "/sales/invoices",
        icon: ScrollText,
      },
      {
        label: "Quotations",
        href: "/sales/quotations",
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
        icon: ClipboardList,
      },
      {
        label: "All Purchases",
        href: "/purchases",
        icon: Package,
      },
      {
        label: "Purchase Returns",
        href: "/purchases/returns",
        icon: RotateCcw,
      },
      {
        label: "Suppliers",
        href: "/purchases/suppliers",
        icon: Truck,
      },
      {
        label: "Goods Received",
        href: "/purchases/goods-received",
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
        icon: Users,
      },
      {
        label: "Customer Groups",
        href: "/customers/groups",
        icon: UserCheck,
      },
      {
        label: "Transactions",
        href: "/customers/transactions",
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
        icon: FileText,
      },
      {
        label: "Prescription Details",
        href: "/prescriptions/details",
        icon: FileChartColumn,
      },
      {
        label: "Prescription History",
        href: "/prescriptions/history",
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
        icon: CreditCard,
      },
      {
        label: "Expenses",
        href: "/finance/expenses",
        icon: TrendingDown,
      },
      {
        label: "Income",
        href: "/finance/income",
        icon: TrendingUp,
      },
      {
        label: "Cash Register",
        href: "/finance/cash-register",
        icon: Wallet,
      },
      {
        label: "Transactions",
        href: "/finance/transactions",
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
        icon: TrendingUp,
      },
      {
        label: "Purchase Reports",
        href: "/reports/purchases",
        icon: TrendingDown,
      },
      {
        label: "Inventory Reports",
        href: "/reports/inventory",
        icon: PieChart,
      },
      {
        label: "Expiry Reports",
        href: "/reports/expiry",
        icon: CalendarClock,
      },
      {
        label: "Profit & Loss",
        href: "/reports/profit-loss",
        icon: ChartColumnBig,
      },
      {
        label: "Tax Reports",
        href: "/reports/tax",
        icon: FileText,
      },
      {
        label: "Customer Reports",
        href: "/reports/customers",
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
        icon: Users,
      },
      {
        label: "Roles",
        href: "/staff/roles",
        icon: Shield,
      },
      {
        label: "Permissions",
        href: "/staff/permissions",
        icon: UserCog,
      },
    ],
  },
  { label: "Notifications", icon: Bell, href: "/notifications" },
  {
    label: "Settings",
    icon: Settings,
    children: [
      {
        label: "General",
        href: "/settings",
        icon: Settings,
      },
      {
        label: "Pharmacy Profile",
        href: "/settings/pharmacy",
        icon: Building2,
      },
      {
        label: "Business",
        href: "/settings/business",
        icon: Landmark,
      },
      {
        label: "Tax",
        href: "/settings/tax",
        icon: FileText,
      },
      {
        label: "Payment",
        href: "/settings/payment",
        icon: CreditCard,
      },
      {
        label: "Invoice",
        href: "/settings/invoice",
        icon: ScrollText,
      },
      {
        label: "Notifications",
        href: "/settings/notifications",
        icon: Bell,
      },
      {
        label: "Security",
        href: "/settings/security",
        icon: Shield,
      },
      {
        label: "Devices",
        href: "/settings/devices",
        icon: MonitorSmartphone,
      },
      {
        label: "Sync",
        href: "/settings/sync",
        icon: RefreshCw,
      },
      {
        label: "Appearance",
        href: "/settings/appearance",
        icon: Settings,
      },
    ],
  },
  { label: "Help & Support", icon: CircleHelp, href: "/support" },
  {
    label: "Profile",
    href: "/profile",
    icon: User,
  },
];
