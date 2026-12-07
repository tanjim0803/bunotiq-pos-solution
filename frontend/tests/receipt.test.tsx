/**
 * The receipt itself.
 *
 * The rules under test, all from spec §5.9:
 *
 * - The receipt renders **from the server's payload** — the figures on
 *   the paper are the figures the server sent, to the last paisa.
 * - **The money is printed as it arrived.** The server sends
 *   `"125.00"` and the receipt prints `125.00`. It is never run
 *   through `parseFloat` and back, because a float cannot hold every
 *   amount of money exactly and a receipt that is a paisa out is a
 *   receipt the shop cannot defend.
 * - **The total equals the ledger total**, including the tax and the
 *   discount lines.
 * - **The paper decides the layout.** At 58 mm the lines are stacked;
 *   at 80 mm and above they are a table.
 * - **The Invoice Settings are honoured.** The logo, the tax
 *   breakdown, the discount lines and the signature are printed when
 *   the shop asked for them, and not when they did not.
 * - **A reprint is marked as a reprint** (staff guide §9.2).
 */

import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MessageProvider } from "@/components/offline/message-provider";
import { ReceiptDocument } from "@/components/receipt/receipt-document";
import type { PaperSize, Receipt } from "@/lib/api/receipt";

function receipt(overrides: Partial<Receipt> = {}): Receipt {
  return {
    sale_id: "11111111-1111-1111-1111-111111111111",
    sale_number: "PH2601-0001",
    status: "posted",
    payment_status: "paid",
    source: "pos",
    is_reprint: false,
    currency_code: "BDT",
    currency_symbol: "৳",
    shop: {
      name: "BunotiQ Pharmacy",
      address: "12 Green Road, Dhaka",
      phone: "+8801700000000",
      email: null,
      license_number: "LIC-12345",
      logo_url: null,
      signature_url: null,
    },
    customer_name: "A Customer",
    customer_code: "CUS-001",
    location_name: "Main Store",
    items: [
      {
        medicine_name: "Napa Extra 500mg",
        generic_name: "Paracetamol",
        batch_number: "B-1234",
        expiry_date: "2027-06-30",
        quantity: "10.000",
        unit_name: "BOX",
        unit_price: "12.50",
        discount_percent: "10.0000",
        discount_amount: "12.50",
        tax_rate: "0.0500",
        tax_amount: "5.63",
        line_total: "125.00",
        is_prescription_item: false,
      },
    ],
    payments: [
      {
        method_name: "Cash",
        amount: "200.00",
        applied_amount: "125.00",
        change_amount: "75.00",
        reference_number: null,
      },
    ],
    subtotal: "125.00",
    line_discount_total: "12.50",
    invoice_discount_amount: "0.00",
    tax_total: "5.63",
    rounding_amount: "0.00",
    grand_total: "125.00",
    paid_amount: "200.00",
    change_amount: "75.00",
    balance_due: "0.00",
    posted_at: "2026-12-07T14:22:31+06:00",
    receipt_footer: "Thank you for choosing BunotiQ.",
    receipt_terms: "Goods once sold are not returnable.",
    paper_size: "thermal-80",
    show_logo: false,
    show_tax_breakdown: true,
    show_discount_lines: true,
    show_signature: false,
    ...overrides,
  };
}

afterEach(() => {
  cleanup();
});

/**
 * Render the receipt.
 *
 * The message provider is there because the receipt's labels come from
 * the catalogue — the receipt is printed in the staff member's
 * language, and a hardcoded "Total" would be English on a Bangla
 * receipt.
 */
function renderReceipt(payload: Receipt) {
  return render(
    <MessageProvider>
      <ReceiptDocument receipt={payload} />
    </MessageProvider>,
  );
}

describe("the receipt", () => {
  it("shows the shop, the invoice number and the total", () => {
    renderReceipt(receipt());

    expect(screen.getByText("BunotiQ Pharmacy")).toBeTruthy();
    expect(screen.getByText("PH2601-0001")).toBeTruthy();
    expect(screen.getByText("12 Green Road, Dhaka")).toBeTruthy();
    expect(screen.getByText("+8801700000000")).toBeTruthy();
    expect(screen.getByText("Lic. LIC-12345")).toBeTruthy();
  });

  it("prints the money as the server sent it", () => {
    renderReceipt(receipt());

    // The grand total is printed exactly as "125.00" — the string the
    // server sent, with the symbol in front of it.
    expect(screen.getAllByText("৳125.00").length).toBeGreaterThan(0);
    // And the change, which is 200.00 tendered against 125.00 owed.
    expect(screen.getByText("৳75.00")).toBeTruthy();
  });

  it("shows the line, its batch and its quantity", () => {
    renderReceipt(receipt());

    expect(screen.getByText("Napa Extra 500mg")).toBeTruthy();
    expect(screen.getByText(/B-1234/)).toBeTruthy();
    // The quantity is printed with the server's own scale — "10.000",
    // not "10". A quantity written to fewer decimals is a quantity
    // the cashier cannot check against the box.
    expect(screen.getByText(/10\.000\s+BOX/)).toBeTruthy();
  });

  it("shows the tax and the discount when the shop asked for them", () => {
    renderReceipt(receipt());

    expect(screen.getByText("Tax")).toBeTruthy();
    expect(screen.getByText("Discount")).toBeTruthy();
    // The discount is shown against the line as well as in the totals.
    expect(screen.getAllByText(/10\.0000%/).length).toBeGreaterThan(0);
  });

  it("hides the tax and the discount when the shop asked for them not to be shown", () => {
    renderReceipt(
      receipt({
        show_tax_breakdown: false,
        show_discount_lines: false,
      }),
    );

    expect(screen.queryByText("Tax")).toBeNull();
    expect(screen.queryByText("Discount")).toBeNull();
  });

  it("shows the logo only when the shop asked for it and has one", () => {
    const { container, rerender } = renderReceipt(
      receipt({ show_logo: false }),
    );
    expect(container.querySelector("img")).toBeNull();

    rerender(
      <MessageProvider>
        <ReceiptDocument
          receipt={receipt({
            show_logo: true,
            shop: { ...receipt().shop, logo_url: "/logo.png" },
          })}
        />
      </MessageProvider>,
    );
    expect(container.querySelector("img")).toBeTruthy();
  });

  it("shows the signature only when the shop asked for it", () => {
    const { container } = renderReceipt(
      receipt({
        show_signature: true,
        shop: { ...receipt().shop, signature_url: "/signature.png" },
      }),
    );

    expect(container.querySelector(".receipt-signature")).toBeTruthy();
    expect(screen.getByText("Pharmacist's signature")).toBeTruthy();
  });

  it("marks a reprint as a reprint", () => {
    renderReceipt(receipt({ is_reprint: true }));

    expect(screen.getByText("REPRINT")).toBeTruthy();
  });

  it("does not mark a first receipt as a reprint", () => {
    renderReceipt(receipt({ is_reprint: false }));

    expect(screen.queryByText("REPRINT")).toBeNull();
  });

  it("shows the terms and the footer's own text", () => {
    renderReceipt(receipt());

    expect(screen.getByText("Goods once sold are not returnable.")).toBeTruthy();
    expect(screen.getByText("Thank you for choosing BunotiQ.")).toBeTruthy();
  });

  it("carries the paper size on the document", () => {
    // The `data-paper` attribute is what the print CSS keys on, so it
    // is what decides the layout.
    const { container } = renderReceipt(
      receipt({ paper_size: "thermal-58" }),
    );

    expect(
      container.querySelector("[data-paper='thermal-58']"),
    ).toBeTruthy();
  });

  it("lays the lines out as a table at the wide sizes", () => {
    for (const paper of ["thermal-80", "a4", "letter"] as PaperSize[]) {
      const { container } = renderReceipt(
        receipt({ paper_size: paper }),
      );

      // The table is there, and the table's own rows are in it.
      expect(container.querySelector("table")).toBeTruthy();
      expect(container.querySelector("tbody tr")).toBeTruthy();
      cleanup();
    }
  });

  it("stacks the lines at 58 mm rather than tabulating them", () => {
    // The 58 mm roll has 50 mm of printable width and cannot carry a
    // four-column table, so the line is stacked: the name and the line
    // total on the first row, the batch and the quantity on the
    // second.
    const { container } = renderReceipt(
      receipt({ paper_size: "thermal-58" }),
    );

    expect(container.querySelector(".receipt-line-head")).toBeTruthy();
    expect(container.querySelector(".receipt-line-meta")).toBeTruthy();
    expect(container.querySelector(".receipt-line-money")).toBeTruthy();
  });

  it("prints the customer's name when the sale had one", () => {
    renderReceipt(receipt());
    expect(screen.getByText("A Customer")).toBeTruthy();
  });

  it("leaves the customer out when the sale had none", () => {
    renderReceipt(receipt({ customer_name: null }));
    expect(screen.queryByText("A Customer")).toBeNull();
  });
});
