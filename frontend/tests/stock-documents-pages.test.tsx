/**
 * The stock document page tests.
 *
 * These prove the three things Wave 4 changed about what the screens
 * show — and each one is a defect the mock could not fix:
 *
 * - **The adjustments page offers all five types.** The old page's
 *   filter offered four when the contract fixes **five** — it was
 *   missing `restock` (defect #14).
 * - **The transfer page can move the stock.** A transfer has two acts
 *   and the page must offer both: *dispatch* takes the quantity out of
 *   the source, *receive* puts it into the destination. The old page
 *   had no way to move stock at all.
 * - **The count page posts the count.** A count is opened, then
 *   posted; posting is what snapshots the system's quantity and writes
 *   the movements.
 *
 * The pages run against a **faked network**, not a mocked module: the
 * real API client, the real hooks and the real pages all run. What is
 * faked is the server.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import AdjustmentsPage from "@/app/(dashboard)/inventory/adjustments/page";
import TransfersPage from "@/app/(dashboard)/inventory/transfers/page";
import CountsPage from "@/app/(dashboard)/inventory/counts/page";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("[]", { status: 200 })),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A fetch that answers each path with its own body. */
function stubRoutes(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      void init;
      const url = String(input);
      const path = url.split("?")[0];

      for (const [prefix, body] of Object.entries(routes)) {
        if (path === prefix || path.endsWith(prefix)) {
          return new Response(JSON.stringify(body), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
      }

      return new Response("[]", { status: 200 });
    },
  );

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** One posted adjustment, as the server reports it. */
const ADJUSTMENT = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  adjustment_number: "ADJ-2026-0001",
  status: "posted",
  adjustment_type: "damage",
  reason_code: "damaged_in_transit",
  reason_note: null,
  location_id: "l1",
  location_name: "Main Pharmacy",
  business_date: "2026-12-08",
  total_quantity: "-5.000",
  total_value: "-125.00",
  created_by: "s1",
  approved_by: null,
  created_at: "2026-12-08T04:00:00Z",
};

/** One dispatched transfer. */
const TRANSFER = {
  id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  transfer_number: "TRF-2026-0001",
  status: "draft",
  from_location_id: "l1",
  from_location_name: "Main Pharmacy",
  to_location_id: "l2",
  to_location_name: "Downtown Branch",
  transfer_date: "2026-12-08",
  dispatched_at: null,
  received_at: null,
  total_quantity: "20.000",
  total_value: "500.00",
  notes: null,
  created_by: "s1",
  created_at: "2026-12-08T04:00:00Z",
};

/** One posted count, with a shortfall. */
const COUNT = {
  id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
  count_number: "CNT-2026-0001",
  status: "draft",
  location_id: "l1",
  location_name: "Main Pharmacy",
  count_date: "2026-12-08",
  counted_by: "s1",
  posted_by: null,
  posted_at: null,
  total_variance_quantity: "-3.000",
  total_variance_value: "-75.00",
  notes: null,
  created_at: "2026-12-08T04:00:00Z",
};

describe("the stock adjustments page", () => {
  it("offers all five adjustment types", async () => {
    stubRoutes({ "/stock-adjustments": [ADJUSTMENT] });

    render(
      <MessageProvider>
        <AdjustmentsPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("ADJ-2026-0001")).toBeTruthy();
    });

    // The type filter is a **select**, so the five types are options
    // rather than text on the page. The filter must not be the four
    // the old page carried.
    const filter = screen.getByLabelText("Type") as HTMLSelectElement;
    const values = Array.from(filter.options).map((option) => option.value);

    expect(values).toContain("addition");
    expect(values).toContain("subtraction");
    expect(values).toContain("expiry");
    expect(values).toContain("damage");
    expect(values).toContain("restock");
  });

  it("shows the adjustment the server posted, with its signed quantity", async () => {
    stubRoutes({ "/stock-adjustments": [ADJUSTMENT] });

    render(
      <MessageProvider>
        <AdjustmentsPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("ADJ-2026-0001")).toBeTruthy();
    });

    // The row is the server's document, not a placeholder. The type
    // and the reason are read from the **row**, not from the filter's
    // option list — so the assertion is scoped to the table.
    const row = screen.getByText("ADJ-2026-0001").closest("tr");
    expect(row).toBeTruthy();
    expect(row?.textContent).toContain("Damage");
    expect(row?.textContent).toContain("Damaged in transit");
    expect(row?.textContent).toContain("Main Pharmacy");

    // A damage of 5 is **negative** — the direction is the point of
    // the row, and the page shows the sign.
    expect(screen.getByText("-5.000")).toBeTruthy();
  });
});

describe("the stock transfers page", () => {
  it("offers the dispatch action on a draft transfer", async () => {
    stubRoutes({ "/stock-transfers": [TRANSFER] });

    render(
      <MessageProvider>
        <TransfersPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("TRF-2026-0001")).toBeTruthy();
    });

    // A draft transfer has moved nothing, so the only action is to
    // dispatch it.
    const dispatch = screen.getByRole("button", { name: /dispatch/i });
    expect(dispatch).toBeTruthy();
    expect(
      screen.queryByRole("button", { name: /^receive$/i }),
    ).toBeNull();
  });

  it("dispatches a transfer when the action is pressed", async () => {
    const fetchMock = stubRoutes({ "/stock-transfers": [TRANSFER] });

    render(
      <MessageProvider>
        <TransfersPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("TRF-2026-0001")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /dispatch/i }));

    // The page must actually call the endpoint — and with the
    // `Idempotency-Key` the server requires, so a double-tap cannot
    // take the stock out twice.
    await waitFor(() => {
      const posted = fetchMock.mock.calls.filter(
        (call) => String(call[0]).includes("/dispatch") && call[1]?.method === "POST",
      );
      expect(posted.length).toBeGreaterThan(0);
      expect(
        new Headers(posted[0][1]?.headers).get("Idempotency-Key"),
      ).toBeTruthy();
    });
  });

  it("offers the receive action on a dispatched transfer", async () => {
    stubRoutes({
      "/stock-transfers": [{ ...TRANSFER, status: "dispatched" }],
    });

    render(
      <MessageProvider>
        <TransfersPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("TRF-2026-0001")).toBeTruthy();
    });

    expect(screen.getByRole("button", { name: /receive/i })).toBeTruthy();
    expect(
      screen.queryByRole("button", { name: /dispatch/i }),
    ).toBeNull();
  });
});

describe("the stock counts page", () => {
  it("offers the post action on a draft count", async () => {
    stubRoutes({ "/stock-counts": [COUNT] });

    render(
      <MessageProvider>
        <CountsPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("CNT-2026-0001")).toBeTruthy();
    });

    expect(screen.getByRole("button", { name: /post/i })).toBeTruthy();
  });

  it("shows the count's variance with its sign", async () => {
    stubRoutes({ "/stock-counts": [COUNT] });

    render(
      <MessageProvider>
        <CountsPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("CNT-2026-0001")).toBeTruthy();
    });

    // A count that came up **short** is negative, and the page says
    // so rather than showing the magnitude.
    expect(screen.getByText("-3.000")).toBeTruthy();
  });

  it("posts the count when the action is pressed", async () => {
    const fetchMock = stubRoutes({ "/stock-counts": [COUNT] });

    render(
      <MessageProvider>
        <CountsPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("CNT-2026-0001")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /post/i }));

    await waitFor(() => {
      const posted = fetchMock.mock.calls.filter(
        (call) => String(call[0]).includes("/post") && call[1]?.method === "POST",
      );
      expect(posted.length).toBeGreaterThan(0);
    });
  });
});
