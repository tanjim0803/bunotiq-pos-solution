/**
 * The sync engine (spec §8, skill steps 5 and 9).
 *
 * The engine has two halves:
 *
 * - **push** — the outbox goes to the server, in creation order, in
 *   batches. Each operation carries its own result.
 * - **pull** — the server sends what changed since the client's cursor,
 *   per resource type. The cursor moves **only after** a successful
 *   apply, so a failed apply re-delivers the same changes.
 *
 * Sync runs on app open and on return to the foreground — **not**
 * exclusively on Background Sync, whose support varies by browser and OS.
 * A "Sync now" action runs it on demand.
 */

import { db } from "@/lib/db";
import { setLastSyncAt } from "@/lib/db/meta";
import {
  OPERATION_CUSTOMER_UPSERT,
  OPERATION_STOCK_SNAPSHOT,
  type PendingOperationRecord,
} from "@/lib/db/schema";
import { ApiError, get, post } from "./api";
import {
  PUSH_BATCH_SIZE,
  counts,
  dueOperations,
  markConflict,
  markFailed,
  markRejected,
  markSynced,
  markSyncing,
} from "./outbox";

/** The resource types the client pulls (api-contracts §13.6). */
export const PULL_RESOURCES = [
  "medicines",
  "batches",
  "stock",
  "customers",
  "settings",
  "permissions",
] as const;

export type PullResource = (typeof PULL_RESOURCES)[number];

/** What the engine reports after a run. */
export type SyncReport = {
  pushed: number;
  accepted: number;
  alreadyProcessed: number;
  rejected: number;
  conflict: number;
  pulled: number;
  /** Set when the run could not reach the server at all. */
  offline: boolean;
  /** Set when the device was revoked — the caller must purge the cache. */
  revoked: boolean;
  error: string | null;
};

const EMPTY_REPORT: SyncReport = {
  pushed: 0,
  accepted: 0,
  alreadyProcessed: 0,
  rejected: 0,
  conflict: 0,
  pulled: 0,
  offline: false,
  revoked: false,
  error: null,
};

/** One operation's result, as the server sends it. */
type OperationResult = {
  operation_id: string;
  result_status: string;
  server_reference?: Record<string, unknown> | null;
  error_code?: string | null;
  error_params?: Record<string, unknown> | null;
};

type PushResponse = {
  data: {
    results: OperationResult[];
    accepted: number;
    already_processed: number;
    rejected: number;
    conflict: number;
  };
};

/**
 * Push the outbox.
 *
 * The batch is sent **in creation order**, and each operation is
 * processed by the server in **its own transaction** — one failure does
 * not block the batch.
 */
export async function push(): Promise<SyncReport> {
  const report: SyncReport = { ...EMPTY_REPORT };
  const pending = await dueOperations();

  for (let index = 0; index < pending.length; index += PUSH_BATCH_SIZE) {
    const batch = pending.slice(index, index + PUSH_BATCH_SIZE);
    if (batch.length === 0) continue;

    for (const operation of batch) {
      await markSyncing(operation.operation_id);
    }

    let response: PushResponse;
    try {
      response = await post<PushResponse>(
        "/sync/push",
        { operations: batch.map(_toWire) },
        { "Idempotency-Key": newBatchKey() },
      );
    } catch (error) {
      // The request never reached the server, or the server refused the
      // whole batch. Every operation in it goes back on the queue with
      // its backoff — nothing is lost.
      for (const operation of batch) {
        await markFailed(operation.operation_id, {
          code: error instanceof ApiError ? error.code : "unknown",
          params: error instanceof ApiError ? error.params : {},
        });
      }

      if (error instanceof ApiError && error.isRevoked) {
        report.revoked = true;
        report.error = error.code;
        return report;
      }

      report.offline = error instanceof ApiError && error.isOffline;
      report.error = error instanceof ApiError ? error.code : "unknown";
      return report;
    }

    report.pushed += batch.length;

    for (const result of response.data.results) {
      await _applyResult(result);
    }

    report.accepted += response.data.accepted;
    report.alreadyProcessed += response.data.already_processed;
    report.rejected += response.data.rejected;
    report.conflict += response.data.conflict;
  }

  return report;
}

/**
 * Apply one operation's result to the outbox.
 *
 * `accepted` and `already_processed` mark it synced — the server has
 * confirmed it. `rejected` and `conflict` make it visible to staff and
 * **never** auto-resolve it.
 */
async function _applyResult(result: OperationResult): Promise<void> {
  switch (result.result_status) {
    case "accepted":
    case "already_processed":
      await markSynced(result.operation_id, {
        result_status: result.result_status,
        server_reference: result.server_reference ?? null,
      });
      return;

    case "conflict":
      await markConflict(result.operation_id, {
        result_status: result.result_status,
        error_code: result.error_code ?? null,
        error_params: result.error_params ?? null,
      });
      return;

    case "rejected":
      await markRejected(result.operation_id, {
        result_status: result.result_status,
        error_code: result.error_code ?? null,
        error_params: result.error_params ?? null,
      });
      return;

    default:
      // An unrecognised status is **not** treated as success. The
      // operation stays in the queue, so nothing is silently lost.
      await markFailed(result.operation_id, {
        code: "sync.unknown_result_status",
        params: { result_status: result.result_status },
      });
  }
}

/** One operation in the shape the wire contract fixes. */
function _toWire(operation: PendingOperationRecord) {
  return {
    operation_id: operation.operation_id,
    operation_type: operation.operation_type,
    schema_version: operation.schema_version,
    client_created_at: operation.client_created_at,
    idempotency_key: operation.idempotency_key,
    payload_hash: operation.payload_hash,
    payload: operation.payload,
  };
}

/** The batch's idempotency key — one per push request. */
function newBatchKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `batch-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/**
 * Pull the changes since the cursor, per resource type.
 *
 * The cursor moves **only after** a successful apply. If the apply
 * throws, the cursor stays where it was and the next pull re-delivers
 * the same changes.
 */
export async function pull(): Promise<SyncReport> {
  const report: SyncReport = { ...EMPTY_REPORT };

  for (const resource of PULL_RESOURCES) {
    const cursor = await _cursorFor(resource);

    let payload: {
      data: {
        resource_type: string;
        next_cursor: number;
        records: Record<string, unknown>[];
        has_more: boolean;
      };
    };

    try {
      payload = await get("/sync/pull", { resource_type: resource, cursor });
    } catch (error) {
      if (error instanceof ApiError && error.isRevoked) {
        report.revoked = true;
        report.error = error.code;
        return report;
      }
      report.offline = error instanceof ApiError && error.isOffline;
      report.error = error instanceof ApiError ? error.code : "unknown";
      return report;
    }

    try {
      await applyRecords(resource, payload.data.records);
    } catch {
      // The apply failed. The cursor does **not** move, so the next pull
      // re-delivers these records — the safe direction to fail.
      report.error = "sync.apply_failed";
      return report;
    }

    await _setCursor(resource, payload.data.next_cursor);
    report.pulled += payload.data.records.length;
  }

  return report;
}

/**
 * Apply the pulled records to the local snapshots.
 *
 * The writes happen **before** the cursor moves, so a failed write means
 * the same records are delivered again.
 */
async function applyRecords(
  resource: PullResource,
  records: Record<string, unknown>[],
): Promise<void> {
  if (records.length === 0) return;

  const database = db();

  switch (resource) {
    case "medicines":
      await database.medicines.bulkPut(
        records as unknown as Parameters<typeof database.medicines.bulkPut>[0],
      );
      return;

    case "batches":
      await database.batches.bulkPut(
        records as unknown as Parameters<typeof database.batches.bulkPut>[0],
      );
      return;

    case "stock":
      await database.stock_snapshots.bulkPut(
        records as unknown as Parameters<
          typeof database.stock_snapshots.bulkPut
        >[0],
      );
      return;

    case "customers":
      await database.customers.bulkPut(
        records as unknown as Parameters<typeof database.customers.bulkPut>[0],
      );
      return;

    case "settings":
      await database.settings.bulkPut(
        records as unknown as Parameters<typeof database.settings.bulkPut>[0],
      );
      return;

    case "permissions":
      await database.user_permissions.bulkPut(
        records as unknown as Parameters<
          typeof database.user_permissions.bulkPut
        >[0],
      );
      return;

    default:
      return;
  }
}

/** The client's cursor for a resource type. */
async function _cursorFor(resource: PullResource): Promise<number> {
  const row = await db().app_meta.get(`cursor:${resource}`);
  if (!row || row.value === null) return 0;
  const value = Number(row.value);
  return Number.isFinite(value) && value >= 0 ? value : 0;
}

/** Record the new cursor — only after a successful apply. */
async function _setCursor(resource: PullResource, cursor: number): Promise<void> {
  await db().app_meta.put({ key: `cursor:${resource}`, value: cursor });
}

/**
 * Run a full sync: push, then pull.
 *
 * The push comes first, so the server's answer about an operation
 * reaches the client before the client pulls anything back.
 */
export async function runSync(): Promise<SyncReport> {
  const report = await push();

  if (report.revoked) return report;

  const pullReport = await pull();

  report.pulled = pullReport.pulled;
  report.offline = report.offline || pullReport.offline;
  report.revoked = pullReport.revoked;
  report.error = report.error ?? pullReport.error;

  if (!report.offline && !report.error) {
    await setLastSyncAt(new Date().toISOString());
  }

  return report;
}

/** The counts the header indicator shows. */
export async function currentCounts() {
  return counts();
}

/**
 * Whether the device is online, as the browser sees it.
 *
 * `navigator.onLine` is a hint, not a fact — it says the device has *a*
 * network, not that the server is reachable. The engine treats a
 * failed request as the real answer.
 */
export function isOnline(): boolean {
  if (typeof navigator === "undefined") return true;
  return navigator.onLine;
}

export { OPERATION_CUSTOMER_UPSERT, OPERATION_STOCK_SNAPSHOT };
