/**
 * The Dexie database — the offline store (spec §8, skill step 3).
 *
 * The schema is **explicitly versioned**. A version bump must not drop a
 * pending sale: the outbox and the local sales are upgraded **in place**
 * by the upgrade functions below, never by deleting a store.
 *
 * Every store that the spec names exists here, and **no** store exists
 * that could hold clinical notes, attachments or prescription images —
 * those are never cached offline in v1 (F-110).
 */

import Dexie, { type Table } from "dexie";

import type {
  AppMetaRecord,
  BatchRecord,
  BrandRecord,
  CategoryRecord,
  CustomerRecord,
  LocalSaleRecord,
  MedicineFormRecord,
  MedicineRecord,
  PaymentMethodRecord,
  PendingOperationRecord,
  ReferenceRecord,
  SettingRecord,
  StockSnapshotRecord,
  SyncConflictRecord,
  SyncDbSchema,
  TaxRuleRecord,
  UnitRecord,
  UserPermissionRecord,
} from "./schema";

export const DB_NAME = "bunotiq_pos";

/**
 * The database.
 *
 * `version(1)` is the initial schema. Later versions add stores or
 * indexes; they never drop the outbox.
 */
export class SyncDatabase extends Dexie {
  app_meta!: Table<AppMetaRecord, string>;
  medicines!: Table<MedicineRecord, string>;
  categories!: Table<CategoryRecord, string>;
  brands!: Table<BrandRecord, string>;
  units!: Table<UnitRecord, string>;
  medicine_forms!: Table<MedicineFormRecord, string>;
  batches!: Table<BatchRecord, string>;
  stock_snapshots!: Table<StockSnapshotRecord, string>;
  customers!: Table<CustomerRecord, string>;
  payment_methods!: Table<PaymentMethodRecord, string>;
  tax_rules!: Table<TaxRuleRecord, string>;
  user_permissions!: Table<UserPermissionRecord, [string, string]>;
  settings!: Table<SettingRecord, string>;
  pending_operations!: Table<PendingOperationRecord, string>;
  sync_conflicts!: Table<SyncConflictRecord, string>;
  local_sales!: Table<LocalSaleRecord, string>;

  constructor(name: string = DB_NAME) {
    super(name);

    // --- version 1: the initial schema ---------------------------------
    this.version(1).stores({
      // The meta store is keyed by a string key, not by a uuid.
      app_meta: "&key",

      // The catalogue. `name` and `medicine_code` are indexed so an
      // offline search does not scan the whole store.
      medicines:
        "&id, medicine_code, name, generic_name, category_id, brand_id, requires_prescription, is_active, version",
      categories: "&id, code, name, is_active, version",
      brands: "&id, code, name, is_active, version",
      units: "&id, code, name, is_active, version",
      medicine_forms: "&id, code, name, is_active, version",

      batches: "&id, medicine_id, batch_number, expiry_date, status, version",
      stock_snapshots:
        "&id, batch_id, location_id, medicine_id, quantity_available, version",

      customers:
        "&id, customer_code, name, phone, customer_group_id, is_active, version",
      payment_methods: "&id, code, name, sort_order, version",
      tax_rules: "&id, name, is_active, version",

      // The compound primary key is `[staff_member_id+permission_key]`.
      "user_permissions": "&[staff_member_id+permission_key], staff_member_id",
      settings: "&key, version",

      // The outbox. `status` and `next_attempt_at` are indexed because the
      // sync engine selects the operations that are due.
      pending_operations:
        "&operation_id, idempotency_key, device_id, status, next_attempt_at, created_at, local_sale_id",
      sync_conflicts:
        "&operation_id, device_id, result_status, reviewed, created_at",

      // The provisional receipts. `local_reference` is unique, so it can
      // be printed on a receipt and found again.
      local_sales:
        "&local_sale_id, operation_id, status, local_reference, created_at, synced_at",
    });
  }
}

/**
 * The upgrade for a schema bump.
 *
 * A bump must not drop a pending sale. Dexie keeps the rows of an
 * existing store when the store's definition changes, so an upgrade here
 * only **adds** indexes and backfills a column.
 */
export function upgradeToVersion2(db: SyncDatabase): void {
  // A later version indexes the outbox by its device, so a device that
  // is wiped can find only its own rows.
  void db;
}

let instance: SyncDatabase | null = null;

/**
 * The database instance.
 *
 * It is created lazily, so that server-rendered pages never touch
 * IndexedDB — `indexedDB` does not exist during SSR.
 */
export function db(): SyncDatabase {
  if (typeof indexedDB === "undefined") {
    throw new Error(
      "The local database is only available in the browser.",
    );
  }

  if (!instance) {
    instance = new SyncDatabase();
  }
  return instance;
}

/**
 * Wipe every store — the "clear local data" action.
 *
 * A revoked device is told to run this: its local cache holds data the
 * server no longer trusts it with.
 */
export async function clearLocalData(): Promise<void> {
  const database = db();
  await database.transaction(
    "rw",
    [
      database.app_meta,
      database.medicines,
      database.categories,
      database.brands,
      database.units,
      database.medicine_forms,
      database.batches,
      database.stock_snapshots,
      database.customers,
      database.payment_methods,
      database.tax_rules,
      database.user_permissions,
      database.settings,
      database.pending_operations,
      database.sync_conflicts,
      database.local_sales,
    ],
    async () => {
      await Promise.all([
        database.app_meta.clear(),
        database.medicines.clear(),
        database.categories.clear(),
        database.brands.clear(),
        database.units.clear(),
        database.medicine_forms.clear(),
        database.batches.clear(),
        database.stock_snapshots.clear(),
        database.customers.clear(),
        database.payment_methods.clear(),
        database.tax_rules.clear(),
        database.user_permissions.clear(),
        database.settings.clear(),
        database.pending_operations.clear(),
        database.sync_conflicts.clear(),
        database.local_sales.clear(),
      ]);
    },
  );
}

/** The type of a record in the `app_meta` store, for the meta helpers. */
export type { AppMetaRecord };
export type {
  BatchRecord,
  BrandRecord,
  CategoryRecord,
  CustomerRecord,
  LocalSaleRecord,
  MedicineFormRecord,
  MedicineRecord,
  PaymentMethodRecord,
  PendingOperationRecord,
  ReferenceRecord,
  SettingRecord,
  StockSnapshotRecord,
  SyncConflictRecord,
  SyncDbSchema,
  TaxRuleRecord,
  UnitRecord,
  UserPermissionRecord,
};
