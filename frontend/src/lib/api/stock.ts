/**
 * Stock: the levels projection, the movement ledger, the locations, the
 * expiry report — and the **three stock writes**.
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
 * **Adjustments, transfers and counts are the three stock writes**, and
 * they are here now (Wave 4). They all end in the same ledger, so a
 * shelf's history reads as one story rather than three.
 *
 * **The quantity on the wire is positive; the direction comes from the
 * type.** An adjustment sends `quantity: 2.000` and
 * `adjustment_type: "subtraction"`, never `-2`. The server computes
 * the signed delta, because "remove two" and "add minus two" are two
 * readings of one field and a sign error becomes a stock error.
 *
 * **`quantity_before` and `quantity_after` are not in the request.** The
 * server recomputes them from the locked level row, so a client that
 * sent its own would be asking the server to believe a number it can
 * check.
 */

import { get, post } from "@/lib/offline/api";
import type { DataResponse } from "@/lib/api/types";
import { newIdempotencyKey } from "@/lib/api/purchasing";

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

/**
 * The endpoints this build does not serve.
 *
 * Kept as one list so the pages that depend on them can say what is
 * missing in one sentence, and so the list is a single place to delete
 * from when the endpoints arrive.
 *
 * The three stock documents are **not** in this list — they were built
 * in Wave 4, and their pages call the real endpoints. Neither are the
 * **quotations** — they were built in Wave 5, and the quotations page
 * calls the real `/quotations` endpoints. Nor are the **notifications**
 * — they were built in Wave 6, and the notifications page and the
 * notification settings page call the real endpoints.
 */
export const UNAVAILABLE_ENDPOINTS = {
  bankAccount: "/settings/payment/bank-account",
  appearance: "/settings/appearance",
} as const;

// --- the three stock writes ------------------------------------------------
//
// Adjustments, transfers and counts all write to the same append-only
// ledger, so they share one shape: a header, a set of lines, and a
// status that moves the document through its life.

/** One line of an adjustment, as the server reports it. */
export type StockAdjustmentItem = {
  medicine_id: string;
  medicine_name: string | null;
  batch_id: string;
  /** The signed change. Negative for a subtraction, an expiry, a damage. */
  quantity: string;
  quantity_before: string;
  quantity_after: string;
  unit_cost: string;
  total_value: string;
  reason_note: string | null;
};

/** One adjustment, without its lines. */
export type StockAdjustmentSummary = {
  id: string;
  adjustment_number: string;
  status: string;
  adjustment_type: string;
  reason_code: string;
  reason_note: string | null;
  location_id: string;
  location_name: string | null;
  business_date: string;
  total_quantity: string;
  total_value: string;
  created_by: string;
  approved_by: string | null;
  created_at: string;
};

/** One adjustment, with its lines. */
export type StockAdjustment = StockAdjustmentSummary & {
  items: StockAdjustmentItem[];
};

/** The body for posting an adjustment. */
export type StockAdjustmentCreate = {
  location_id: string;
  adjustment_type: AdjustmentType;
  reason_code: AdjustmentReasonCode;
  reason_note?: string | null;
  business_date?: string;
  items: {
    medicine_id: string;
    batch_id: string;
    /** The magnitude. **Positive** — the type decides the direction. */
    quantity: string;
    reason_note?: string | null;
  }[];
};

/** One line of a transfer, as the server reports it. */
export type StockTransferItem = {
  medicine_id: string;
  medicine_name: string | null;
  batch_id: string;
  quantity: string;
  /** What was actually received. Empty until the transfer is received. */
  quantity_received: string;
  unit_id: string;
  unit_cost: string;
  line_total: string;
};

/** One transfer, without its lines. */
export type StockTransferSummary = {
  id: string;
  transfer_number: string;
  status: string;
  from_location_id: string;
  from_location_name: string | null;
  to_location_id: string;
  to_location_name: string | null;
  transfer_date: string;
  dispatched_at: string | null;
  received_at: string | null;
  total_quantity: string;
  total_value: string;
  notes: string | null;
  created_by: string;
  created_at: string;
};

/** One transfer, with its lines. */
export type StockTransfer = StockTransferSummary & {
  items: StockTransferItem[];
};

/** The body for creating a transfer. */
export type StockTransferCreate = {
  from_location_id: string;
  to_location_id: string;
  transfer_date?: string;
  items: {
    medicine_id: string;
    batch_id: string;
    quantity: string;
    unit_id: string;
  }[];
  notes?: string | null;
};

/** One line of a count, as the server reports it. */
export type StockCountItem = {
  medicine_id: string;
  medicine_name: string | null;
  batch_id: string;
  /** The system's quantity, snapshotted when the count was posted. */
  expected_quantity: string;
  /** What was physically counted. **Null means not counted.** */
  counted_quantity: string | null;
  variance_quantity: string;
  unit_cost: string;
  variance_value: string;
  note: string | null;
};

/** One count, without its lines. */
export type StockCountSummary = {
  id: string;
  count_number: string;
  status: string;
  location_id: string;
  location_name: string | null;
  count_date: string;
  counted_by: string | null;
  posted_by: string | null;
  posted_at: string | null;
  total_variance_quantity: string;
  total_variance_value: string;
  notes: string | null;
  created_at: string;
};

/** One count, with its lines. */
export type StockCount = StockCountSummary & {
  items: StockCountItem[];
};

/** The body for opening a count. */
export type StockCountCreate = {
  location_id: string;
  count_date?: string;
  items: {
    medicine_id: string;
    batch_id: string;
    /**
     * What was physically counted.
     *
     * `null` means the line was **not counted**, which is not the same
     * as counted as zero. The null is preserved and posting refuses the
     * count until every line has a number.
     */
    counted_quantity?: string | null;
    note?: string | null;
  }[];
  notes?: string | null;
};

/** The query the adjustment list takes. */
export type StockAdjustmentQuery = {
  location_id?: string;
  adjustment_type?: string;
  status?: string;
  page?: number;
  page_size?: number;
};

/** The query the transfer list takes. */
export type StockTransferQuery = {
  from_location_id?: string;
  to_location_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
};

/** The query the count list takes. */
export type StockCountQuery = {
  location_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
};

/** The adjustments, newest first. */
export function listStockAdjustments(
  query?: StockAdjustmentQuery,
): Promise<StockAdjustmentSummary[]> {
  return get<StockAdjustmentSummary[]>("/stock-adjustments", query);
}

/** One adjustment, with its lines. */
export function getStockAdjustment(
  id: string,
): Promise<DataResponse<StockAdjustment>> {
  return get<DataResponse<StockAdjustment>>(`/stock-adjustments/${id}`);
}

/**
 * Post an adjustment.
 *
 * The key is minted **per attempt** and reused on every retry of that
 * attempt, so a double-tap on the save button cannot post twice. A
 * repeat of the same key returns the **original** adjustment with
 * `200` rather than a second one with `201`.
 */
export function createStockAdjustment(
  body: StockAdjustmentCreate,
  idempotencyKey?: string,
): Promise<DataResponse<StockAdjustment>> {
  return post<DataResponse<StockAdjustment>>("/stock-adjustments", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** The transfers, newest first. */
export function listStockTransfers(
  query?: StockTransferQuery,
): Promise<StockTransferSummary[]> {
  return get<StockTransferSummary[]>("/stock-transfers", query);
}

/** One transfer, with its lines. */
export function getStockTransfer(
  id: string,
): Promise<DataResponse<StockTransfer>> {
  return get<DataResponse<StockTransfer>>(`/stock-transfers/${id}`);
}

/** Create a transfer in `draft`. Nothing moves until it is dispatched. */
export function createStockTransfer(
  body: StockTransferCreate,
  idempotencyKey?: string,
): Promise<DataResponse<StockTransfer>> {
  return post<DataResponse<StockTransfer>>("/stock-transfers", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** Dispatch a transfer: the quantity leaves the source. */
export function dispatchStockTransfer(
  id: string,
  idempotencyKey?: string,
): Promise<DataResponse<StockTransfer>> {
  return post<DataResponse<StockTransfer>>(
    `/stock-transfers/${id}/dispatch`,
    undefined,
    { "Idempotency-Key": idempotencyKey ?? newIdempotencyKey() },
  );
}

/** Receive a transfer: the quantity arrives at the destination. */
export function receiveStockTransfer(
  id: string,
  idempotencyKey?: string,
): Promise<DataResponse<StockTransfer>> {
  return post<DataResponse<StockTransfer>>(
    `/stock-transfers/${id}/receive`,
    undefined,
    { "Idempotency-Key": idempotencyKey ?? newIdempotencyKey() },
  );
}

/** The counts, newest first. */
export function listStockCounts(
  query?: StockCountQuery,
): Promise<StockCountSummary[]> {
  return get<StockCountSummary[]>("/stock-counts", query);
}

/** One count, with its lines. */
export function getStockCount(
  id: string,
): Promise<DataResponse<StockCount>> {
  return get<DataResponse<StockCount>>(`/stock-counts/${id}`);
}

/** Open a count in `draft`. Nothing moves until it is posted. */
export function createStockCount(
  body: StockCountCreate,
): Promise<DataResponse<StockCount>> {
  return post<DataResponse<StockCount>>("/stock-counts", body);
}

/**
 * Post a count: the snapshot is taken and the movements are written.
 *
 * The system's quantity is snapshotted **at posting**, so the variance
 * is against what the shelf was believed to hold at that moment.
 */
export function postStockCount(
  id: string,
  idempotencyKey?: string,
): Promise<DataResponse<StockCount>> {
  return post<DataResponse<StockCount>>(
    `/stock-counts/${id}/post`,
    undefined,
    { "Idempotency-Key": idempotencyKey ?? newIdempotencyKey() },
  );
}
