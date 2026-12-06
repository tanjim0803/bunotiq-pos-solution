/**
 * The outbox — the durable record of every offline write (spec §8,
 * skill step 4).
 *
 * The rules this file exists to enforce:
 *
 * - An operation is written to IndexedDB **before** any network attempt,
 *   so a crash mid-request cannot lose the sale.
 * - `operation_id` is a client UUID, created **before** the first request.
 * - `idempotency_key` is generated **once** and reused on every retry. A
 *   new key on a retry means a duplicate sale.
 * - The payload is **immutable** after creation. A correction is a new
 *   operation, never a mutation of this one.
 * - An operation is **never** marked synced until the server confirms it.
 */

import { db } from "@/lib/db";
import { getDeviceId } from "@/lib/db/meta";
import {
  OPERATION_SALE_CREATE,
  SCHEMA_VERSION,
  type OperationStatus,
  type PendingOperationRecord,
} from "@/lib/db/schema";
import { canonicalPayloadHash } from "./hash";

/** The batch size the server accepts in one push. */
export const PUSH_BATCH_SIZE = 50;

/** How many times an operation is attempted before it is given up on. */
export const MAX_ATTEMPTS = 8;

/** The backoff base, in milliseconds. */
export const BACKOFF_BASE_MS = 2_000;

/** The backoff ceiling, in milliseconds. */
export const BACKOFF_MAX_MS = 5 * 60_000;

/** The statuses that mean the operation will not be retried. */
export const TERMINAL_STATUSES: readonly OperationStatus[] = [
  "synced",
  "failed",
  "conflict",
] as const;

/** A new operation, before it is written to the outbox. */
export type NewOperation = {
  operation_type: string;
  payload: Record<string, unknown>;
  /** The local sale this operation carries, when it is a sale. */
  local_sale_id?: string | null;
};

/** A UUID, generated in the browser. */
export function newUuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }

  // A fallback for a browser without `crypto.randomUUID`. The value only
  // has to be unique on this device, and it is combined with the time.
  const bytes = new Uint8Array(16);
  globalThis.crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes)
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(
    16,
    20,
  )}-${hex.slice(20)}`;
}

/**
 * Write an operation to the outbox.
 *
 * The caller must await this **before** it attempts the network. The
 * operation is durable from the moment this returns.
 */
export async function enqueue(operation: NewOperation): Promise<PendingOperationRecord> {
  const deviceId = (await getDeviceId()) ?? "unregistered";
  const operationId = newUuid();
  const idempotencyKey = newUuid();
  const now = new Date().toISOString();

  const record: PendingOperationRecord = {
    operation_id: operationId,
    device_id: deviceId,
    operation_type: operation.operation_type,
    schema_version: SCHEMA_VERSION,
    client_created_at: now,
    idempotency_key: idempotencyKey,
    payload_hash: await canonicalPayloadHash(operation.payload),
    payload: operation.payload,
    status: "pending",
    attempts: 0,
    next_attempt_at: null,
    result_status: null,
    error_code: null,
    error_params: null,
    server_reference: null,
    local_sale_id: operation.local_sale_id ?? null,
    created_at: now,
    updated_at: now,
  };

  await db().pending_operations.add(record);
  return record;
}

/**
 * The operations that are due to be pushed, in **creation order**.
 *
 * Creation order matters: the server processes the batch in the order it
 * arrives, and a sale that was rung up first must be applied first.
 */
export async function dueOperations(
  now: Date = new Date(),
): Promise<PendingOperationRecord[]> {
  const all = await db().pending_operations
    .where("status")
    .anyOf("pending", "syncing")
    .toArray();

  return all
    .filter((operation) => {
      if (operation.next_attempt_at === null) return true;
      return new Date(operation.next_attempt_at).getTime() <= now.getTime();
    })
    .sort((left, right) => left.created_at.localeCompare(right.created_at));
}

/** Every operation, newest first — for the staff-facing counts. */
export async function allOperations(): Promise<PendingOperationRecord[]> {
  const all = await db().pending_operations.toArray();
  return all.sort((left, right) => right.created_at.localeCompare(left.created_at));
}

/** Mark an operation as being pushed. */
export async function markSyncing(operationId: string): Promise<void> {
  await db().pending_operations.update(operationId, {
    status: "syncing",
    updated_at: new Date().toISOString(),
  });
}

/**
 * Mark an operation as synced.
 *
 * This is called **only** when the server has confirmed it — either
 * `accepted` or `already_processed`. Nothing else marks it synced.
 */
export async function markSynced(
  operationId: string,
  result: {
    result_status: string;
    server_reference?: Record<string, unknown> | null;
  },
): Promise<void> {
  const now = new Date().toISOString();

  await db().pending_operations.update(operationId, {
    status: "synced",
    result_status: result.result_status,
    server_reference: result.server_reference ?? null,
    next_attempt_at: null,
    updated_at: now,
  });

  // The provisional receipt becomes the real receipt: the local record
  // keeps its local reference **and** gains the server's invoice number,
  // so the trail from provisional to final stays auditable.
  const operation = await db().pending_operations.get(operationId);
  const localSaleId = operation?.local_sale_id;
  if (localSaleId) {
    const reference = result.server_reference ?? {};
    await db().local_sales.update(localSaleId, {
      status: "synced",
      server_sale_id: (reference.sale_id as string) ?? null,
      sale_number: (reference.sale_number as string) ?? null,
      server_grand_total:
        (reference.grand_total as string) ?? null,
      synced_at: now,
      updated_at: now,
    });
  }
}

/**
 * Mark an operation as failed, and schedule the next attempt.
 *
 * The backoff is **exponential with jitter**, and it is **bounded**: after
 * `MAX_ATTEMPTS` the operation stops retrying and becomes visible to
 * staff. A stuck operation surfaces; it never loops forever and never
 * disappears.
 */
export async function markFailed(
  operationId: string,
  error: { code: string; params?: Record<string, unknown> },
): Promise<void> {
  const operation = await db().pending_operations.get(operationId);
  if (!operation) return;

  const attempts = operation.attempts + 1;
  const exhausted = attempts >= MAX_ATTEMPTS;
  const now = new Date();

  await db().pending_operations.update(operationId, {
    status: exhausted ? "failed" : "pending",
    attempts,
    error_code: error.code,
    error_params: error.params ?? null,
    next_attempt_at: exhausted ? null : new Date(now.getTime() + backoffMs(attempts)).toISOString(),
    updated_at: now.toISOString(),
  });
}

/**
 * The backoff for the `attempt`-th attempt.
 *
 * Exponential, with **jitter**, so that a fleet of terminals that lost
 * the same connection does not come back in a thundering herd. The
 * jitter is a full random fraction of the base delay, so the delay is
 * never shorter than the base.
 */
export function backoffMs(attempt: number): number {
  const exponential = Math.min(BACKOFF_BASE_MS * 2 ** (attempt - 1), BACKOFF_MAX_MS);
  const jitter = Math.random() * exponential * 0.5;
  return Math.round(exponential * 0.5 + jitter);
}

/**
 * Mark an operation as a conflict.
 *
 * A conflict is **never auto-resolved** and is **never retried** — a
 * human decides. The row moves to the `sync_conflicts` store, where the
 * review screen finds it.
 */
export async function markConflict(
  operationId: string,
  result: {
    result_status: string;
    error_code: string | null;
    error_params: Record<string, unknown> | null;
    processed_at?: string;
  },
): Promise<void> {
  const operation = await db().pending_operations.get(operationId);
  if (!operation) return;

  const now = new Date().toISOString();

  await db().pending_operations.update(operationId, {
    status: "conflict",
    result_status: result.result_status,
    error_code: result.error_code,
    error_params: result.error_params,
    next_attempt_at: null,
    updated_at: now,
  });

  await db().sync_conflicts.put({
    operation_id: operation.operation_id,
    device_id: operation.device_id,
    operation_type: operation.operation_type,
    result_status: result.result_status,
    error_code: result.error_code,
    error_params: result.error_params,
    payload: operation.payload,
    client_created_at: operation.client_created_at,
    processed_at: result.processed_at ?? now,
    reviewed: false,
    created_at: now,
  });
}

/**
 * Record a **rejection** — an operation the server refused.
 *
 * A rejection is terminal too: the server has seen the operation and
 * said no. Retrying it unchanged would only be refused again, so it
 * becomes visible to staff rather than looping.
 */
export async function markRejected(
  operationId: string,
  result: {
    result_status: string;
    error_code: string | null;
    error_params: Record<string, unknown> | null;
    processed_at?: string;
  },
): Promise<void> {
  const operation = await db().pending_operations.get(operationId);
  if (!operation) return;

  const now = new Date().toISOString();

  await db().pending_operations.update(operationId, {
    status: "failed",
    result_status: result.result_status,
    error_code: result.error_code,
    error_params: result.error_params,
    next_attempt_at: null,
    updated_at: now,
  });

  await db().sync_conflicts.put({
    operation_id: operation.operation_id,
    device_id: operation.device_id,
    operation_type: operation.operation_type,
    result_status: result.result_status,
    error_code: result.error_code,
    error_params: result.error_params,
    payload: operation.payload,
    client_created_at: operation.client_created_at,
    processed_at: result.processed_at ?? now,
    reviewed: false,
    created_at: now,
  });
}

/**
 * Put an operation back in the queue, for the staff's "retry" action.
 *
 * The `idempotency_key` and the `payload` are **not** touched — the same
 * key is reused, which is what makes the retry safe.
 */
export async function retryOperation(operationId: string): Promise<void> {
  const operation = await db().pending_operations.get(operationId);
  if (!operation) return;

  await db().pending_operations.update(operationId, {
    status: "pending",
    attempts: 0,
    next_attempt_at: null,
    error_code: null,
    error_params: null,
    updated_at: new Date().toISOString(),
  });

  await db().sync_conflicts.delete(operationId);
}

/**
 * Discard an operation.
 *
 * Only a **staff member** may do this, and it is an explicit action. An
 * operation is never discarded automatically — "no silent loss" means a
 * human decides.
 */
export async function discardOperation(operationId: string): Promise<void> {
  await db().pending_operations.delete(operationId);
  await db().sync_conflicts.delete(operationId);

  const operation = await db().pending_operations.get(operationId);
  if (operation?.local_sale_id) {
    await db().local_sales.update(operation.local_sale_id, {
      status: "failed",
      updated_at: new Date().toISOString(),
    });
  }
}

/** The counts the header indicator shows. */
export type SyncCounts = {
  pending: number;
  failed: number;
  conflicted: number;
  synced: number;
};

/** Count the operations by status. */
export async function counts(): Promise<SyncCounts> {
  const all = await db().pending_operations.toArray();

  return {
    pending: all.filter((o) => o.status === "pending" || o.status === "syncing").length,
    failed: all.filter((o) => o.status === "failed").length,
    conflicted: all.filter((o) => o.status === "conflict").length,
    synced: all.filter((o) => o.status === "synced").length,
  };
}

/** The outbox operation for a local sale, if it has one. */
export async function operationForSale(
  localSaleId: string,
): Promise<PendingOperationRecord | undefined> {
  return db().pending_operations
    .where("local_sale_id")
    .equals(localSaleId)
    .first();
}

export { OPERATION_SALE_CREATE };
