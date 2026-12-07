/**
 * The dashboard's client.
 *
 * `GET /api/v1/dashboard` returns every figure the workspace shows, in
 * one response. The client asks for it once and the screen reads from
 * that one answer — so the tiles, the chart and the tables cannot
 * disagree with each other, because they are all the same figures.
 *
 * **Money arrives as a string.** The server sends `"48250.00"`, not
 * `48250.0`. A float cannot hold every amount of money exactly, and a
 * dashboard that adds a hundred floats and is a fraction of a taka out
 * is a dashboard the shop cannot trust against the bank. The strings are
 * kept as strings and are only formatted for display; nothing here
 * does arithmetic on them.
 */

import { get } from "@/lib/offline/api";

/** The headline figures. */
export type DashboardStats = {
  today_sales: string;
  today_sales_count: number;
  today_average_ticket: string;
  month_sales: string;
  month_sales_count: number;
  month_average_ticket: string;
  outstanding_balance: string;
  payables: string;
  inventory_value: string;
  inventory_items: number;
  low_stock_count: number;
  out_of_stock_count: number;
  pending_prescriptions: number;
  expiring_batches: number;
  expiring_soon: number;
  expiring_value: string;
  pending_purchase_orders: number;
};

/** One point on the sales trend. */
export type TrendPoint = {
  date: string;
  sales: string;
  count: number;
};

/** One medicine in the top-selling list. */
export type TopMedicine = {
  medicine_id: string;
  name: string;
  generic_name: string | null;
  quantity_sold: string;
  total_sales: string;
};

/** One item at or below its reorder level. */
export type LowStockItem = {
  medicine_id: string;
  name: string;
  generic_name: string | null;
  quantity_on_hand: string;
  quantity_available: string;
  reorder_level: string;
};

/** One batch that is about to expire. */
export type ExpiringBatch = {
  batch_id: string;
  medicine_id: string;
  medicine_name: string;
  batch_number: string;
  expiry_date: string;
  days_remaining: number;
  quantity_on_hand: string;
};

/** One recent sale. */
export type RecentSale = {
  sale_id: string;
  sale_number: string;
  customer_name: string | null;
  grand_total: string;
  payment_status: string;
  posted_at: string | null;
};

/** One prescription waiting to be dispensed. */
export type PendingPrescription = {
  prescription_id: string;
  prescription_number: string;
  patient_name: string;
  status: string;
  priority: string;
  issue_date: string;
  valid_until: string;
};

/** The stock on hand, in one category. */
export type CategoryStock = {
  name: string;
  quantity: string;
  value: string;
};

/** The whole dashboard. */
export type DashboardData = {
  generated_at: string;
  business_date: string;
  stats: DashboardStats;
  trend: TrendPoint[];
  top_medicines: TopMedicine[];
  low_stock: LowStockItem[];
  expiring: ExpiringBatch[];
  recent_sales: RecentSale[];
  pending_prescriptions: PendingPrescription[];
  stock_by_category: CategoryStock[];
};

/** The envelope every endpoint answers with. */
type Envelope<T> = { data: T };

/** Fetch the dashboard's figures. */
export async function fetchDashboard(): Promise<DashboardData> {
  const body = await get<Envelope<DashboardData>>("/dashboard");
  return body.data;
}

/**
 * The short weekday label for a trend point's date.
 *
 * The date is a **business date** — a day, not an instant — so it is
 * read as a plain calendar date in UTC and never converted through the
 * browser's timezone. Converting it would move it a day for half the
 * world, and a Tuesday's takings would land on a Wednesday.
 */
export function weekdayLabel(value: string): string {
  const parsed = new Date(`${value.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return "";

  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC",
    weekday: "short",
  }).format(parsed);
}
