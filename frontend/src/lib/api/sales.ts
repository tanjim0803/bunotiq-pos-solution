/**
 * The sales API — the till.
 *
 * **The cart carries intent, not money.** A line says which medicine,
 * which batch, how many and in which unit; it does not say what it
 * costs. The server prices the cart, selects the FEFO batch, applies the
 * customer's group discount and adds the tax. The frontend renders what
 * comes back and never recomputes it.
 *
 * That is why the validate call exists: `POST /sales/validate` is a dry
 * run that returns the authoritative totals and the per-line problems.
 * The POS calls it on every cart change and renders the answer.
 */

import { get, patch, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDateTime,
  Money,
  Quantity,
  ReferenceRef,
} from "@/lib/api/types";
import { newIdempotencyKey } from "@/lib/api/purchasing";

// --- the cart -----------------------------------------------------------------

/** One line of the cart, as the client sends it. */
export type SaleItemInput = {
  medicine_id: string;
  batch_id?: string | null;
  quantity: string;
  unit_id: string;
  /** A **percentage number**: `10.0000` is 10%. */
  discount_percent?: string;
  batch_override_reason?: string | null;
};

/** One tender. */
export type SalePaymentInput = {
  payment_method_id: string;
  amount: string;
  reference_number?: string | null;
};

/** The body of a validate — the dry run. */
export type SaleValidateRequest = {
  customer_id?: string | null;
  location_id?: string | null;
  items: SaleItemInput[];
  invoice_discount_amount?: string;
  prescription_id?: string | null;
};

/** One problem on one line. */
export type LineProblem = {
  code: string;
  params: Record<string, unknown>;
};

/** One priced line. */
export type ValidatedLine = {
  line_index: number;
  medicine_id: string;
  batch_id: string | null;
  suggested_batch_id: string | null;
  suggested_batch_reason: string | null;
  quantity: Quantity;
  unit_id: string;
  unit_price: Money;
  unit_cost: Money;
  discount_percent: string;
  discount_amount: Money;
  tax_rule_id: string | null;
  tax_rate: string;
  tax_amount: Money;
  line_total: Money;
  available_quantity: Quantity;
  problems: LineProblem[];
};

/** The authoritative totals. */
export type CartTotals = {
  subtotal: Money;
  line_discount_total: Money;
  tax_total: Money;
  invoice_discount_amount: Money;
  rounding_amount: Money;
  grand_total: Money;
};

/** The dry run's answer. */
export type SaleValidateResponse = {
  valid: boolean;
  items: ValidatedLine[];
  totals: CartTotals;
  currency_code: string;
};

/**
 * The dry run.
 *
 * Nothing is written. The POS calls this on every cart change and
 * renders the returned totals — the client never computes a price.
 */
export function validateSale(
  body: SaleValidateRequest,
): Promise<DataResponse<SaleValidateResponse>> {
  return post<DataResponse<SaleValidateResponse>>("/sales/validate", body);
}

/** The body of a checkout. */
export type SaleCreateRequest = {
  customer_id?: string | null;
  location_id?: string | null;
  cash_register_session_id?: string | null;
  prescription_id?: string | null;
  customer_note?: string | null;
  invoice_discount_amount?: string;
  items: SaleItemInput[];
  payments: SalePaymentInput[];
  tender_amount?: string | null;
};

/** One line of a posted sale. */
export type SaleItem = {
  id: string;
  line_index: number;
  medicine_id: string;
  medicine_name: string;
  generic_name: string | null;
  batch_id: string;
  batch_number: string;
  expiry_date: string;
  manufacturer: string | null;
  quantity: Quantity;
  unit: ReferenceRef;
  unit_price: Money;
  unit_cost_snapshot: Money;
  discount_percent: string;
  discount_amount: Money;
  tax_rate: string;
  tax_amount: Money;
  line_total: Money;
  is_prescription_item: boolean;
};

/** One tender of a posted sale. */
export type SalePayment = {
  id: string;
  payment_method: ReferenceRef;
  amount: Money;
  applied_amount: Money;
  change_amount: Money;
  reference_number: string | null;
  is_store_credit: boolean;
  status: string;
};

/** A posted sale. The receipt renders from this. */
export type Sale = {
  id: string;
  sale_number: string;
  status: string;
  payment_status: string;
  source: string;
  customer: (ReferenceRef & { customer_code: string }) | null;
  location: ReferenceRef;
  cash_register_session_id: string | null;
  currency_code: string;
  subtotal: Money;
  line_discount_total: Money;
  invoice_discount_amount: Money;
  tax_total: Money;
  rounding_amount: Money;
  grand_total: Money;
  paid_amount: Money;
  change_amount: Money;
  balance_due: Money;
  posted_at: IsoDateTime | null;
  items: SaleItem[];
  payments: SalePayment[];
};

/** One row of the sales list. */
export type SaleListItem = {
  id: string;
  sale_number: string;
  status: string;
  payment_status: string;
  source: string;
  customer_name: string | null;
  customer_id: string | null;
  location_id: string;
  currency_code: string;
  subtotal: Money;
  tax_total: Money;
  grand_total: Money;
  paid_amount: Money;
  balance_due: Money;
  created_by: string;
  created_at: IsoDateTime;
  posted_at: IsoDateTime | null;
};

/** One tender the till accepts. */
export type PaymentMethod = {
  id: string;
  code: string;
  name: string;
  is_cash: boolean;
  is_credit: boolean;
  requires_reference: boolean;
  is_online: boolean;
  sort_order: number;
  /**
   * Whether the shop still takes this tender.
   *
   * A tender used on a posted sale is **switched off, never deleted** —
   * the sale's paper keeps its reference. The till reads this flag and
   * will not offer a tender the shop has turned off.
   */
  is_active: boolean;
};

// --- the receipt --------------------------------------------------------------

/** Who the receipt is from. */
export type ReceiptShop = {
  name: string;
  address: string | null;
  phone: string | null;
  email: string | null;
  license_number: string | null;
  logo_url: string | null;
  signature_url: string | null;
};

/**
 * One line of the receipt.
 *
 * **The names are snapshots.** The medicine name is the one taken at
 * the moment of the sale, so a later rename cannot rewrite what the
 * customer was told.
 */
export type ReceiptItem = {
  medicine_name: string;
  generic_name: string | null;
  batch_number: string;
  expiry_date: string;
  quantity: Quantity;
  unit_name: string;
  unit_price: Money;
  discount_percent: string;
  discount_amount: Money;
  tax_rate: string;
  tax_amount: Money;
  line_total: Money;
  is_prescription_item: boolean;
};

/** One tender on the receipt. */
export type ReceiptPayment = {
  method_name: string;
  amount: Money;
  applied_amount: Money;
  change_amount: Money;
  reference_number: string | null;
};

/**
 * Everything the receipt prints.
 *
 * **Every figure is a string.** A `Decimal` that becomes a JSON number
 * becomes a float on the way to the client, and a float cannot hold
 * every amount of money exactly.
 *
 * **The flags are the shop's, not the server's.** They come from the
 * business settings, so the operator decides what the receipt carries.
 */
export type SaleReceipt = {
  sale_id: string;
  sale_number: string;
  status: string;
  payment_status: string;
  source: string;
  /** Whether this is a **reprint**. */
  is_reprint: boolean;
  currency_code: string;
  currency_symbol: string;
  shop: ReceiptShop;
  customer_name: string | null;
  customer_code: string | null;
  location_name: string;
  items: ReceiptItem[];
  payments: ReceiptPayment[];
  subtotal: Money;
  line_discount_total: Money;
  invoice_discount_amount: Money;
  tax_total: Money;
  rounding_amount: Money;
  grand_total: Money;
  paid_amount: Money;
  change_amount: Money;
  balance_due: Money;
  posted_at: IsoDateTime | null;
  receipt_footer: string | null;
  receipt_terms: string | null;
  paper_size: string;
  show_logo: boolean;
  show_tax_breakdown: boolean;
  show_discount_lines: boolean;
  show_signature: boolean;
};

/** Post the sale.
 *
 * **The key is required.** The server refuses a checkout without an
 * `Idempotency-Key`, and the key makes a retry return the original sale
 * rather than writing a second one. The caller passes the key it minted
 * for this cart so a retry after a timeout reuses it; when it does not,
 * one is minted here.
 */
export function createSale(
  body: SaleCreateRequest,
  idempotencyKey?: string,
): Promise<DataResponse<Sale>> {
  return post<DataResponse<Sale>>("/sales", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/**
 * One sale, in full. The receipt renders from this.
 *
 * **The answer is bare.** The sales detail route answers with the
 * `SaleSummary` object itself, not wrapped in a `{"data": ...}`
 * envelope, so the response is read as the sale directly. The
 * *write* routes — posting a sale, recording a payment — are wrapped,
 * and those are typed as `DataResponse<Sale>`.
 */
export function getSale(id: string): Promise<Sale> {
  return get<Sale>(`/sales/${id}`);
}

/**
 * The receipt payload of a posted sale.
 *
 * This one **is** wrapped: the receipt is a rendered document, and the
 * server assembles it from the sale, the business settings and the
 * line items.
 */
export function getSaleReceipt(
  id: string,
  query?: { reprint?: boolean },
): Promise<DataResponse<SaleReceipt>> {
  return get<DataResponse<SaleReceipt>>(`/sales/${id}/receipt`, query);
}

/**
 * Record an additional tender against a posted sale.
 *
 * **The tender settles the balance and may not exceed it** — the excess
 * is not absorbed. The server recomputes `payment_status` from the sum
 * of the sale's payments on every write, so the client never sends it.
 *
 * The response is the **whole sale**, so the till can re-render the
 * receipt from it.
 */
export function createSalePayment(
  saleId: string,
  body: SalePaymentInput,
  idempotencyKey?: string,
): Promise<DataResponse<Sale>> {
  return post<DataResponse<Sale>>(`/sales/${saleId}/payments`, body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/**
 * The sales, newest first.
 *
 * **The answer is a bare array.** There is no envelope and no total
 * count, so a page cannot say how many sales there are in total — only
 * how many it has shown.
 *
 * **`search` matches the sale number only.** The server searches
 * `sale_number` and nothing else, so a customer name typed into the
 * search box is filtered here, on the rows the server sent.
 */
export function listSales(query?: {
  /** The sale's status: `pending`, `posted`, `partially_returned`, `returned` or `voided`. */
  status?: string;
  /** The payment state: `unpaid`, `partial`, `paid` or `refunded`. */
  payment_status?: string;
  customer_id?: string;
  cashier_id?: string;
  location_id?: string;
  /** The business date the sale started on, `YYYY-MM-DD`. */
  from?: string;
  /** The business date the sale ended on, `YYYY-MM-DD`. Inclusive. */
  to?: string;
  /** Where the sale came from: `online` or `offline`. */
  source?: string;
  /** Free text over the **sale number**. */
  search?: string;
  /** `created_at` (the default), `grand_total` or `sale_number`. */
  sort?: "created_at" | "grand_total" | "sale_number";
  page?: number;
  /** At most 100. */
  page_size?: number;
}): Promise<SaleListItem[]> {
  return get<SaleListItem[]>("/sales", query);
}

/** The tenders the till accepts. */
export function listPaymentMethods(): Promise<PaymentMethod[]> {
  return get<PaymentMethod[]>("/payment-methods");
}

/**
 * Turn one of the shop's tenders on or off.
 *
 * **The tender is switched off, never deleted.** A tender that was
 * used on a posted sale is paper: the sale's receipt names it, and a
 * delete would leave that paper pointing at a tender that no longer
 * exists. The server refuses the change when it would leave the till
 * with no tender at all.
 */
export function setPaymentMethodActive(
  id: string,
  isActive: boolean,
): Promise<DataResponse<PaymentMethod>> {
  return patch<DataResponse<PaymentMethod>>(`/payment-methods/${id}`, {
    is_active: isActive,
  });
}
