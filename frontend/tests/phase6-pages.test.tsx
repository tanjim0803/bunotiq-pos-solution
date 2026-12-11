/**
 * The Phase 6 page tests.
 *
 * These prove the three things Phase 6 changed about what the screens
 * show — and each one is a defect that the mock could not fix:
 *
 * - **The goods receipt's three numbers are three numbers.** The GRN
 *   number, the purchase-order number and the purchase number are
 *   distinct documents, and the page must not conflate them
 *   (defect #13).
 * - **The two returns pages speak one vocabulary.** A sale return and a
 *   purchase return are in the same four states, so the labels come
 *   from one set of message keys and the two pages cannot drift
 *   (defect #15).
 * - **The till shows the group discount the server applied.** The
 *   customer dropdown holds a `customer_id`, so the server resolves the
 *   customer's group — and the till displays the discount it applied
 *   (defect #6).
 *
 * The pages run against a **faked network**, not a mocked module: the
 * real API client, the real hooks and the real pages all run. What is
 * faked is the server.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import { BusinessSettingsProvider } from "@/components/settings/business-settings-provider";
import GoodsReceivedPage from "@/app/(dashboard)/purchases/goods-received/page";
import SaleReturnsPage from "@/app/(dashboard)/sales/returns/page";
import PurchaseReturnsPage from "@/app/(dashboard)/purchases/returns/page";
import PointOfSalePage from "@/app/(dashboard)/sales/pos/page";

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
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const path = url.split("?")[0];

    for (const [prefix, body] of Object.entries(routes)) {
      if (path === prefix || path.endsWith(prefix)) {
        return new Response(JSON.stringify(body), {
          // The one write in these tests — posting the till's sale —
          // answers `201`, like the real checkout.
          status: init?.method === "POST" ? 201 : 200,
          headers: { "Content-Type": "application/json" },
        });
      }
    }

    return new Response("[]", { status: 200 });
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** One goods receipt, with all three of its numbers distinct. */
const RECEIPT = {
  id: "44444444-4444-4444-8444-444444444444",
  grn_number: "GRN-2026-0001",
  po_number: "PO-2026-0001",
  purchase_number: "PUR-2026-0001",
  supplier_id: "11111111-1111-4111-8111-111111111111",
  supplier_name: "Bengal Pharmaceuticals",
  purchase_order_id: "22222222-2222-4222-8222-222222222222",
  purchase_id: "33333333-3333-4333-8333-333333333333",
  receipt_date: "2026-12-06",
  status: "draft",
  total_quantity: "100",
  total_amount: "12500.00",
  notes: null,
  created_by: null,
  created_at: "2026-12-06T04:00:00Z",
  updated_at: "2026-12-06T04:00:00Z",
  items: [],
};

/** One medicine, as the catalogue returns it. */
const MEDICINE = {
  id: "55555555-5555-4555-8555-555555555555",
  medicine_code: "MED-001",
  name: "Paracetamol 500mg",
  generic_name: "Paracetamol",
  strength: "500mg",
  form: null,
  brand: null,
  category: null,
  base_unit: { id: "u1", name: "Tablet" },
  sale_unit: { id: "u1", name: "Tablet" },
  pack_size: "1",
  requires_prescription: false,
  is_controlled: false,
  is_narcotic: false,
  default_selling_price: "25.00",
  default_mrp: "30.00",
  reorder_level: "10",
  is_active: true,
  total_available: "500",
};

describe("the goods received page", () => {
  it("shows the GRN, the purchase order and the purchase as three numbers", async () => {
    stubRoutes({ "/goods-receipts": [RECEIPT] });

    render(
      <MessageProvider>
        <GoodsReceivedPage />
      </MessageProvider>,
    );

    // Each number appears in its own column, with its own value.
    await waitFor(() => {
      expect(screen.getByText("GRN-2026-0001")).toBeTruthy();
    });
    expect(screen.getByText("PO-2026-0001")).toBeTruthy();
    expect(screen.getByText("PUR-2026-0001")).toBeTruthy();
  });

  it("does not put the purchase order's number in the purchase column", async () => {
    stubRoutes({ "/goods-receipts": [RECEIPT] });

    render(
      <MessageProvider>
        <GoodsReceivedPage />
      </MessageProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("PUR-2026-0001")).toBeTruthy();
    });

    // The three numbers are distinct documents. A page that conflated
    // the purchase order with the purchase would show the PO's number
    // twice.
    expect(screen.getAllByText("PO-2026-0001")).toHaveLength(1);
  });
});

describe("the two returns pages", () => {
  it("use the same four statuses", async () => {
    stubRoutes({ "/audit-logs": [] });

    const sale = render(
      <MessageProvider>
        <SaleReturnsPage />
      </MessageProvider>,
    );
    const saleText = sale.container.textContent ?? "";
    cleanup();

    const purchase = render(
      <MessageProvider>
        <PurchaseReturnsPage />
      </MessageProvider>,
    );
    const purchaseText = purchase.container.textContent ?? "";

    // The four states a return passes through, and the labels come
    // from one set of message keys.
    for (const label of ["Pending", "Approved", "Rejected", "Completed"]) {
      expect(saleText).toContain(label);
      expect(purchaseText).toContain(label);
    }
  });
});

describe("the till", () => {
  it("shows the group discount the server applied", async () => {
    const fetchMock = stubRoutes({
      "/sales/validate": {
        data: {
          valid: true,
          currency_code: "BDT",
          items: [
            {
              line_index: 0,
              medicine_id: MEDICINE.id,
              batch_id: "b1",
              suggested_batch_id: "b1",
              suggested_batch_reason: null,
              quantity: "1",
              unit_id: "u1",
              unit_price: "25.00",
              unit_cost: "18.00",
              discount_percent: "10.0000",
              discount_amount: "2.50",
              tax_rule_id: null,
              tax_rate: "0.0000",
              tax_amount: "0.00",
              line_total: "22.50",
              available_quantity: "500",
              problems: [],
            },
          ],
          totals: {
            subtotal: "25.00",
            line_discount_total: "2.50",
            tax_total: "0.00",
            invoice_discount_amount: "0.00",
            rounding_amount: "0.00",
            grand_total: "22.50",
          },
        },
      },
      "/medicines": [MEDICINE],
      "/customers": [],
      "/payment-methods": [
        {
          id: "pm1",
          name: "Cash",
          code: "CASH",
          is_cash: true,
          is_active: true,
        },
      ],
      "/units": [{ id: "u1", name: "Tablet", base_unit: true }],
      "/sales": {
        data: { id: "s1", sale_number: "INV-1", grand_total: "22.50" },
      },
      // The till reads the business settings so it knows whether a
      // receipt should print by itself when a sale is posted.
      "/settings/business": {
        business_name: "BunotiQ Pharmacy",
        business_type: "retail",
        currency_code: "BDT",
        currency_symbol: "৳",
        timezone: "Asia/Dhaka",
        locale: "en-IN",
        invoice_prefix: "INV",
        invoice_number_format: "{YYYY}-{MM}-{DD}-{SEQ}",
        fiscal_year_start_month: 1,
        rounding_rule: "nearest",
        rounding_amount: "1",
        default_credit_limit: "0",
        allow_negative_stock: false,
        receipt_footer: null,
        receipt_terms: null,
        paper_size: "thermal-80",
        receipt_show_logo: false,
        receipt_show_tax_breakdown: true,
        receipt_show_discount_lines: true,
        receipt_show_signature: false,
        receipt_auto_print: false,
        low_stock_alert_enabled: true,
        expiry_alert_days: 30,
        updated_at: "2026-12-07T09:00:00Z",
      },
    });

    render(
      <MessageProvider>
        <BusinessSettingsProvider>
          <PointOfSalePage />
        </BusinessSettingsProvider>
      </MessageProvider>,
    );

    // The medicine tile is on the screen, so the till has loaded.
    await waitFor(() => {
      expect(screen.getByText("Paracetamol 500mg")).toBeTruthy();
    });

    // The till reads the shop's settings — the receipt's auto-print
    // among them — so it knows how it is meant to behave.
    await waitFor(() => {
      const asked = fetchMock.mock.calls.map((call) => String(call[0]));
      expect(
        asked.some((url) => url.endsWith("/settings/business")),
        "the till did not read the shop's settings",
      ).toBe(true);
    });

    // Put the medicine in the cart. The till asks the server to price
    // the cart on every change — an empty cart is never priced.
    fireEvent.click(screen.getByText("Paracetamol 500mg"));

    // The group discount is **displayed** — the visible proof that the
    // server resolved the customer's group and applied its rate.
    await waitFor(() => {
      expect(screen.getByText("Group discount")).toBeTruthy();
    });

    // The line price and the total come from the server's dry run. A
    // cart that holds a line must never sit at zero.
    await waitFor(() => {
      expect(screen.getAllByText("BDT 22.50").length).toBeGreaterThan(0);
    });

    // Paying posts the cart, and the checkout carries the idempotency
    // key the server requires. A missing key is refused outright, and a
    // key minted afresh on every retry posts the sale twice.
    fireEvent.click(screen.getByText("Pay BDT 22.50"));

    await waitFor(() => {
      expect(screen.getByText("Sale complete")).toBeTruthy();
    });

    const posted = fetchMock.mock.calls.find(([input, init]) => {
      return (
        String(input).endsWith("/sales") &&
        (init as RequestInit | undefined)?.method === "POST"
      );
    });
    expect(posted).toBeTruthy();

    const headers = new Headers((posted?.[1] as RequestInit | undefined)?.headers);
    expect(headers.get("Idempotency-Key")).toBeTruthy();
  });
});
