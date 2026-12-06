/**
 * The purchasing API — suppliers, purchase orders, goods receipts,
 * purchases and purchase returns.
 *
 * **No client-sent total is ever trusted.** `total_amount`,
 * `paid_amount` and `payment_status` are **absent** from the request
 * bodies below: the server recomputes them from the lines at post time.
 * A field the client cannot send cannot be tampered with.
 *
 * **The receipted quantity is never client-sent.** `received_quantity` is
 * derived from the posted goods receipts, never from a request.
 */

import { get, patch, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDate,
  IsoDateTime,
  Money,
  Quantity,
} from "@/lib/api/types";

/**
 * A fresh idempotency key.
 *
 * The server **requires** an `Idempotency-Key` header on the endpoints
 * that create money — a purchase, a purchase return. A repeat of the
 * same key returns the original record instead of creating a second
 * one, so a double-tap on the save button cannot double a purchase.
 *
 * The key is minted per *attempt*, not per form: opening the dialog
 * again mints a new one, because that is a different return.
 */
export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `key-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

// --- suppliers ----------------------------------------------------------------

/** One supplier. */
export type Supplier = {
  id: string;
  supplier_code: string;
  name: string;
  legal_name: string | null;
  contact_person: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  license_number: string | null;
  payment_terms_days: number;
  credit_limit: Money;
  is_active: boolean;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One supplier, in full. */
export type SupplierDetail = Supplier & {
  deleted_at: IsoDateTime | null;
};

/** The body of a supplier create. The code is minted by the server. */
export type SupplierCreate = {
  name: string;
  legal_name?: string | null;
  contact_person?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  license_number?: string | null;
  payment_terms_days?: number;
  credit_limit?: string;
  is_active?: boolean;
};

/** The body of a supplier patch. */
export type SupplierUpdate = Partial<SupplierCreate>;

/** The suppliers. */
export function listSuppliers(query?: {
  search?: string;
  is_active?: boolean;
  page?: number;
  page_size?: number;
}): Promise<Supplier[]> {
  return get<Supplier[]>("/suppliers", query);
}

/** One supplier. */
export function getSupplier(id: string): Promise<DataResponse<SupplierDetail>> {
  return get<DataResponse<SupplierDetail>>(`/suppliers/${id}`);
}

/** Create a supplier. */
export function createSupplier(
  body: SupplierCreate,
): Promise<DataResponse<SupplierDetail>> {
  return post<DataResponse<SupplierDetail>>("/suppliers", body);
}

/** Change a supplier. */
export function updateSupplier(
  id: string,
  body: SupplierUpdate,
): Promise<DataResponse<SupplierDetail>> {
  return patch<DataResponse<SupplierDetail>>(`/suppliers/${id}`, body);
}

// --- purchase orders ----------------------------------------------------------

/** One line of a purchase order. */
export type PurchaseOrderLine = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  quantity: Quantity;
  /** Derived from the posted goods receipts. */
  received_quantity: Quantity;
  unit_price: Money;
  tax_amount: Money;
  line_total: Money;
  unit_id: string | null;
  notes: string | null;
};

/** One purchase order. */
export type PurchaseOrder = {
  id: string;
  po_number: string;
  supplier_id: string;
  supplier_name: string;
  status: string;
  expected_delivery_date: IsoDate | null;
  subtotal: Money;
  tax_total: Money;
  total_amount: Money;
  item_count: number;
  created_by: string | null;
  approved_by: string | null;
  approved_at: IsoDateTime | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One purchase order, with its lines. */
export type PurchaseOrderDetail = PurchaseOrder & {
  notes: string | null;
  items: PurchaseOrderLine[];
};

/** One line of a purchase-order create. */
export type PurchaseOrderLineCreate = {
  medicine_id: string;
  quantity: string;
  unit_price: string;
  unit_id?: string | null;
  notes?: string | null;
};

/** The body of a purchase-order create. */
export type PurchaseOrderCreate = {
  supplier_id: string;
  expected_delivery_date?: IsoDate | null;
  notes?: string | null;
  items: PurchaseOrderLineCreate[];
};

/** The body of a purchase-order patch. */
export type PurchaseOrderUpdate = {
  expected_delivery_date?: IsoDate | null;
  notes?: string | null;
  items?: PurchaseOrderLineCreate[];
};

/** The purchase orders. */
export function listPurchaseOrders(query?: {
  search?: string;
  supplier_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<PurchaseOrder[]> {
  return get<PurchaseOrder[]>("/purchase-orders", query);
}

/** One purchase order, with its lines. */
export function getPurchaseOrder(
  id: string,
): Promise<DataResponse<PurchaseOrderDetail>> {
  return get<DataResponse<PurchaseOrderDetail>>(`/purchase-orders/${id}`);
}

/** Create a purchase order. */
export function createPurchaseOrder(
  body: PurchaseOrderCreate,
): Promise<DataResponse<PurchaseOrderDetail>> {
  return post<DataResponse<PurchaseOrderDetail>>("/purchase-orders", body);
}

/** Change a purchase order. Legal only while it is a draft. */
export function updatePurchaseOrder(
  id: string,
  body: PurchaseOrderUpdate,
): Promise<DataResponse<PurchaseOrderDetail>> {
  return patch<DataResponse<PurchaseOrderDetail>>(`/purchase-orders/${id}`, body);
}

/** The outcome of a lifecycle action. */
export type ActionResult = {
  id: string;
  status: string;
  updated_at: IsoDateTime;
};

/** Send a purchase order for approval. */
export function submitPurchaseOrder(
  id: string,
): Promise<DataResponse<ActionResult>> {
  return post<DataResponse<ActionResult>>(`/purchase-orders/${id}/submit`);
}

/** Approve a purchase order. */
export function approvePurchaseOrder(
  id: string,
): Promise<DataResponse<ActionResult>> {
  return post<DataResponse<ActionResult>>(`/purchase-orders/${id}/approve`);
}

/** Cancel a purchase order. */
export function cancelPurchaseOrder(
  id: string,
): Promise<DataResponse<ActionResult>> {
  return post<DataResponse<ActionResult>>(`/purchase-orders/${id}/cancel`);
}

// --- goods receipts -----------------------------------------------------------

/** One line of a goods receipt. */
export type GoodsReceiptLine = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  quantity: Quantity;
  rejection_quantity: Quantity;
  net_quantity: Quantity;
  unit_price: Money;
  line_total: Money;
  batch_number: string;
  expiry_date: IsoDate;
  /** The batch the posting created. */
  manufactured_batch_id: string | null;
  purchase_item_id: string | null;
  notes: string | null;
};

/** One goods receipt. */
export type GoodsReceipt = {
  id: string;
  grn_number: string;
  supplier_id: string;
  supplier_name: string;
  status: string;
  receipt_date: IsoDate;
  purchase_order_id: string | null;
  purchase_id: string | null;
  /** The **purchase order's** number — never conflated with the GRN's. */
  po_number: string | null;
  /** The **purchase's** number — never conflated with the PO's. */
  purchase_number: string | null;
  total_amount: Money;
  item_count: number;
  posted_at: IsoDateTime | null;
  posted_by: string | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One goods receipt, with its lines. */
export type GoodsReceiptDetail = GoodsReceipt & {
  notes: string | null;
  items: GoodsReceiptLine[];
};

/** One line of a goods-receipt create. */
export type GoodsReceiptLineCreate = {
  medicine_id: string;
  quantity: string;
  rejection_quantity?: string;
  unit_price: string;
  batch_number: string;
  expiry_date: IsoDate;
  unit_id?: string | null;
  purchase_item_id?: string | null;
  notes?: string | null;
};

/** The body of a goods-receipt create. */
export type GoodsReceiptCreate = {
  supplier_id: string;
  purchase_order_id?: string | null;
  purchase_id?: string | null;
  receipt_date?: IsoDate | null;
  notes?: string | null;
  items: GoodsReceiptLineCreate[];
};

/** The goods receipts. */
export function listGoodsReceipts(query?: {
  search?: string;
  supplier_id?: string;
  purchase_order_id?: string;
  purchase_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<GoodsReceipt[]> {
  return get<GoodsReceipt[]>("/goods-receipts", query);
}

/** One goods receipt, with its lines. */
export function getGoodsReceipt(
  id: string,
): Promise<DataResponse<GoodsReceiptDetail>> {
  return get<DataResponse<GoodsReceiptDetail>>(`/goods-receipts/${id}`);
}

/** Create a goods receipt. */
export function createGoodsReceipt(
  body: GoodsReceiptCreate,
): Promise<DataResponse<GoodsReceiptDetail>> {
  return post<DataResponse<GoodsReceiptDetail>>("/goods-receipts", body);
}

/**
 * Post a goods receipt.
 *
 * One transaction, or none of it: the batches, the stock levels, the
 * stock movements and the purchase-order receipted quantities are written
 * together or not at all.
 */
export function postGoodsReceipt(
  id: string,
): Promise<DataResponse<GoodsReceiptDetail>> {
  return post<DataResponse<GoodsReceiptDetail>>(`/goods-receipts/${id}/post`);
}

// --- purchases ----------------------------------------------------------------

/** One line of a purchase. */
export type PurchaseLine = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  quantity: Quantity;
  /** Derived from the posted goods receipts. */
  received_quantity: Quantity;
  unit_price: Money;
  tax_amount: Money;
  line_total: Money;
  unit_id: string | null;
  batch_number: string | null;
  expiry_date: IsoDate | null;
  notes: string | null;
};

/** One purchase. */
export type Purchase = {
  id: string;
  purchase_number: string;
  supplier_id: string;
  supplier_name: string;
  purchase_order_id: string | null;
  status: string;
  purchase_date: IsoDate;
  subtotal: Money;
  discount_total: Money;
  tax_total: Money;
  total_amount: Money;
  paid_amount: Money;
  balance_due: Money;
  /** The payment axis. Never accepted from a client. */
  payment_status: string;
  /** The receipt axis. **Independent** of `payment_status`. */
  goods_receipt_status: string;
  item_count: number;
  posted_at: IsoDateTime | null;
  posted_by: string | null;
  created_by: string | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One purchase, with its lines. */
export type PurchaseDetail = Purchase & {
  notes: string | null;
  items: PurchaseLine[];
};

/** One line of a purchase create. */
export type PurchaseLineCreate = {
  medicine_id: string;
  quantity: string;
  unit_price: string;
  unit_id?: string | null;
  batch_number?: string | null;
  expiry_date?: IsoDate | null;
  notes?: string | null;
};

/** One tender applied to a purchase at post time. */
export type PurchasePaymentCreate = {
  payment_method_id: string;
  amount: string;
  reference_number?: string | null;
  notes?: string | null;
};

/** The body of a purchase create. */
export type PurchaseCreate = {
  supplier_id: string;
  purchase_order_id?: string | null;
  purchase_date?: IsoDate | null;
  notes?: string | null;
  items: PurchaseLineCreate[];
};

/** The body of a purchase patch. */
export type PurchaseUpdate = {
  purchase_date?: IsoDate | null;
  notes?: string | null;
  items?: PurchaseLineCreate[];
};

/** The body of a purchase post. */
export type PurchasePost = {
  payments?: PurchasePaymentCreate[];
  notes?: string | null;
};

/** The purchases. */
export function listPurchases(query?: {
  search?: string;
  supplier_id?: string;
  status?: string;
  payment_status?: string;
  goods_receipt_status?: string;
  page?: number;
  page_size?: number;
}): Promise<Purchase[]> {
  return get<Purchase[]>("/purchases", query);
}

/** One purchase, with its lines. */
export function getPurchase(id: string): Promise<DataResponse<PurchaseDetail>> {
  return get<DataResponse<PurchaseDetail>>(`/purchases/${id}`);
}

/** Create a purchase. */
export function createPurchase(
  body: PurchaseCreate,
  idempotencyKey?: string,
): Promise<DataResponse<PurchaseDetail>> {
  return post<DataResponse<PurchaseDetail>>("/purchases", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** Change a purchase. */
export function updatePurchase(
  id: string,
  body: PurchaseUpdate,
): Promise<DataResponse<PurchaseDetail>> {
  return patch<DataResponse<PurchaseDetail>>(`/purchases/${id}`, body);
}

/** Post a purchase: apply the payments and freeze the money. */
export function postPurchase(
  id: string,
  body: PurchasePost = {},
): Promise<DataResponse<PurchaseDetail>> {
  return post<DataResponse<PurchaseDetail>>(`/purchases/${id}/post`, body);
}

// --- purchase returns ---------------------------------------------------------

/** One line of a purchase return. */
export type PurchaseReturnLine = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  quantity: Quantity;
  unit_price: Money;
  line_total: Money;
  /** `supplier`, `restock`, `quarantine` or `dispose`. */
  disposition: string;
  /** Per line, not per return. */
  restock_quantity: Quantity;
  batch_id: string | null;
  unit_id: string | null;
  notes: string | null;
};

/** One purchase return. */
export type PurchaseReturn = {
  id: string;
  return_number: string;
  purchase_id: string;
  purchase_number: string | null;
  supplier_id: string;
  supplier_name: string;
  status: string;
  /** One of `expired`, `damaged`, `wrong_item`, `quality_issue`, `over_stock`. */
  reason_code: string;
  total_amount: Money;
  item_count: number;
  credit_issued_at: IsoDateTime | null;
  approved_by: string | null;
  approved_at: IsoDateTime | null;
  created_by: string | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One purchase return, with its lines. */
export type PurchaseReturnDetail = PurchaseReturn & {
  return_date: IsoDate;
  notes: string | null;
  rejection_reason: string | null;
  items: PurchaseReturnLine[];
};

/** One line of a purchase-return create. */
export type PurchaseReturnLineCreate = {
  medicine_id: string;
  quantity: string;
  unit_price: string;
  disposition?: string;
  restock_quantity?: string | null;
  batch_id: string;
  unit_id?: string | null;
  notes?: string | null;
};

/** The body of a purchase-return create. */
export type PurchaseReturnCreate = {
  purchase_id: string;
  supplier_id: string;
  reason_code: string;
  return_date?: IsoDate | null;
  notes?: string | null;
  items: PurchaseReturnLineCreate[];
};

/** The purchase returns. */
export function listPurchaseReturns(query?: {
  search?: string;
  purchase_id?: string;
  supplier_id?: string;
  status?: string;
  reason_code?: string;
  page?: number;
  page_size?: number;
}): Promise<PurchaseReturn[]> {
  return get<PurchaseReturn[]>("/purchase-returns", query);
}

/** One purchase return, with its lines. */
export function getPurchaseReturn(
  id: string,
): Promise<DataResponse<PurchaseReturnDetail>> {
  return get<DataResponse<PurchaseReturnDetail>>(`/purchase-returns/${id}`);
}

/** Create a purchase return. */
export function createPurchaseReturn(
  body: PurchaseReturnCreate,
  idempotencyKey?: string,
): Promise<DataResponse<PurchaseReturnDetail>> {
  return post<DataResponse<PurchaseReturnDetail>>("/purchase-returns", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** Approve a purchase return: restock and issue the credit together. */
export function approvePurchaseReturn(
  id: string,
): Promise<DataResponse<ActionResult>> {
  return post<DataResponse<ActionResult>>(`/purchase-returns/${id}/approve`);
}

/** Reject a purchase return. A reason is required. */
export function rejectPurchaseReturn(
  id: string,
  reason: string,
): Promise<DataResponse<ActionResult>> {
  return post<DataResponse<ActionResult>>(`/purchase-returns/${id}/reject`, {
    reason,
  });
}
