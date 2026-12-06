/**
 * The test helpers.
 *
 * The offline tests drive the real modules — the real Dexie database, the
 * real outbox, the real sync engine — against a **faked** network. What
 * is faked is the server, never the client logic: the outbox, the
 * idempotency key, the payload hash and the receipt all run exactly as
 * they do in a browser.
 */

import { vi } from "vitest";
import { db } from "@/lib/db";
import { META_KEYS } from "@/lib/db/schema";
import type { LocalCart } from "@/lib/offline/local-sale";

/** A cart a cashier could have rung up offline. */
export const SAMPLE_CART: LocalCart = {
  items: [
    {
      medicine_id: "11111111-1111-4111-8111-111111111111",
      batch_id: "22222222-2222-4222-8222-222222222222",
      quantity: "2.000",
      unit_id: "33333333-3333-4333-8333-333333333333",
      discount_percent: "0.0000",
    },
  ],
  payments: [
    {
      payment_method_id: "44444444-4444-4444-8444-444444444444",
      amount: "250.00",
      reference_number: "MOB-0001",
    },
  ],
  customer_id: null,
  location_id: "55555555-5555-4555-8555-555555555555",
  cash_register_session_id: null,
  invoice_discount_amount: "0.00",
  local_grand_total: "250.00",
  currency: "BDT",
};

/** The server's answer for one accepted sale. */
export const ACCEPTED_RESULT = {
  operation_id: "",
  result_status: "accepted",
  server_reference: {
    sale_id: "66666666-6666-4666-8666-666666666666",
    sale_number: "INV-2026-000042",
    grand_total: "250.00",
  },
};

/** One push response. */
export function pushResponse(
  results: Record<string, unknown>[],
  overrides: Record<string, unknown> = {},
) {
  return {
    data: {
      results,
      accepted: results.filter((r) => r.result_status === "accepted").length,
      already_processed: results.filter(
        (r) => r.result_status === "already_processed",
      ).length,
      rejected: results.filter((r) => r.result_status === "rejected").length,
      conflict: results.filter((r) => r.result_status === "conflict").length,
      ...overrides,
    },
  };
}

/** An empty pull response. */
export function pullResponse(resourceType: string, nextCursor = 0) {
  return {
    data: {
      resource_type: resourceType,
      next_cursor: nextCursor,
      records: [],
      has_more: false,
    },
  };
}

/**
 * Install a `fetch` fake.
 *
 * `push` answers the sync push endpoint; `pull` answers the pull
 * endpoint. `offline` makes every request fail the way a dead network
 * does.
 */
export function installFetch(options: {
  offline?: boolean;
  push?: (operations: Record<string, unknown>[]) => unknown;
}) {
  const calls: { url: string; body: unknown }[] = [];

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    let body: unknown = null;
    try {
      body = init?.body ? JSON.parse(String(init.body)) : null;
    } catch {
      body = null;
    }
    calls.push({ url, body });

    if (options.offline) {
      throw new TypeError("Failed to fetch");
    }

    const json = (payload: unknown) =>
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });

    if (url.includes("/sync/push")) {
      const operations =
        (body as { operations?: Record<string, unknown>[] })?.operations ?? [];
      return json(options.push ? options.push(operations) : pushResponse([]));
    }

    if (url.includes("/sync/pull")) {
      const resourceType = new URL(url, "http://localhost").searchParams.get(
        "resource_type",
      );
      return json(pullResponse(resourceType ?? "medicines"));
    }

    if (url.includes("/sync/status")) {
      return json({ data: { counts: {} } });
    }

    return json({ data: {} });
  });

  vi.stubGlobal("fetch", fetchMock);

  return { fetchMock, calls };
}

/** Empty the local database between tests. */
export async function resetDatabase(): Promise<void> {
  await db().delete();
  await db().open();
}

/** Register the device, so the outbox attributes operations to it. */
export async function registerDevice(
  deviceId = "dev-0001",
  deviceKey = "key-0001",
): Promise<void> {
  await db().app_meta.bulkPut([
    { key: META_KEYS.deviceId, value: deviceId },
    { key: META_KEYS.deviceKey, value: deviceKey },
    { key: META_KEYS.offlineEnabled, value: "true" },
    { key: META_KEYS.deviceStatus, value: "active" },
  ]);
}
