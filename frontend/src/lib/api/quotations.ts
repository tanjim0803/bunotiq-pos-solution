/**
 * The quotations API.
 *
 * **A quotation is a priced offer, not a sale.** It reserves no stock,
 * posts nothing to the ledger, and its money is frozen the moment it is
 * sent (DEC-14). The frontend therefore never sends a price, a tax rate
 * or a total — the server is the sole authority on those (ACC-16), and a
 * request that carried one would be refused at the edge.
 *
 * **The only figure the client sends is the discount.** That is an
 * *intent* the operator applies, not a price, and the server prices it
 * the same way it prices the POS's manual discount. It travels as a
 * **percentage number** — `10.0000` is 10% — because a discount is not
 * a rate.
 *
 * **Money and quantities travel as strings**, at the column's own scale:
 * money is `NUMERIC(14,2)` and a quantity is `NUMERIC(14,3)`. The
 * frontend formats them and never parses them into a float.
 *
 * **Every write carries an `Idempotency-Key`.** The key is minted once
 * per logical operation and reused on every retry, so a double-tap on
 * the save button cannot raise two quotations and a retry of a
 * conversion cannot post two sales.
 */

import { get, patch, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDate,
  IsoDateTime,
  Money,
  Quantity,
  Rate,
} from "@/lib/api/types";

/**
 * A fresh idempotency key.
 *
 * The server **requires** an `Idempotency-Key` header when a
 * quotation is written. A repeat of the same key returns the original
 * result instead of writing a second one.
 */
export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `key-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/**
 * The statuses a quotation may hold.
 *
 * These are the server's statuses, not the frontend's — the vocabulary
 * belongs to the contract (data-dictionary §9.6), and a screen that
 * invents a seventh would show a state the server never produces.
 */
export const QUOTATION_STATUSES = [
  "draft",
  "sent",
  "accepted",
  "rejected",
  "expired",
  "converted",
] as const;

export type QuotationStatus = (typeof QUOTATION_STATUSES)[number];

/**
 * The customer a quotation was raised for.
 *
 * The **name** is shown; the code is shown beside it so an operator can
 * read the number aloud without opening the record.
 */
export type QuotationCustomerRef = {
  id: string;
  customer_code: string;
  name: string;
};

/** Where the quotation was raised. */
export type QuotationLocationRef = {
  id: string;
  name: string;
};

/**
 * One line of a quotation.
 *
 * Every figure here is a **snapshot** of what the customer was told.
 * A later price change cannot rewrite them — that is the point of the
 * snapshot.
 */
export type QuotationItem = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  batch_id: string | null;
  unit_id: string;
  quantity: Quantity;
  unit_price: Money;
  /** A **percentage number**: `10.0000` is 10%. */
  discount_percent: Rate;
  discount_amount: Money;
  /** A **ratio**: `0.1500` is 15%. */
  tax_rate: Rate;
  tax_amount: Money;
  line_total: Money;
  /**
   * A **display snapshot** of what the shelf held when the quote was
   * raised. Not a reservation, and not a live figure.
   */
  available_quantity: Quantity;
  notes: string | null;
  sort_order: number;
};

/** One row of the quotations list. */
export type QuotationListItem = {
  id: string;
  quotation_number: string;
  status: QuotationStatus;
  customer_id: string | null;
  customer_name: string | null;
  location_id: string;
  currency_code: string;
  subtotal: Money;
  discount_total: Money;
  tax_total: Money;
  grand_total: Money;
  quotation_date: IsoDate;
  valid_until: IsoDate | null;
  converted_sale_id: string | null;
  created_by: string;
  created_at: IsoDateTime;
  item_count: number;
};

/** A quotation, with its lines. */
export type Quotation = {
  id: string;
  quotation_number: string;
  status: QuotationStatus;
  customer: QuotationCustomerRef | null;
  location: QuotationLocationRef;
  currency_code: string;
  subtotal: Money;
  discount_total: Money;
  tax_total: Money;
  grand_total: Money;
  quotation_date: IsoDate;
  valid_until: IsoDate | null;
  notes: string | null;
  terms: string | null;
  converted_sale_id: string | null;
  sent_at: IsoDateTime | null;
  responded_at: IsoDateTime | null;
  converted_at: IsoDateTime | null;
  created_by: string;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
  items: QuotationItem[];
};

/**
 * The answer to a conversion.
 *
 * Both documents are here: the quotation that became a sale, and the
 * sale it became. The sale is a **new** document — the quotation was
 * not mutated into one.
 */
export type QuotationConverted = {
  quotation: Quotation;
  sale_id: string;
  sale_number: string;
};

/**
 * One line of a quotation, as the client sent it.
 *
 * **There is no price here.** The server prices the line.
 */
export type QuotationItemInput = {
  medicine_id: string;
  /** Null means the quote is for the medicine, without pinning a batch. */
  batch_id?: string | null;
  quantity: string;
  unit_id: string;
  /** A **percentage number**: `10.0000` is 10%. */
  discount_percent?: string;
  notes?: string | null;
};

/** The body of a quotation create. */
export type QuotationCreate = {
  customer_id?: string | null;
  /** The last day the quote is good for. Null means it does not expire. */
  valid_until?: IsoDate | null;
  notes?: string | null;
  terms?: string | null;
  items: QuotationItemInput[];
};

/** The body of a quotation patch. Every field is optional. */
export type QuotationUpdate = {
  valid_until?: IsoDate | null;
  notes?: string | null;
  terms?: string | null;
  /** When present, the quotation's lines are **replaced**. */
  items?: QuotationItemInput[];
};

/** The body of a rejection. */
export type QuotationReject = {
  reason?: string | null;
};

/**
 * The body of a conversion.
 *
 * **The prices are re-resolved at the server**, so this body carries no
 * price. It may carry a **tender**: a converted quotation is usually
 * unpaid, because agreeing to a price is not the same as paying, but the
 * till may settle it at the counter.
 */
export type QuotationConvert = {
  payment_method_id?: string | null;
  /** The cash the customer handed over. Change is computed server-side. */
  tender_amount?: string | null;
  /** The open cash register session a **cash** tender is taken against. */
  cash_register_session_id?: string | null;
};

/** The quotations, newest first. */
export function listQuotations(query?: {
  status?: string;
  customer_id?: string;
  location_id?: string;
  from?: string;
  to?: string;
  search?: string;
  page?: number;
  page_size?: number;
}): Promise<QuotationListItem[]> {
  return get<QuotationListItem[]>("/quotations", query);
}

/** One quotation, with its lines. */
export function getQuotation(
  id: string,
): Promise<DataResponse<Quotation>> {
  return get<DataResponse<Quotation>>(`/quotations/${id}`);
}

/**
 * Raise a quotation, in `draft`.
 *
 * **No stock is touched.** A quotation reserves no stock and posts
 * nothing to the ledger (DEC-14).
 */
export function createQuotation(
  body: QuotationCreate,
  idempotencyKey?: string,
): Promise<DataResponse<Quotation>> {
  return post<DataResponse<Quotation>>("/quotations", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/**
 * Change a quotation that is still a draft.
 *
 * A quotation that has been sent has told the customer a price, so it
 * is not editable — the server refuses with `quotation.not_editable`.
 */
export function updateQuotation(
  id: string,
  body: QuotationUpdate,
): Promise<DataResponse<Quotation>> {
  return patch<DataResponse<Quotation>>(`/quotations/${id}`, body);
}

/**
 * Send a quotation to the customer.
 *
 * The quote leaves `draft`, and from that moment its money is frozen.
 * A correction is a **new** quotation, not an edit of this one.
 */
export function sendQuotation(
  id: string,
): Promise<DataResponse<Quotation>> {
  return post<DataResponse<Quotation>>(`/quotations/${id}/send`);
}

/**
 * Record that the customer accepted the quotation.
 *
 * Only a **sent** quotation can be accepted.
 */
export function acceptQuotation(
  id: string,
): Promise<DataResponse<Quotation>> {
  return post<DataResponse<Quotation>>(`/quotations/${id}/accept`);
}

/**
 * Record that the customer declined the quotation.
 *
 * An accepted quotation cannot be rejected — the customer said yes, and
 * the correction is a **new** quotation.
 */
export function rejectQuotation(
  id: string,
  body: QuotationReject = {},
): Promise<DataResponse<Quotation>> {
  return post<DataResponse<Quotation>>(`/quotations/${id}/reject`, body);
}

/**
 * Convert an accepted quotation into a sale.
 *
 * **A quotation is a promise; the sale is the fact.** The sale is a
 * **new** document — the quotation is marked `converted` and
 * `converted_sale_id` names the sale.
 *
 * A repeat of the same `Idempotency-Key` returns the **original**
 * result, so a retry cannot post a second sale.
 */
export function convertQuotationToSale(
  id: string,
  body: QuotationConvert = {},
  idempotencyKey?: string,
): Promise<DataResponse<QuotationConverted>> {
  return post<DataResponse<QuotationConverted>>(
    `/quotations/${id}/convert-to-sale`,
    body,
    { "Idempotency-Key": idempotencyKey ?? newIdempotencyKey() },
  );
}
