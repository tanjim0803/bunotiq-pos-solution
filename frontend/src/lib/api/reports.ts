/**
 * The Reports API — the seven reports.
 *
 * **The kind is a closed set.** `sales`, `purchases`, `inventory`,
 * `expiry`, `profit-loss`, `tax` and `customers`. An unknown kind is
 * `404 report.not_found`, not a default report: a typo in the path
 * segment must not silently return the wrong numbers, because the wrong
 * numbers look exactly like the right ones.
 *
 * **Each kind has its own data shape.** There is no one wide report
 * type with every field optional. `getReport` is generic over the kind,
 * so the compiler ties the shape to the kind that was asked for — a
 * field that is present for `sales` and absent for `tax` cannot be read
 * on a tax report at all.
 *
 * **The CSV carries the same figures as the JSON** — a different
 * rendering, not a different calculation. `getReportCsv` therefore
 * returns the raw text, not a parsed table: the server writes the
 * decimal strings as they came, and re-parsing them here would undo
 * that.
 */

import { get, getText } from "@/lib/offline/api";
import type { IsoDate, Money, Quantity } from "@/lib/api/types";

// --- the kinds -----------------------------------------------------------------

/** The report kinds, in the order the report kind table lists them. */
export const REPORT_KINDS = [
  "sales",
  "purchases",
  "inventory",
  "expiry",
  "profit-loss",
  "tax",
  "customers",
] as const;

/** One report kind. */
export type ReportKind = (typeof REPORT_KINDS)[number];

// --- the envelope -------------------------------------------------------------

/**
 * The envelope every report carries.
 *
 * `from` is the start of the window and `to` is its end. A business day
 * **begins** at `18:00Z` the previous UTC date, because the business
 * day is the Asia/Dhaka calendar day — the server does that shift, and
 * the client never has to.
 */
export type ReportMeta = {
  from: IsoDate;
  to: IsoDate;
  generated_at: string;
  currency_code: string;
  location_id: string | null;
  kind: string;
};

/** A chart series — the labels and the values that go with them. */
export type TrendSeries = {
  labels: string[];
  /** The server's money strings, at the column's scale. */
  values: string[];
};

// --- the sales report ---------------------------------------------------------

/** One cashier's row in the sales report. */
export type CashierRow = {
  staff_id: string;
  name: string;
  sale_count: number;
  amount: Money;
  net_amount: Money;
};

/** One medicine's row in the sales report. */
export type TopMedicineRow = {
  rank: number;
  medicine_id: string;
  name: string;
  quantity: Quantity;
  revenue: Money;
};

/** One day's row in the sales report. */
export type DailyRow = {
  date: string;
  amount: Money;
};

/** The `sales` report's data. */
export type SalesReportData = {
  gross_sales: Money;
  returns_total: Money;
  net_sales: Money;
  total_orders: number;
  average_order_value: Money;
  sale_count: number;
  by_cashier: CashierRow[];
  top_medicines: TopMedicineRow[];
  daily: DailyRow[];
  trend: TrendSeries;
};

// --- the purchases report -----------------------------------------------------

/** One category's row in the purchases report. */
export type PurchaseCategoryRow = {
  category: string;
  quantity: Quantity;
  amount: Money;
};

/** One supplier's row in the purchases report. */
export type TopSupplierRow = {
  supplier_id: string;
  name: string;
  purchase_count: number;
  amount: Money;
  paid: Money;
  due: Money;
};

/** The `purchases` report's data. */
export type PurchasesReportData = {
  ordered_total: Money;
  received_total: Money;
  paid_total: Money;
  outstanding_total: Money;
  purchase_count: number;
  received_quantity: Quantity;
  by_category: PurchaseCategoryRow[];
  top_suppliers: TopSupplierRow[];
  trend: TrendSeries;
};

// --- the inventory report -----------------------------------------------------

/**
 * One category's row in the inventory report.
 *
 * On-hand, reserved and available are **three distinct figures** and are
 * never collapsed into one.
 */
export type InventoryCategoryRow = {
  category: string;
  item_count: number;
  quantity_on_hand: Quantity;
  quantity_reserved: Quantity;
  quantity_available: Quantity;
  value: Money;
};

/** One batch's row in the inventory report's low and out-of-stock lists. */
export type StockRow = {
  medicine_id: string;
  name: string;
  batch_number: string;
  category: string;
  quantity_on_hand: Quantity;
  quantity_reserved: Quantity;
  quantity_available: Quantity;
  unit_cost: Money;
  value: Money;
};

/** The `inventory` report's data. */
export type InventoryReportData = {
  quantity_on_hand: Quantity;
  quantity_reserved: Quantity;
  quantity_available: Quantity;
  total_value: Money;
  batch_count: number;
  medicine_count: number;
  by_category: InventoryCategoryRow[];
  low_stock: StockRow[];
  out_of_stock: StockRow[];
};

// --- the expiry report --------------------------------------------------------

/** One expiry date's row in the expiry report. */
export type ExpiryGroupRow = {
  expiry_date: string;
  days_remaining: number;
  batch_count: number;
  quantity: Quantity;
  value: Money;
};

/** One batch's row in the expiry report's item lists. */
export type ExpiryItemRow = {
  medicine_id: string;
  name: string;
  batch_number: string;
  category: string;
  quantity: Quantity;
  unit_cost: Money;
  value: Money;
  expiry_date: string;
  days_remaining: number;
};

/** The `expiry` report's data. */
export type ExpiryReportData = {
  value_at_risk: Money;
  expiring_soon_count: number;
  expired_count: number;
  expiring_soon_days: number;
  grouped: ExpiryGroupRow[];
  expiring_soon: ExpiryItemRow[];
  expired: ExpiryItemRow[];
};

// --- the profit-loss report ---------------------------------------------------

/**
 * The `profit-loss` report's data.
 *
 * `cogs` is the **snapshot** cost at the time of the sale, never a
 * current purchase price — a batch repriced yesterday does not rewrite
 * yesterday's profit.
 */
export type ProfitLossReportData = {
  gross_sales: Money;
  returns_total: Money;
  discounts_total: Money;
  revenue: Money;
  cogs: Money;
  gross_profit: Money;
  expenses_total: Money;
  income_total: Money;
  net_profit: Money;
  gross_margin_percent: string;
  sale_count: number;
  return_count: number;
  expense_count: number;
  income_count: number;
  quantity_sold: Quantity;
};

// --- the tax report -----------------------------------------------------------

/** One tax rate's row in the tax report. */
export type TaxRateRow = {
  rate: string;
  taxable_amount: Money;
  tax_amount: Money;
  purchase_taxable_amount: Money;
  purchase_tax_amount: Money;
};

/** The `tax` report's data. */
export type TaxReportData = {
  sales_tax_collected: Money;
  returns_tax: Money;
  net_sales_tax: Money;
  purchase_tax_paid: Money;
  net_liability: Money;
  taxable_sales: Money;
  taxable_returns: Money;
  taxable_purchases: Money;
  sale_count: number;
  purchase_count: number;
  by_rate: TaxRateRow[];
};

// --- the customers report -----------------------------------------------------

/**
 * One customer group's row in the customers report.
 *
 * Revenue and outstanding balance are **separate figures** — money
 * received and money owed are not the same thing.
 */
export type CustomerGroupRow = {
  group: string;
  customer_count: number;
  revenue: Money;
  outstanding_balance: Money;
};

/** One customer's row in the customers report. */
export type TopCustomerRow = {
  customer_id: string;
  name: string;
  customer_code: string;
  group: string;
  order_count: number;
  revenue: Money;
  outstanding_balance: Money;
};

/** One month's new-customer row in the customers report. */
export type NewCustomerRow = {
  month: string;
  month_key: string;
  count: number;
};

/** The `customers` report's data. */
export type CustomersReportData = {
  total_revenue: Money;
  total_outstanding: Money;
  customer_count: number;
  order_count: number;
  average_order_value: Money;
  by_group: CustomerGroupRow[];
  top_customers: TopCustomerRow[];
  new_customers: NewCustomerRow[];
  trend: TrendSeries;
};

// --- the shapes, keyed by kind ------------------------------------------------

/** The data shape each kind carries. */
export type ReportDataByKind = {
  sales: SalesReportData;
  purchases: PurchasesReportData;
  inventory: InventoryReportData;
  expiry: ExpiryReportData;
  "profit-loss": ProfitLossReportData;
  tax: TaxReportData;
  customers: CustomersReportData;
};

/** One report — its data and its envelope. */
export type Report<K extends ReportKind> = {
  data: ReportDataByKind[K];
  meta: ReportMeta;
};

/** The query every report takes. */
export type ReportQuery = {
  /** The start of the window, a business date. */
  from?: IsoDate;
  /** The end of the window, a business date. */
  to?: IsoDate;
  location_id?: string;
};

// --- the calls ----------------------------------------------------------------

/**
 * One report.
 *
 * The kind is a **closed set**, and the data shape follows it: asking
 * for `sales` gives a `SalesReportData`, and the compiler will not
 * let that be read as a tax report's fields.
 */
export function getReport<K extends ReportKind>(
  kind: K,
  query?: ReportQuery,
): Promise<Report<K>> {
  return get<Report<K>>(`/reports/${kind}`, {
    from: query?.from,
    to: query?.to,
    location_id: query?.location_id,
  });
}

/**
 * One report as CSV.
 *
 * The text is returned **as the server wrote it** — the decimal strings,
 * not reformatted numbers. A CSV that re-renders `48250.00` as `48250`
 * has lost the two decimals, and a spreadsheet will then read it as a
 * different number.
 */
export function getReportCsv(
  kind: ReportKind,
  query?: ReportQuery,
): Promise<string> {
  return getText(`/reports/${kind}`, {
    from: query?.from,
    to: query?.to,
    location_id: query?.location_id,
    format: "csv",
  });
}
