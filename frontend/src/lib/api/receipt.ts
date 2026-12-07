/**
 * The receipt's client.
 *
 * **The receipt renders from this payload, and from nothing else.**
 * Spec §5.9: *"Renders from the server's returned values, never from
 * local cart state."* The cart on the till's screen is what the cashier
 * *intended* to sell; this payload is what the customer *was* charged.
 * They are not the same thing, and when they differ the ledger is
 * right and the cart is wrong.
 *
 * Every money figure arrives as a **string**. The server sends
 * `"125.00"`, not `125.0`, because a float cannot hold every amount of
 * money exactly — and the receipt is the document the shop is judged
 * on.
 */

import { get } from "@/lib/offline/api";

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

/** One line of the receipt. */
export type ReceiptItem = {
  medicine_name: string;
  generic_name: string | null;
  batch_number: string;
  expiry_date: string;
  quantity: string;
  unit_name: string;
  unit_price: string;
  discount_percent: string;
  discount_amount: string;
  tax_rate: string;
  tax_amount: string;
  line_total: string;
  is_prescription_item: boolean;
};

/** One tender on the receipt. */
export type ReceiptPayment = {
  method_name: string;
  amount: string;
  applied_amount: string;
  change_amount: string;
  reference_number: string | null;
};

/** The paper the receipt is laid out for. */
export type PaperSize = "thermal-80" | "thermal-58" | "a4" | "letter";

/** Everything the receipt prints. */
export type Receipt = {
  sale_id: string;
  sale_number: string;
  status: string;
  payment_status: string;
  source: string;

  /** Whether this is a reprinted receipt. */
  is_reprint: boolean;

  currency_code: string;
  currency_symbol: string;

  shop: ReceiptShop;
  customer_name: string | null;
  customer_code: string | null;
  location_name: string;

  items: ReceiptItem[];
  payments: ReceiptPayment[];

  subtotal: string;
  line_discount_total: string;
  invoice_discount_amount: string;
  tax_total: string;
  rounding_amount: string;
  grand_total: string;
  paid_amount: string;
  change_amount: string;
  balance_due: string;

  posted_at: string | null;

  receipt_footer: string | null;
  receipt_terms: string | null;

  paper_size: PaperSize;
  show_logo: boolean;
  show_tax_breakdown: boolean;
  show_discount_lines: boolean;
  show_signature: boolean;
};

type Envelope<T> = { data: T };

/**
 * The receipt for a sale.
 *
 * `reprint` marks the receipt as a reprint. The staff guide is
 * explicit that a reprinted receipt has to be distinguishable from a
 * first one — the shop has to be able to tell the difference between a
 * receipt a customer has and a receipt somebody printed twice.
 */
export async function fetchReceipt(
  saleId: string,
  options: { reprint?: boolean } = {},
): Promise<Receipt> {
  const query = options.reprint ? "?reprint=true" : "";
  const body = await get<Envelope<Receipt>>(`/sales/${saleId}/receipt${query}`);
  return body.data;
}
