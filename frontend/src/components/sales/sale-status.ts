/**
 * The sale's two status vocabularies.
 *
 * **The sale's status** says what happened to the sale: it is pending,
 * it was posted, part of it was returned, all of it was returned, or it
 * was voided.
 *
 * **The payment status** says what happened to the money: nothing was
 * paid, some of it was paid, all of it was paid, or it was refunded.
 *
 * The two are separate because they are separate questions, and the
 * database holds them in separate columns with separate check
 * constraints. A voided sale can still be fully paid — the money was
 * taken and then the sale was cancelled — and a posted sale can still
 * be unpaid. A screen that folds them into one word cannot answer
 * either question.
 *
 * The values are the **server's literals**: lower case, exactly as the
 * `CHECK` constraints write them. `partially_returned` has an
 * underscore in it, and a screen that renders "Partially Returned"
 * while sending "partially_returned" is a screen with two spellings
 * for one thing.
 */

import type { StatusTone } from "@/components/inventory/status-badge";

/** The sale's own status. */
export const SALE_STATUSES = [
  "pending",
  "posted",
  "partially_returned",
  "returned",
  "voided",
] as const;

export type SaleStatus = (typeof SALE_STATUSES)[number];

/** The payment status. */
export const PAYMENT_STATUSES = [
  "unpaid",
  "partial",
  "paid",
  "refunded",
] as const;

export type PaymentStatus = (typeof PAYMENT_STATUSES)[number];

/** The badge a sale's status wears. */
export const saleStatusTones: Record<SaleStatus, StatusTone> = {
  pending: "warning",
  posted: "positive",
  partially_returned: "info",
  returned: "neutral",
  voided: "negative",
};

/** The badge a payment status wears. */
export const paymentStatusTones: Record<PaymentStatus, StatusTone> = {
  unpaid: "negative",
  partial: "warning",
  paid: "positive",
  refunded: "info",
};
