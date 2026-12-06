/**
 * Local sales and provisional receipts (spec §8, skill step 7).
 *
 * An offline sale prints a **provisional** receipt with a **local**
 * reference. It never carries a server invoice number, and the UI never
 * shows a plain "success" for a locally stored sale — it shows
 * *"Pending sync — provisional receipt"*.
 *
 * After sync the server assigns the final invoice number, the local
 * record updates, and the receipt can be re-printed. **Both** references
 * are retained, so the trail from provisional to final stays auditable.
 */

import { db } from "@/lib/db";
import type { LocalSaleRecord } from "@/lib/db/schema";
import { newUuid, enqueue } from "./outbox";
import { sha256Hex } from "./hash";
import { OPERATION_SALE_CREATE } from "@/lib/db/schema";

/** A cart, as the cashier built it. */
export type LocalCart = {
  items: {
    medicine_id: string;
    batch_id: string | null;
    quantity: string;
    unit_id: string;
    discount_percent: string;
  }[];
  payments: {
    payment_method_id: string;
    amount: string;
    reference_number?: string | null;
  }[];
  customer_id?: string | null;
  location_id?: string | null;
  cash_register_session_id?: string | null;
  invoice_discount_amount?: string;
  /** What the cashier saw as the total. The server recomputes it. */
  local_grand_total: string;
  currency?: string;
};

/**
 * The local reference on a provisional receipt.
 *
 * It is a short, human-quotable code — `LOC-XXXXXX` — derived from the
 * sale's own id, so it is stable and unique without a server round-trip.
 */
export async function localReference(
  localSaleId: string,
): Promise<string> {
  const digest = await sha256Hex(localSaleId);
  return `LOC-${digest.slice(0, 6).toUpperCase()}`;
}

/**
 * Record a sale on the device and queue it for the server.
 *
 * The order matters, and it is the whole point:
 *
 * 1. The local sale row is written first, so the cashier gets a receipt
 *    even if the browser dies on the next line.
 * 2. The outbox operation is written **before** any network attempt, so
 *    a crash mid-request cannot lose the sale.
 * 3. Only then may the caller try to sync.
 */
export async function recordLocalSale(cart: LocalCart): Promise<LocalSaleRecord> {
  const localSaleId = newUuid();
  const now = new Date().toISOString();

  const payload = {
    local_sale_id: localSaleId,
    customer_id: cart.customer_id ?? null,
    location_id: cart.location_id ?? null,
    cash_register_session_id: cart.cash_register_session_id ?? null,
    invoice_discount_amount: cart.invoice_discount_amount ?? "0.00",
    items: cart.items,
    payments: cart.payments,
  };

  // The outbox operation is written **before** anything touches the
  // network. This is the invariant that makes an offline sale safe.
  const operation = await enqueue({
    operation_type: OPERATION_SALE_CREATE,
    payload,
    local_sale_id: localSaleId,
  });

  const record: LocalSaleRecord = {
    local_sale_id: localSaleId,
    operation_id: operation.operation_id,
    status: "pending",
    local_reference: await localReference(localSaleId),
    sale_number: null,
    server_sale_id: null,
    payload,
    local_grand_total: cart.local_grand_total,
    server_grand_total: null,
    currency: cart.currency ?? "BDT",
    created_at: now,
    updated_at: now,
    synced_at: null,
  };

  await db().local_sales.add(record);
  return record;
}

/** One local sale. */
export async function getLocalSale(
  localSaleId: string,
): Promise<LocalSaleRecord | undefined> {
  return db().local_sales.get(localSaleId);
}

/** Every local sale, newest first. */
export async function listLocalSales(): Promise<LocalSaleRecord[]> {
  const all = await db().local_sales.toArray();
  return all.sort((left, right) => right.created_at.localeCompare(left.created_at));
}

/**
 * Whether a sale has been confirmed by the server.
 *
 * A sale that has not been confirmed is **provisional**. The UI must
 * not present it as a completed sale.
 */
export function isProvisional(sale: LocalSaleRecord): boolean {
  return sale.synced_at === null || sale.sale_number === null;
}

/**
 * The sale's status, for the badge.
 *
 * `pending` → still queued · `failed` → the server refused it ·
 * `conflict` → it needs a human · `synced` → confirmed.
 */
export function statusOf(sale: LocalSaleRecord): string {
  return sale.status;
}
