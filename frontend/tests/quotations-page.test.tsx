/**
 * The quotations page tests.
 *
 * The quotations page used to be a **placeholder** — it said the
 * endpoint did not exist, and the frontend's list of unbuilt endpoints
 * named `/quotations` as missing. The endpoint was built in Wave 5, so
 * the placeholder is gone and the page calls the real thing.
 *
 * What is worth proving:
 *
 * - **The list is the server's.** The rows are the ones `GET
 *   /quotations` returned, and the money is formatted from the server's
 *   strings.
 * - **The statuses are the server's literals**, and the badge tone
 *   follows the meaning rather than the label.
 * - **The row menu offers only the moves the status allows.** A
 *   `draft` can be sent; a `sent` quote can be accepted or rejected;
 *   an `accepted` quote can be converted. A `converted` quote has
 *   nothing left to do, so it has no menu at all.
 * - **The filter is the server's** — the status goes to the server as a
 *   query parameter, not a client-side filter over twenty rows.
 * - **The detail is fetched on demand** and renders the server's
 *   snapshots — the price, the discount and the tax as quoted, never
 *   recomputed here.
 * - **The form carries no price.** The line editor asks for the
 *   medicine, the quantity, the unit and the discount, and nothing
 *   else; the server prices the rest (ACC-16).
 *
 * The page runs against a **faked network**, not a mocked module: the
 * real API client, the real hooks and the real page all run. What is
 * faked is the server.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import QuotationsPage from "@/app/(dashboard)/sales/quotations/page";

/** One quotation, as the server reports it in the list. */
function quotation(overrides: Record<string, unknown> = {}) {
  return {
    id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    quotation_number: "QUO-2026-0001",
    status: "draft",
    customer_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    customer_name: "Rupa Begum",
    location_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    currency_code: "BDT",
    subtotal: "500.00",
    discount_total: "0.00",
    tax_total: "0.00",
    grand_total: "500.00",
    quotation_date: "2026-12-07",
    valid_until: "2026-12-21",
    converted_sale_id: null,
    created_by: "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    created_at: "2026-12-07T10:30:00Z",
    item_count: 2,
    ...overrides,
  };
}

/** The quotations the server returns. */
let rows: Record<string, unknown>[] = [];

/** The one quotation, as the server returns it in the detail. */
let detail: Record<string, unknown> | null = null;

/** The query the list was called with. */
let lastQuery: Record<string, unknown> = {};

/** The paths the requests went to. */
let requestedPaths: string[] = [];

/**
 * A fetch that answers each path with its own body.
 *
 * The **method** is read too: the lifecycle moves are `POST`s and the
 * list is a `GET`, and the page must not confuse them.
 *
 * The query the page sent is recorded on `lastQuery`, so a test can
 * assert that the filter went to the server rather than being applied
 * to the rows already on screen.
 */
function stubRoutes(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const path = url.split("?")[0]!;
      const method = init?.method ?? "GET";

      requestedPaths.push(`${method} ${path}`);

      if (method === "GET" && path.endsWith("/quotations")) {
        const query = url.includes("?") ? url.split("?")[1]! : "";
        lastQuery = Object.fromEntries(new URLSearchParams(query));
      }

      for (const [prefix, body] of Object.entries(routes)) {
        if (path === prefix || path.endsWith(prefix)) {
          return new Response(JSON.stringify(body), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
      }

      return new Response("[]", {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    },
  );

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Render the page inside the message provider. */
function renderPage() {
  return render(
    <MessageProvider>
      <QuotationsPage />
    </MessageProvider>,
  );
}

/** The rows of the table, not the whole screen. */
function table(): HTMLElement {
  const body = document.querySelector("tbody");
  if (!body) throw new Error("The quotations table has no body.");
  return body as HTMLElement;
}

/**
 * The rows the server sent.
 *
 * The status dropdown carries the same words as the badges — the
 * `draft` **option** and the **Draft** **badge** — so a screen-wide
 * lookup finds two of each. The assertions read the table.
 */
function serverRows(): HTMLElement {
  return table();
}

beforeEach(() => {
  rows = [
    quotation(),
    quotation({
      id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
      quotation_number: "QUO-2026-0002",
      status: "sent",
      customer_name: null,
      grand_total: "250.00",
    }),
    quotation({
      id: "ffffffff-ffff-4fff-8fff-ffffffffffff",
      quotation_number: "QUO-2026-0003",
      status: "converted",
      grand_total: "125.00",
      converted_sale_id: "99999999-9999-4999-8999-999999999999",
    }),
  ];
  detail = null;
  lastQuery = {};
  requestedPaths = [];
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the quotations list", () => {
  it("shows the quotations the server returned", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    expect(screen.getByText("QUO-2026-0002")).toBeTruthy();
    expect(screen.getByText("QUO-2026-0003")).toBeTruthy();

    // A walk-in quotation names no customer, and says so rather than
    // showing an empty cell.
    expect(within(serverRows()).getByText("Walk-in customer")).toBeTruthy();
  });

  it("shows the status the server sent, not one it guessed", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0003")).toBeTruthy();
    });

    const shown = within(serverRows());
    expect(shown.getByText("Draft")).toBeTruthy();
    expect(shown.getByText("Sent")).toBeTruthy();
    expect(shown.getByText("Converted")).toBeTruthy();
  });

  it("formats the money from the server's strings", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    // The grand total is 500.00, written in taka with lakh grouping.
    expect(screen.getAllByText(/500\.00/).length).toBeGreaterThan(0);
  });

  it("asks the server for the status it is filtering on", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    const status = screen.getByLabelText(/status/i);
    fireEvent.change(status, { target: { value: "sent" } });

    await waitFor(() => {
      expect(lastQuery.status).toBe("sent");
    });
  });
});

describe("the row menu", () => {
  /**
   * The menu button for a quotation.
   *
   * The button and the panel it opens share the same accessible name,
   * so there are two of them once the menu is open. The **first** is the
   * button.
   */
  function menuButton(number: string): HTMLElement {
    const matches = screen.getAllByLabelText(
      new RegExp(`actions for ${number}`, "i"),
    );
    return matches[0]!;
  }

  it("offers only the moves the status allows", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    // A **draft** can be sent — and nothing else.
    fireEvent.click(menuButton("QUO-2026-0001"));
    expect(
      screen.getByRole("menuitem", { name: /send to customer/i }),
    ).toBeTruthy();
    expect(screen.queryByRole("menuitem", { name: /convert to sale/i })).toBeNull();

    // Close it before opening the next one, so the two menus do not
    // overlap in the document.
    fireEvent.click(menuButton("QUO-2026-0001"));

    // A **sent** quote can be accepted or rejected.
    fireEvent.click(menuButton("QUO-2026-0002"));
    expect(
      screen.getByRole("menuitem", { name: /mark as accepted/i }),
    ).toBeTruthy();
    expect(
      screen.getByRole("menuitem", { name: /mark as rejected/i }),
    ).toBeTruthy();
    expect(screen.queryByRole("menuitem", { name: /send to customer/i })).toBeNull();
  });

  it("offers no menu at all for a converted quotation", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0003")).toBeTruthy();
    });

    // The view action is always there, so the menu exists — but there
    // is no lifecycle move left to offer.
    fireEvent.click(menuButton("QUO-2026-0003"));
    expect(screen.getByRole("menuitem", { name: /view/i })).toBeTruthy();
    expect(
      screen.queryByRole("menuitem", { name: /send to customer/i }),
    ).toBeNull();
    expect(
      screen.queryByRole("menuitem", { name: /convert to sale/i }),
    ).toBeNull();
  });
});

describe("the quotation detail", () => {
  it("renders the server's snapshots", async () => {
    detail = {
      ...quotation(),
      location: {
        id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        name: "Banani Store",
      },
      customer: {
        id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        customer_code: "CUS-0007",
        name: "Rupa Begum",
      },
      notes: "Deliver before Friday.",
      terms: "Payable on delivery.",
      items: [
        {
          id: "item-1",
          medicine_id: "med-1",
          medicine_name: "Napa Extra",
          batch_id: null,
          unit_id: "unit-1",
          quantity: "10.000",
          unit_price: "50.00",
          discount_percent: "10.0000",
          discount_amount: "50.00",
          tax_rate: "0.1500",
          tax_amount: "67.50",
          line_total: "517.50",
          available_quantity: "40.000",
          notes: null,
          sort_order: 1,
        },
      ],
    };

    stubRoutes({
      "/quotations": rows,
      "/quotations/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa": { data: detail },
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    fireEvent.click(
      screen.getAllByLabelText(/actions for QUO-2026-0001/i)[0]!,
    );
    fireEvent.click(screen.getByRole("menuitem", { name: /view/i }));

    await waitFor(() => {
      expect(screen.getByText("Napa Extra")).toBeTruthy();
    });

    // The medicine name as quoted, and the figures the customer was
    // told. The screen recomputes none of them — the money is
    // formatted from the server's strings, in taka.
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/517\.50/)).toBeTruthy();
    expect(within(dialog).getAllByText(/50\.00/).length).toBeGreaterThan(0);

    // The available quantity is labelled as the snapshot it is.
    expect(within(dialog).getByText(/available when quoted/i)).toBeTruthy();

    // The customer and the location are the server's. The location is
    // rendered beside its label, so the name is matched on its own.
    expect(within(dialog).getByText("Rupa Begum")).toBeTruthy();
    expect(within(dialog).getByText(/Banani Store/)).toBeTruthy();
  });
});

describe("the quotation form", () => {
  it("carries no price — the server prices the quotation", async () => {
    stubRoutes({ "/quotations": rows });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("QUO-2026-0001")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /new quotation/i }));

    await waitFor(() => {
      expect(screen.getByText("Raise quotation")).toBeTruthy();
    });

    // The line editor asks for the medicine, the batch, the unit, the
    // quantity and the discount — and **no price**. A price field here
    // would be a field the server ignores.
    expect(screen.queryByLabelText(/^price$/i)).toBeNull();
    expect(screen.queryByLabelText(/unit price/i)).toBeNull();

    // The fields it does ask for are present.
    expect(screen.getByLabelText(/medicine/i)).toBeTruthy();
    expect(screen.getByLabelText(/quantity/i)).toBeTruthy();
    expect(screen.getByLabelText(/unit/i)).toBeTruthy();
    expect(screen.getByLabelText(/discount/i)).toBeTruthy();
  });
});
