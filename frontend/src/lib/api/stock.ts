/**
 * Stock: the levels projection, the movement ledger, the locations and
 * the expiry report.
 *
 * **Three distinct figures.** On-hand, reserved and available are
 * separate columns, and available is on-hand minus reserved. The
 * reserved column the POS used to ignore (F-32) is served here, so the
 * frontend can show it and the POS can honour it.
 *
 * **The ledger is append-only.** A movement row carries the balance
 * before and the balance after, so the history reconstructs without
 * reference to the projection and cannot contradict it. A mistake is a
 * correcting movement, not an edit.
 *
 * **Adjustments, transfers and counts are not here.** The contract
 * specifies them (api-contracts §4.3–§4.7) and the tables are marked
 * "Phase 8+, specified but not built", so the server has no endpoint to
 * call. The frontend says so plainly rather than pretending.
 */

import { get } from "@/lib/offline/api";

/** The batch a stock row belongs to. */
export type BatchRef = {
  id: string;
  batch_number: string;
  expiry_date: string;
  status: string;
  /** Computed from the expiry date, never stored. */
  is_expired: boolean;
  selling_price: string;
  unit_cost: string;
};

/** The medicine a stock row belongs to. */
export type MedicineRef = {
  id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
};

/** The location a stock row belongs to. */
export type LocationRef = {
  id: string;
  code: string;
  name: string;
};

/** One stock level — a (batch, location) pair and its three figures. */
export type StockLevel = {
  id: string;
  batch: BatchRef;
  medicine: MedicineRef;
  location: LocationRef;
  /** Physical quantity held. */
  quantity_on_hand: string;
  /** Committed to a sale but not yet deducted. */
  quantity_reserved: string;
  /** On-hand minus reserved. **This** is the sellable figure. */
  quantity_available: string;
  last_counted_at: string | null;
};

/** One movement from the append-only ledger. */
export type StockMovement = {
  id: string;
  movement_type: string;
  batch_id: string;
  location_id: string;
  quantity_delta: string;
  quantity_before: string;
  quantity_after: string;
  unit_cost_snapshot: string;
  reference_type: string;
  reference_id: string | null;
  reference_number: string | null;
  occurred_at: string;
  actor_id: string | null;
  device_id: string | null;
  notes: string | null;
};

/** One stock location. */
export type Location = {
  id: string;
  code: string;
  name: string;
  type: string;
  is_default: boolean;
};

/** One batch that is about to expire. */
export type ExpiringBatch = {
  id: string;
  batch_number: string;
  expiry_date: string;
  days_remaining: number;
  medicine: MedicineRef;
  quantity_on_hand: string;
  quantity_available: string;
};

/** The query the stock list takes. */
export type StockQuery = {
  location_id?: string;
  medicine_id?: string;
  category_id?: string;
  batch_status?: string;
  stock_status?: "in_stock" | "low" | "out_of_stock";
  expiry_before?: string;
  page?: number;
  page_size?: number;
};

/** The stock levels. */
export function listStock(query?: StockQuery): Promise<StockLevel[]> {
  return get<StockLevel[]>("/stock", query);
}

/** The movement ledger for a batch, newest first. */
export function listBatchMovements(
  batchId: string,
  query?: { page?: number; page_size?: number },
): Promise<StockMovement[]> {
  return get<StockMovement[]>(`/stock/${batchId}/movements`, query);
}

/** The stock locations. */
export function listLocations(): Promise<Location[]> {
  return get<Location[]>("/stock/locations");
}

/**
 * The batches about to expire.
 *
 * The window is `within_days`, counted against the **business date** in
 * `Asia/Dhaka` — not against the server's UTC clock.
 */
export function listExpiringBatches(query?: {
  within_days?: number;
  page?: number;
  page_size?: number;
}): Promise<ExpiringBatch[]> {
  return get<ExpiringBatch[]>("/stock/expiring", query);
}

/** The stock adjustment types the contract defines — all five. */
export const ADJUSTMENT_TYPES = [
  "addition",
  "subtraction",
  "expiry",
  "damage",
  "restock",
] as const;

export type AdjustmentType = (typeof ADJUSTMENT_TYPES)[number];

/**
 * The reason codes an adjustment may carry.
 *
 * The contract fixes the vocabulary, so the frontend offers exactly
 * these and lets the server refuse anything else.
 */
export const ADJUSTMENT_REASON_CODES = [
  "damaged_in_transit",
  "expired_in_storage",
  "count_correction",
  "returned_to_supplier",
  "found_in_stock",
  "other",
] as const;

export type AdjustmentReasonCode = (typeof ADJUSTMENT_REASON_CODES)[number];

/** The response shape a posted adjustment would have, if it were built. */
export type StockAdjustment = {
  id: string;
  adjustment_number: string;
  status: string;
  adjustment_type: AdjustmentType;
  total_quantity: string;
  total_value: string;
  items: {
    medicine_id: string;
    batch_id: string;
    quantity: string;
    quantity_before: string;
    quantity_after: string;
    unit_cost: string;
    total_value: string;
  }[];
};

/**
 * The endpoints this build does not serve.
 *
 * Kept as one list so the pages that depend on them can say what is
 * missing in one sentence, and so the list is a single place to delete
 * from when the endpoints arrive.
 */
export const UNAVAILABLE_ENDPOINTS = {
  stockAdjustments: "/stock-adjustments",
  stockTransfers: "/stock-transfers",
  stockCounts: "/stock-counts",
  quotations: "/quotations",
  notifications: "/notifications",
  taxRules: "/tax-rules",
  pharmacyProfile: "/settings/pharmacy",
  bankAccount: "/settings/payment/bank-account",
  securityPolicy: "/settings/security",
  notificationPreferences: "/settings/notifications",
  appearance: "/settings/appearance",
} as const;
