/**
 * The IndexedDB stores — the local database (spec §8, skill step 3).
 *
 * The local database is **not** a second PostgreSQL database. It holds
 * only what the offline workflows need:
 *
 * | Store | Purpose |
 * | --- | --- |
 * | `app_meta` | Schema version, device id, active locale, last sync |
 * | `medicines` | Cached medicine catalogue |
 * | `categories`, `brands`, `units`, `medicine_forms` | Reference data |
 * | `batches` | Last-synced batch snapshots |
 * | `stock_snapshots` | Last-synced stock by batch and location |
 * | `customers` | Authorised cached customer data only |
 * | `payment_methods` | Cached tender configuration |
 * | `tax_rules` | Cached tax rules |
 * | `user_permissions` | Last-synced permission snapshot |
 * | `settings` | Cached business settings (reads only) |
 * | `pending_operations` | The outbox |
 * | `sync_conflicts` | Operations needing human review |
 * | `local_sales` | Locally created sales and provisional receipts |
 *
 * **No PHI beyond the documented minimum is cached.** Patient clinical
 * notes, attachments and prescription images are never cached offline in
 * v1 (F-110), and no store exists that could hold them.
 */

/** The status an outbox operation may be in (spec §8, "The outbox"). */
export type OperationStatus =
  | "pending"
  | "syncing"
  | "synced"
  | "failed"
  | "conflict";

export const OPERATION_STATUSES: readonly OperationStatus[] = [
  "pending",
  "syncing",
  "synced",
  "failed",
  "conflict",
] as const;

/** The operation types the server understands. */
export const OPERATION_SALE_CREATE = "sale.create";
export const OPERATION_CUSTOMER_UPSERT = "customer.upsert";
export const OPERATION_STOCK_SNAPSHOT = "stock.snapshot";

/** The payload schema version this client writes. */
export const SCHEMA_VERSION = 1;

/** The keys the `app_meta` store holds. */
export const META_KEYS = {
  schemaVersion: "schema_version",
  deviceId: "device_id",
  deviceKey: "device_key",
  locale: "locale",
  lastSyncAt: "last_sync_at",
  lastPullAt: "last_pull_at",
  offlineEnabled: "offline_enabled",
  deviceStatus: "device_status",
} as const;

/** One `app_meta` row. */
export type AppMetaRecord = {
  key: string;
  value: string | number | boolean | null;
};

/** A cached medicine. */
export type MedicineRecord = {
  id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
  manufacturer: string | null;
  category_id: string | null;
  brand_id: string | null;
  base_unit_id: string;
  sale_unit_id: string;
  pack_size: number;
  default_selling_price: string;
  default_mrp: string | null;
  requires_prescription: boolean;
  is_active: boolean;
  /** The server's version, used to order the pull cursor. */
  version: number;
  updated_at: string;
};

/** A cached category, brand, unit or medicine form. */
export type ReferenceRecord = {
  id: string;
  code: string;
  name: string;
  /** Whether the row is active — inactive rows are not sold. */
  is_active: boolean;
  version: number;
  updated_at: string;
};

export type CategoryRecord = ReferenceRecord & { parent_id: string | null };
export type BrandRecord = ReferenceRecord;
export type UnitRecord = ReferenceRecord & { base_unit: boolean };
export type MedicineFormRecord = ReferenceRecord;

/** A last-synced batch snapshot — expiry and cost, for offline display. */
export type BatchRecord = {
  id: string;
  medicine_id: string;
  batch_number: string;
  expiry_date: string;
  unit_cost: string;
  selling_price: string;
  mrp: string | null;
  status: string;
  version: number;
  updated_at: string;
};

/** A last-synced stock snapshot, per batch and location. */
export type StockSnapshotRecord = {
  /** `${batch_id}:${location_id}` — the natural key. */
  id: string;
  batch_id: string;
  location_id: string;
  medicine_id: string;
  quantity_on_hand: string;
  quantity_reserved: string;
  quantity_available: string;
  version: number;
  updated_at: string;
};

/** A cached customer — the documented minimum, no clinical data. */
export type CustomerRecord = {
  id: string;
  customer_code: string;
  name: string;
  phone: string | null;
  customer_group_id: string | null;
  credit_limit: string;
  balance: string;
  is_active: boolean;
  version: number;
  updated_at: string;
};

/** A cached tender. */
export type PaymentMethodRecord = {
  id: string;
  code: string;
  name: string;
  is_cash: boolean;
  is_credit: boolean;
  requires_reference: boolean;
  is_online: boolean;
  sort_order: number;
  version: number;
};

/** A cached tax rule. */
export type TaxRuleRecord = {
  id: string;
  name: string;
  rate: string;
  is_active: boolean;
  version: number;
};

/** The last-synced permission snapshot, for offline authorisation. */
export type UserPermissionRecord = {
  /** The staff member the permissions belong to. */
  staff_member_id: string;
  permission_key: string;
  granted_at: string;
};

/** A cached business setting. */
export type SettingRecord = {
  key: string;
  value: string | null;
  version: number;
};

/** One outbox operation — the durable record of an offline write. */
export type PendingOperationRecord = {
  /** The client-generated operation id. Created before the first request. */
  operation_id: string;
  device_id: string;
  operation_type: string;
  schema_version: number;
  /** The business time — when the cashier made the sale, not when it synced. */
  client_created_at: string;
  /** Generated once and **reused on every retry**. */
  idempotency_key: string;
  /** SHA-256 over the canonical payload. */
  payload_hash: string;
  /**
   * The immutable payload.
   *
   * It is written once and never edited — a correction is a **new**
   * operation, never a mutation of this one.
   */
  payload: Record<string, unknown>;
  status: OperationStatus;
  /** How many times the push has been attempted. */
  attempts: number;
  /** When the next attempt is due — for the exponential backoff. */
  next_attempt_at: string | null;
  /** The server's answer, once it has answered. */
  result_status: string | null;
  error_code: string | null;
  error_params: Record<string, unknown> | null;
  server_reference: Record<string, unknown> | null;
  /** The local sale this operation belongs to, when it is a sale. */
  local_sale_id: string | null;
  created_at: string;
  updated_at: string;
};

/** An operation that a human has to look at. */
export type SyncConflictRecord = {
  /** The operation id — the same id the outbox row carries. */
  operation_id: string;
  device_id: string;
  operation_type: string;
  result_status: string;
  error_code: string | null;
  error_params: Record<string, unknown> | null;
  payload: Record<string, unknown>;
  client_created_at: string;
  processed_at: string;
  /** Whether a manager has looked at it. */
  reviewed: boolean;
  created_at: string;
};

/** A locally created sale — the provisional receipt. */
export type LocalSaleRecord = {
  /** The client-generated sale id. The offline duplicate guard. */
  local_sale_id: string;
  /** The operation that carries this sale to the server. */
  operation_id: string | null;
  status: OperationStatus;
  /** The local reference printed on the provisional receipt. */
  local_reference: string;
  /** The server's final invoice number — null until the sale syncs. */
  sale_number: string | null;
  server_sale_id: string | null;
  payload: Record<string, unknown>;
  /** What the cashier saw — the grand total as computed locally. */
  local_grand_total: string;
  /** The server's authoritative grand total — null until the sale syncs. */
  server_grand_total: string | null;
  currency: string;
  created_at: string;
  updated_at: string;
  synced_at: string | null;
};

/** Every store, mapped to its row type. */
export interface SyncDbSchema {
  app_meta: AppMetaRecord;
  medicines: MedicineRecord;
  categories: CategoryRecord;
  brands: BrandRecord;
  units: UnitRecord;
  medicine_forms: MedicineFormRecord;
  batches: BatchRecord;
  stock_snapshots: StockSnapshotRecord;
  customers: CustomerRecord;
  payment_methods: PaymentMethodRecord;
  tax_rules: TaxRuleRecord;
  user_permissions: UserPermissionRecord;
  settings: SettingRecord;
  pending_operations: PendingOperationRecord;
  sync_conflicts: SyncConflictRecord;
  local_sales: LocalSaleRecord;
}
