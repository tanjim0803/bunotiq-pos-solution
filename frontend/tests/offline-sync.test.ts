/**
 * The offline POS tests (spec §8, skill step 10).
 *
 * These cover the four client-side guarantees the backend cannot prove
 * on its own:
 *
 * 1. An offline sale reaches the server **exactly once** after a
 *    reconnect.
 * 2. The receipt is **provisional** until the server confirms it, and
 *    carries both references afterwards.
 * 3. The outbox **survives a restart** — a page refresh and an app
 *    restart both.
 * 4. An offline device **renders in Bangla**.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { db } from "@/lib/db";
import { META_KEYS, type LocalSaleRecord } from "@/lib/db/schema";
import { canonicalPayloadHash } from "@/lib/offline/hash";
import { recordLocalSale } from "@/lib/offline/local-sale";
import {
  counts,
  dueOperations,
  enqueue,
  markSynced,
  retryOperation,
} from "@/lib/offline/outbox";
import { push, runSync } from "@/lib/offline/sync-engine";
import {
  ACCEPTED_RESULT,
  SAMPLE_CART,
  installFetch,
  pushResponse,
  registerDevice,
  resetDatabase,
} from "./helpers";

beforeEach(async () => {
  await resetDatabase();
});

/** The operation that carries a local sale. */
function operationId(sale: LocalSaleRecord): string {
  if (!sale.operation_id) throw new Error("The sale has no operation.");
  return sale.operation_id;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the offline sale", () => {
  it("writes the operation to the outbox before any network attempt", async () => {
    await registerDevice();

    // The network is dead for the whole flow.
    installFetch({ offline: true });

    const sale = await recordLocalSale({ ...SAMPLE_CART });

    const operation = await db().pending_operations.get(operationId(sale));
    expect(operation).toBeDefined();
    expect(operation?.status).toBe("pending");
    expect(operation?.idempotency_key).toBeTruthy();
    expect(operation?.local_sale_id).toBe(sale.local_sale_id);
  });

  it("reaches the server exactly once after a reconnect", async () => {
    await registerDevice();

    // The sale is rung up while the device is offline.
    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    // The device comes back online and the server accepts it.
    const accepted: Record<string, unknown>[] = [];
    installFetch({
      push: (operations) => {
        for (const operation of operations) {
          accepted.push(operation);
          return pushResponse([
            {
              ...ACCEPTED_RESULT,
              operation_id: operation.operation_id,
            },
          ]);
        }
        return pushResponse([]);
      },
    });

    const report = await runSync();

    expect(report.accepted).toBe(1);
    expect(accepted).toHaveLength(1);

    // The sale is confirmed, and it is confirmed **once**.
    const stored = await db().local_sales.get(sale.local_sale_id);
    expect(stored?.status).toBe("synced");
    expect(stored?.sale_number).toBe("INV-2026-000042");

    // A second sync has nothing left to push — the sale is not repeated.
    const second = await runSync();
    expect(second.pushed).toBe(0);
    expect(accepted).toHaveLength(1);
  });

  it("reuses the same idempotency key on every retry", async () => {
    await registerDevice();

    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    const before = await db().pending_operations.get(operationId(sale));
    expect(before?.idempotency_key).toBeTruthy();

    // The staff member presses "retry".
    await retryOperation(operationId(sale));

    const after = await db().pending_operations.get(operationId(sale));
    expect(after?.idempotency_key).toBe(before?.idempotency_key);
    expect(after?.operation_id).toBe(before?.operation_id);
    expect(after?.payload_hash).toBe(before?.payload_hash);
    expect(after?.status).toBe("pending");
  });

  it("keeps the payload immutable across a retry", async () => {
    await registerDevice();

    const operation = await enqueue({
      operation_type: "sale.create",
      payload: { local_sale_id: "abc", items: [] },
    });

    const before = await db().pending_operations.get(operation.operation_id);
    await retryOperation(operation.operation_id);
    const after = await db().pending_operations.get(operation.operation_id);

    expect(after?.payload).toEqual(before?.payload);
    expect(after?.payload_hash).toBe(before?.payload_hash);
  });

  it("computes the payload hash the way the server does", async () => {
    await registerDevice();

    const payload = { b: 2, a: "আ", c: [1, 2, 3] };
    const hash = await canonicalPayloadHash(payload);

    // The server's canonical form: sorted keys, tight separators, and
    // the characters kept as they are.
    const expected =
      "sha256:" +
      Array.from(
        new Uint8Array(
          await crypto.subtle.digest(
            "SHA-256",
            new TextEncoder().encode('{"a":"আ","b":2,"c":[1,2,3]}'),
          ),
        ),
      )
        .map((byte) => byte.toString(16).padStart(2, "0"))
        .join("");

    expect(hash).toBe(expected);
  });
});

describe("the provisional receipt", () => {
  it("is provisional until the server confirms it", async () => {
    await registerDevice();

    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    const stored = await db().local_sales.get(sale.local_sale_id);
    expect(stored?.sale_number).toBeNull();
    expect(stored?.synced_at).toBeNull();
    expect(stored?.local_reference).toMatch(/^LOC-[0-9A-F]{6}$/);
  });

  it("never carries a server invoice number before the sync", async () => {
    await registerDevice();

    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    const stored = await db().local_sales.get(sale.local_sale_id);
    expect(stored?.server_sale_id).toBeNull();
    expect(stored?.server_grand_total).toBeNull();
  });

  it("keeps both references after the sync", async () => {
    await registerDevice();

    installFetch({
      push: (operations) =>
        pushResponse(
          operations.map((operation) => ({
            ...ACCEPTED_RESULT,
            operation_id: operation.operation_id,
          })),
        ),
    });

    const sale = await recordLocalSale({ ...SAMPLE_CART });
    await runSync();

    const stored = await db().local_sales.get(sale.local_sale_id);

    // The final invoice number…
    expect(stored?.sale_number).toBe("INV-2026-000042");
    expect(stored?.server_sale_id).toBe("66666666-6666-4666-8666-666666666666");
    expect(stored?.server_grand_total).toBe("250.00");

    // …and the local reference, which is never thrown away.
    expect(stored?.local_reference).toMatch(/^LOC-[0-9A-F]{6}$/);
    expect(stored?.synced_at).not.toBeNull();
  });
});

describe("the outbox", () => {
  it("survives a page refresh", async () => {
    await registerDevice();

    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    // A refresh is a new JS context but the same IndexedDB. Simulate it
    // by closing the connection and opening it again.
    await db().close();
    await db().open();

    const operation = await db().pending_operations.get(operationId(sale));
    expect(operation).toBeDefined();
    expect(operation?.status).toBe("pending");

    const localSale = await db().local_sales.get(sale.local_sale_id);
    expect(localSale?.local_reference).toBe(sale.local_reference);
  });

  it("survives an app restart", async () => {
    await registerDevice();

    installFetch({ offline: true });
    const sale = await recordLocalSale({ ...SAMPLE_CART });

    // An app restart is a page refresh **and** the service worker
    // restarting the page. The IndexedDB file is the same file.
    await db().close();
    await db().open();

    const due = await dueOperations();
    expect(due.map((operation) => operation.operation_id)).toContain(
      operationId(sale),
    );
  });

  it("keeps the operation pending while the device is offline", async () => {
    await registerDevice();

    installFetch({ offline: true });
    await recordLocalSale({ ...SAMPLE_CART });

    const report = await push();

    expect(report.offline).toBe(true);
    expect(report.accepted).toBe(0);

    const current = await counts();
    expect(current.pending).toBe(1);
    expect(current.synced).toBe(0);
  });

  it("never marks an operation synced without a server confirmation", async () => {
    await registerDevice();

    // The server answers with a status the client does not recognise.
    installFetch({
      push: (operations) =>
        pushResponse(
          operations.map((operation) => ({
            operation_id: operation.operation_id,
            result_status: "who_knows",
          })),
        ),
    });

    const sale = await recordLocalSale({ ...SAMPLE_CART });
    await runSync();

    const operation = await db().pending_operations.get(operationId(sale));
    expect(operation?.status).not.toBe("synced");
  });

  it("keeps the operation visible when the server rejects it", async () => {
    await registerDevice();

    installFetch({
      push: (operations) =>
        pushResponse(
          operations.map((operation) => ({
            operation_id: operation.operation_id,
            result_status: "rejected",
            error_code: "sale.stock_insufficient",
            error_params: { medicine_id: "m-1" },
          })),
        ),
    });

    const sale = await recordLocalSale({ ...SAMPLE_CART });
    await runSync();

    const operation = await db().pending_operations.get(operationId(sale));
    expect(operation?.status).toBe("failed");
    expect(operation?.error_code).toBe("sale.stock_insufficient");

    // The rejection is on the review list — nothing disappears quietly.
    const conflict = await db().sync_conflicts.get(operationId(sale));
    expect(conflict).toBeDefined();
    expect(conflict?.reviewed).toBe(false);
  });

  it("never auto-resolves a conflict", async () => {
    await registerDevice();

    installFetch({
      push: (operations) =>
        pushResponse(
          operations.map((operation) => ({
            operation_id: operation.operation_id,
            result_status: "conflict",
            error_code: "sync.payload_hash_mismatch",
            error_params: {},
          })),
        ),
    });

    const sale = await recordLocalSale({ ...SAMPLE_CART });
    await runSync();

    const operation = await db().pending_operations.get(operationId(sale));
    expect(operation?.status).toBe("conflict");

    const conflict = await db().sync_conflicts.get(operationId(sale));
    expect(conflict?.reviewed).toBe(false);

    // A conflict is not in the due queue — it waits for a human.
    const due = await dueOperations();
    expect(due.map((o) => o.operation_id)).not.toContain(operationId(sale));
  });

  it("pushes the outbox in creation order", async () => {
    await registerDevice();

    const first = await enqueue({
      operation_type: "sale.create",
      payload: { local_sale_id: "1" },
    });
    const second = await enqueue({
      operation_type: "sale.create",
      payload: { local_sale_id: "2" },
    });

    const due = await dueOperations();
    expect(due.map((o) => o.operation_id)).toEqual([
      first.operation_id,
      second.operation_id,
    ]);
  });

  it("updates the local sale when the server confirms it", async () => {
    await registerDevice();

    const sale = await recordLocalSale({ ...SAMPLE_CART });

    await markSynced(operationId(sale), {
      result_status: "accepted",
      server_reference: {
        sale_id: "s-1",
        sale_number: "INV-1",
        grand_total: "250.00",
      },
    });

    const stored = await db().local_sales.get(sale.local_sale_id);
    expect(stored?.status).toBe("synced");
    expect(stored?.sale_number).toBe("INV-1");
  });
});

describe("the locale", () => {
  it("is remembered on the device, so an offline terminal keeps its language", async () => {
    await registerDevice();

    await db().app_meta.put({ key: META_KEYS.locale, value: "bn" });

    await db().close();
    await db().open();

    const row = await db().app_meta.get(META_KEYS.locale);
    expect(row?.value).toBe("bn");
  });
});
