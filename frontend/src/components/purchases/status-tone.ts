/**
 * The purchasing status vocabulary, in one place.
 *
 * The pages must not invent their own wording for a status. The server
 * sends a **code** — `pending_approval`, `in_transit`, `partial` — and
 * the message catalogue turns that code into a label. If a page kept its
 * own map, the two pages of the same status would drift the moment one
 * of them was edited (defect #15).
 *
 * The tone is likewise keyed by the **server's** code, not by a
 * display string, so a page that receives a status it has never seen
 * falls back to `neutral` instead of rendering nothing.
 */

import type { StatusTone } from "@/components/inventory/status-badge";

/** The tone a purchase-order status wears. */
export const purchaseOrderTones: Record<string, StatusTone> = {
  draft: "neutral",
  pending_approval: "warning",
  approved: "info",
  in_transit: "warning",
  received: "positive",
  cancelled: "negative",
};

/** The tone a goods-receipt status wears. */
export const goodsReceiptTones: Record<string, StatusTone> = {
  draft: "neutral",
  posted: "positive",
};

/** The tone a purchase status wears. */
export const purchaseTones: Record<string, StatusTone> = {
  draft: "neutral",
  posted: "positive",
  cancelled: "negative",
};

/** The tone a **payment** status wears — the money axis. */
export const paymentStatusTones: Record<string, StatusTone> = {
  unpaid: "negative",
  partial: "warning",
  paid: "positive",
  overpaid: "info",
};

/** The tone a **receipt** status wears — the goods axis. */
export const goodsReceiptStatusTones: Record<string, StatusTone> = {
  pending: "neutral",
  partial: "warning",
  received: "positive",
};

/** The tone a purchase-return status wears. */
export const purchaseReturnTones: Record<string, StatusTone> = {
  pending: "warning",
  approved: "info",
  rejected: "negative",
  completed: "positive",
};

/** The tone a reason code wears. */
export const reasonCodeTones: Record<string, StatusTone> = {
  expired: "warning",
  damaged: "negative",
  wrong_item: "negative",
  quality_issue: "warning",
  over_stock: "info",
};

/** The tone a disposition wears. */
export const dispositionTones: Record<string, StatusTone> = {
  supplier: "neutral",
  restock: "positive",
  quarantine: "warning",
  dispose: "negative",
};
