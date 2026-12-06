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

import { get, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDateTime,
  Money,
  Quantity,
  ReferenceRef,
} from "@/lib/api/types";
import { newIdempotencyKey } from "@/lib/api/purchasing";

// --- the catalogue ------------------------------------------------------------

/** One medicine, as the catalogue shows it. */
export type Medicine = {
  id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
  strength: string | null;
  form: ReferenceRef | null;
  brand: ReferenceRef | null;
  category: ReferenceRef | null;
  base_unit: ReferenceRef | null;
  sale_unit: ReferenceRef | null;
  pack_size: string;
  requires_prescription: boolean;
  is_controlled: boolean;
  is_narcotic: boolean;
  default_selling_price: Money;
  default_mrp: Money;
  reorder_level: Quantity;
  is_active: boolean;
  total_available?: Quantity | null;
};

/** The exact answer to a barcode lookup. */
export type BarcodeLookup = {
  id: string;
  medicine_id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
  strength: string | null;
  barcode: string;
  barcode_type: string;
  is_primary: boolean;
};

/** One unit of measure. */
export type Unit = {
  id: string;
  code: string;
  name: string;
  base_unit: boolean;
  is_packaging: boolean;
  sort_order: number;
  is_active: boolean;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One batch of a medicine. */
export type Batch = {
  id: string;
  medicine_id: string;
  batch_number: string;
  expiry_date: string;
  selling_price: Money;
  purchase_price: Money;
  status: string;
  is_expired: boolean;
  available_quantity?: Quantity | null;
};

/** One category. */
export type Category = {
  id: string;
  code: string;
  name: string;
  parent_id: string | null;
  description: string | null;
  sort_order: number;
  is_active: boolean;
};

/** The medicines, filtered by the search box. */
export function listMedicines(query?: {
  search?: string;
  category_id?: string;
  is_active?: boolean;
  requires_prescription?: boolean;
  sort?: string;
  page?: number;
  page_size?: number;
}): Promise<Medicine[]> {
  return get<Medicine[]>("/medicines", query);
}

/** Resolve a barcode exactly. A scanner sends a code, not a word. */
export function lookupBarcode(barcode: string): Promise<BarcodeLookup> {
  return get<BarcodeLookup>("/barcodes/lookup", { barcode });
}

/** The batches of one medicine, expiry ascending — FEFO order. */
export function listMedicineBatches(medicineId: string): Promise<Batch[]> {
  return get<Batch[]>(`/medicines/${medicineId}/batches`);
}

/** The units of measure. */
export function listUnits(query?: {
  include_inactive?: boolean;
}): Promise<Unit[]> {
  return get<Unit[]>("/units", query);
}

/** The medicine categories. */
export function listCategories(query?: {
  include_inactive?: boolean;
}): Promise<Category[]> {
  return get<Category[]>("/categories", query);
}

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
};

/** Post the sale. */
export function createSale(
  body: SaleCreateRequest,
): Promise<DataResponse<Sale>> {
  return post<DataResponse<Sale>>("/sales", body);
}

/** One sale, in full. The receipt renders from this. */
export function getSale(id: string): Promise<DataResponse<Sale>> {
  return get<DataResponse<Sale>>(`/sales/${id}`);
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

/** The sales, newest first. */
export function listSales(query?: {
  customer_id?: string;
  status?: string;
  payment_status?: string;
  page?: number;
  page_size?: number;
}): Promise<SaleListItem[]> {
  return get<SaleListItem[]>("/sales", query);
}

/** The tenders the till accepts. */
export function listPaymentMethods(): Promise<PaymentMethod[]> {
  return get<PaymentMethod[]>("/payment-methods");
}

/** The stock locations. */
export function listLocations(): Promise<ReferenceRef[]> {
  return get<ReferenceRef[]>("/stock/locations");
}
