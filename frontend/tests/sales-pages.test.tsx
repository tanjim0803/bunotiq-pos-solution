/**
 * The sales screens.
 *
 * The old sales and invoices pages showed ten and eight **invented**
 * sales with float totals and dates typed into the markup, and the
 * invoices page's "View" button had no handler at all.
 *
 * What is worth proving:
 *
 * - The list is **the server's**: the rows are the ones `GET /sales`
 *   returned, and the money is formatted from the server's strings.
 * - The **statuses are the server's literals**, lower case, and the
 *   badge tone follows the meaning rather than the label.
 * - The **detail is fetched on demand** and the receipt renders the
 *   server's figures.
 * - A sale with a **balance due** shows the due, and the totals are
 *   never recomputed here.
 * - The **quotations page lists the server's quotations** — the
 *   endpoint was built in Wave 5, so the placeholder is gone.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import type { SaleListItem } from "@/lib/api/sales";
import type { SaleReceipt } from "@/lib/api/sales";
import type { QuotationListItem } from "@/lib/api/quotations";

// The sales screen links elsewhere (to the invoice), so it reaches for
// the app router. There is no router in a unit test, and the router is
// not what these tests are about.
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/sales",
}));

/** The sales the server returns. */
let sales: SaleListItem[] = [];

/** The receipt the server returns. */
let receipt: SaleReceipt | null = null;

/** The quotations the server returns. */
let quotations: QuotationListItem[] = [];

/** The query the list was called with. */
let lastQuery: Record<string, unknown> = {};

/** Whether the receipt request should fail. */
let receiptFails = false;

function sale(overrides: Partial<SaleListItem> = {}): SaleListItem {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    sale_number: "INV-2026-0001",
    status: "posted",
    payment_status: "paid",
    source: "offline",
    customer_name: "Rupa Begum",
    customer_id: "22222222-2222-2222-2222-222222222222",
    location_id: "33333333-3333-3333-3333-333333333333",
    currency_code: "BDT",
    subtotal: "500.00",
    tax_total: "0.00",
    grand_total: "500.00",
    paid_amount: "500.00",
    balance_due: "0.00",
    created_by: "44444444-4444-4444-4444-444444444444",
    created_at: "2026-12-07T10:30:00Z",
    posted_at: "2026-12-07T10:30:00Z",
    ...overrides,
  };
}

function receiptPayload(overrides: Partial<SaleReceipt> = {}): SaleReceipt {
  return {
    sale_id: "11111111-1111-1111-1111-111111111111",
    sale_number: "INV-2026-0001",
    status: "posted",
    payment_status: "paid",
    source: "offline",
    is_reprint: false,
    currency_code: "BDT",
    currency_symbol: "৳",
    shop: {
      name: "BunotiQ Pharmacy",
      address: "12 Banani, Dhaka",
      phone: "+8801700000000",
      email: null,
      license_number: null,
      logo_url: null,
      signature_url: null,
    },
    customer_name: "Rupa Begum",
    customer_code: "CUS-0007",
    location_name: "Banani Store",
    items: [
      {
        medicine_name: "Napa Extra",
        generic_name: "Paracetamol",
        batch_number: "B-2291",
        expiry_date: "2027-06-30",
        quantity: "10.000",
        unit_name: "Strip",
        unit_price: "50.00",
        discount_percent: "0.0000",
        discount_amount: "0.00",
        tax_rate: "0.0000",
        tax_amount: "0.00",
        line_total: "500.00",
        is_prescription_item: false,
      },
    ],
    payments: [
      {
        method_name: "Cash",
        amount: "600.00",
        applied_amount: "500.00",
        change_amount: "100.00",
        reference_number: null,
      },
    ],
    subtotal: "500.00",
    line_discount_total: "0.00",
    invoice_discount_amount: "0.00",
    tax_total: "0.00",
    rounding_amount: "0.00",
    grand_total: "500.00",
    paid_amount: "500.00",
    change_amount: "100.00",
    balance_due: "0.00",
    posted_at: "2026-12-07T10:30:00Z",
    receipt_footer: "Thank you.",
    receipt_terms: "Goods once sold are not returnable.",
    paper_size: "thermal-80",
    show_logo: false,
    show_tax_breakdown: true,
    show_discount_lines: true,
    show_signature: false,
    ...overrides,
  };
}

/** A quotation, as the server returns it in the list. */
function quotation(
  overrides: Partial<QuotationListItem> = {},
): QuotationListItem {
  return {
    id: "88888888-8888-8888-8888-888888888888",
    quotation_number: "QUO-2026-0001",
    status: "draft",
    customer_id: "22222222-2222-2222-2222-222222222222",
    customer_name: "Rupa Begum",
    location_id: "33333333-3333-3333-3333-333333333333",
    currency_code: "BDT",
    subtotal: "500.00",
    discount_total: "0.00",
    tax_total: "0.00",
    grand_total: "500.00",
    quotation_date: "2026-12-07",
    valid_until: "2026-12-21",
    converted_sale_id: null,
    created_by: "44444444-4444-4444-4444-444444444444",
    created_at: "2026-12-07T10:30:00Z",
    item_count: 2,
    ...overrides,
  };
}

beforeEach(() => {
  sales = [
    sale(),
    sale({
      id: "55555555-5555-5555-5555-555555555555",
      sale_number: "INV-2026-0002",
      payment_status: "unpaid",
      paid_amount: "0.00",
      balance_due: "120.00",
      grand_total: "120.00",
      customer_name: null,
    }),
    sale({
      id: "66666666-6666-6666-6666-666666666666",
      sale_number: "INV-2026-0003",
      status: "voided",
      payment_status: "refunded",
    }),
  ];
  quotations = [
    quotation(),
    quotation({
      id: "77777777-7777-7777-7777-777777777777",
      quotation_number: "QUO-2026-0002",
      status: "sent",
      customer_name: null,
      grand_total: "250.00",
    }),
  ];
  receipt = receiptPayload();
  receiptFails = false;
  lastQuery = {};
});

afterEach(() => {
  cleanup();
  vi.doUnmock("@/lib/api/sales");
  vi.restoreAllMocks();
});

/**
 * Render a page inside the message provider.
 *
 * Every screen reads its labels from the catalogue through
 * `useMessages()`, and that hook throws outside a provider — so the
 * provider is part of what is under test, not a detail.
 */
function renderPage(Page: React.ComponentType) {
  return render(
    <MessageProvider>
      <Page />
    </MessageProvider>,
  );
}

async function stubApi() {  vi.doMock("@/lib/api/sales", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/sales")>(
      "@/lib/api/sales"
    );
    return {
      ...actual,
      listSales: vi.fn(async (query?: Record<string, unknown>) => {
        lastQuery = query ?? {};
        return sales;
      }),
      getSaleReceipt: vi.fn(async () => {
        if (receiptFails) throw new Error("sale.not_found");
        return { data: receipt };
      }),
    };
  });

  vi.doMock("@/lib/api/quotations", async () => {
    const actual = await vi.importActual<
      typeof import("@/lib/api/quotations")
    >("@/lib/api/quotations");
    return {
      ...actual,
      listQuotations: vi.fn(async (query?: Record<string, unknown>) => {
        lastQuery = query ?? {};
        return quotations;
      }),
    };
  });
}

describe("the sales list", () => {
  /**
   * The rows, not the whole screen.
   *
   * The filter dropdowns carry the same words as the badges — the
   * `voided` **option** and the `Voided` **badge** — so a screen-wide
   * lookup finds two of each. The assertions are about what the server
   * sent, so they read the table.
   */
  function table(): HTMLElement {
    const body = document.querySelector("tbody");
    if (!body) throw new Error("The sales table has no body.");
    return body as HTMLElement;
  }

  it("shows the sales the server returned", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    expect(screen.getByText("INV-2026-0002")).toBeTruthy();
    expect(screen.getByText("INV-2026-0003")).toBeTruthy();

    // The customer comes from the server. A sale with no customer is
    // the walking customer, not an empty cell.
    expect(within(table()).getAllByText("Rupa Begum").length).toBe(2);
  });

  it("formats the money from the server's strings", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    // The grand total is 500.00, written in taka with lakh grouping.
    expect(screen.getAllByText(/500\.00/).length).toBeGreaterThan(0);
  });

  it("shows the status the server sent, not one it guessed", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0003")).toBeTruthy();
    });

    // The server's literals, rendered.
    const rows = within(table());
    expect(rows.getByText("Voided")).toBeTruthy();
    expect(rows.getByText("Refunded")).toBeTruthy();
    expect(rows.getByText("Unpaid")).toBeTruthy();
    expect(rows.getByText("Paid")).toBeTruthy();
  });

  it("asks the server for the payment state it is filtering on", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    const status = screen.getByLabelText(/payment/i);
    fireEvent.change(status, { target: { value: "unpaid" } });

    await waitFor(() => {
      expect(lastQuery.payment_status).toBe("unpaid");
    });
  });

  it("opens the sale's detail and shows the receipt the server built", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    // The row's menu is the way in — and it is a real menu with a real
    // action, not a button that does nothing.
    fireEvent.click(screen.getByLabelText(/actions for INV-2026-0001/i));
    fireEvent.click(screen.getByRole("menuitem", { name: /view/i }));

    await waitFor(() => {
      expect(screen.getByText("BunotiQ Pharmacy")).toBeTruthy();
    });

    // The receipt renders the server's own figures.
    expect(screen.getByText("Napa Extra")).toBeTruthy();
    expect(screen.getByText("B-2291 · Strip")).toBeTruthy();
  });

  it("says so when the receipt cannot be read", async () => {
    await stubApi();
    receiptFails = true;
    const { default: Page } = await import("@/app/(dashboard)/sales/page");
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    fireEvent.click(screen.getByLabelText(/actions for INV-2026-0001/i));
    fireEvent.click(screen.getByRole("menuitem", { name: /view/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeTruthy();
    });
  });
});

describe("the invoices page", () => {
  it("lists the sales as invoices", async () => {
    await stubApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/sales/invoices/page"
    );
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    // The invoice number **is** the sale number.
    expect(screen.getByText("INV-2026-0002")).toBeTruthy();
  });

  it("opens the receipt from the View button", async () => {
    await stubApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/sales/invoices/page"
    );
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("INV-2026-0001")).toBeTruthy();
    });

    // The old page's View button had no handler. It opens the sale.
    fireEvent.click(screen.getAllByRole("button", { name: /view/i })[0]!);

    await waitFor(() => {
      expect(screen.getByText("BunotiQ Pharmacy")).toBeTruthy();
    });
  });
});

describe("the quotations page", () => {
  it("lists the quotations the server returned", async () => {
    await stubApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/sales/quotations/page"
    );
    renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    expect(screen.getByText("QUO-2026-0002")).toBeTruthy();

    // A walk-in quotation names no customer, and says so rather than
    // showing an empty cell.
    expect(screen.getByText("Walk-in customer")).toBeTruthy();
  });
});
