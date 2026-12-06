/**
 * The offline UI tests (spec §8 and §9, skill steps 7 and 9).
 *
 * These prove the two rules the screens exist to enforce:
 *
 * - A locally created sale is **never** presented as a completed sale.
 *   It shows *"Pending sync — provisional receipt"* and a local
 *   reference — never a server invoice number.
 * - An offline device **renders in the staff member's language**, with
 *   no network and no server round-trip.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import { ProvisionalReceipt } from "@/components/offline/provisional-receipt";
import { SyncProvider, useSync } from "@/components/offline/sync-provider";
import { db } from "@/lib/db";
import { META_KEYS, type LocalSaleRecord } from "@/lib/db/schema";
import { resetDatabase } from "./helpers";

beforeEach(async () => {
  await resetDatabase();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A local sale that has not been confirmed by the server. */
function provisionalSale(overrides: Partial<LocalSaleRecord> = {}): LocalSaleRecord {
  return {
    local_sale_id: "local-1",
    operation_id: "op-1",
    status: "pending",
    local_reference: "LOC-AB12CD",
    sale_number: null,
    server_sale_id: null,
    payload: { local_sale_id: "local-1" },
    local_grand_total: "250.00",
    server_grand_total: null,
    currency: "BDT",
    created_at: "2026-12-06T10:00:00.000Z",
    updated_at: "2026-12-06T10:00:00.000Z",
    synced_at: null,
    ...overrides,
  };
}

describe("the provisional receipt", () => {
  it("says the sale is pending sync, not complete", async () => {
    render(
      <MessageProvider>
        <ProvisionalReceipt sale={provisionalSale()} />
      </MessageProvider>,
    );

    expect(
      await screen.findByText("Pending sync — provisional receipt"),
    ).toBeTruthy();
  });

  it("shows the local reference and never an invoice number", async () => {
    render(
      <MessageProvider>
        <ProvisionalReceipt sale={provisionalSale()} />
      </MessageProvider>,
    );

    expect(await screen.findByText("LOC-AB12CD")).toBeTruthy();
    expect(screen.queryByText("INV-2026-000042")).toBeNull();
  });

  it("shows both references once the server has confirmed the sale", async () => {
    render(
      <MessageProvider>
        <ProvisionalReceipt
          sale={provisionalSale({
            status: "synced",
            sale_number: "INV-2026-000042",
            server_sale_id: "server-1",
            server_grand_total: "250.00",
            synced_at: "2026-12-06T10:05:00.000Z",
          })}
        />
      </MessageProvider>,
    );

    expect(await screen.findByText("INV-2026-000042")).toBeTruthy();
    // The local reference is kept — the trail stays auditable.
    expect(screen.getByText("LOC-AB12CD")).toBeTruthy();
    expect(
      screen.queryByText("Pending sync — provisional receipt"),
    ).toBeNull();
  });
});

describe("the locale on an offline device", () => {
  it("renders in Bangla when the device's locale is Bangla", async () => {
    await db().app_meta.put({ key: META_KEYS.locale, value: "bn" });

    render(
      <MessageProvider>
        <ProvisionalReceipt sale={provisionalSale()} />
      </MessageProvider>,
    );

    await waitFor(async () => {
      expect(
        await screen.findByText("সিঙ্কের অপেক্ষায় — প্রস্থায়িত রসিদ"),
      ).toBeTruthy();
    });
  });

  it("needs no network to render in Bangla", async () => {
    await db().app_meta.put({ key: META_KEYS.locale, value: "bn" });

    // The network is dead. The locale still comes from the local store.
    const fetchMock = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MessageProvider>
        <ProvisionalReceipt sale={provisionalSale()} />
      </MessageProvider>,
    );

    await waitFor(async () => {
      expect(
        await screen.findByText("সিঙ্কের অপেক্ষায় — প্রস্থায়িত রসিদ"),
      ).toBeTruthy();
    });

    // Nothing on this screen needed the network.
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("falls back to English when the locale is unknown", async () => {
    await db().app_meta.put({ key: META_KEYS.locale, value: "fr" });

    render(
      <MessageProvider>
        <ProvisionalReceipt sale={provisionalSale()} />
      </MessageProvider>,
    );

    expect(
      await screen.findByText("Pending sync — provisional receipt"),
    ).toBeTruthy();
  });
});

describe("the sync provider", () => {
  it("reports the pending operations in the header indicator", async () => {
    await db().app_meta.put({ key: META_KEYS.locale, value: "en" });

    await db().pending_operations.add({
      operation_id: "op-1",
      device_id: "dev-1",
      operation_type: "sale.create",
      schema_version: 1,
      client_created_at: "2026-12-06T10:00:00.000Z",
      idempotency_key: "key-1",
      payload_hash: "sha256:abc",
      payload: {},
      status: "pending",
      attempts: 0,
      next_attempt_at: null,
      result_status: null,
      error_code: null,
      error_params: null,
      server_reference: null,
      local_sale_id: null,
      created_at: "2026-12-06T10:00:00.000Z",
      updated_at: "2026-12-06T10:00:00.000Z",
    });

    let counts: number | null = null;

    function Probe() {
      const { counts: syncCounts } = useSync();
      counts = syncCounts.pending;
      return null;
    }

    render(
      <MessageProvider>
        <SyncProvider>
          <Probe />
        </SyncProvider>
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(counts).toBe(1);
    });
  });
});
