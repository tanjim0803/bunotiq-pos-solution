/**
 * The formatter.
 *
 * The pharmacy is in Bangladesh, and a receipt that says USD is not a
 * receipt. The tests below pin the four things that would be silently
 * wrong if they drifted:
 *
 * - the currency is **BDT**,
 * - the grouping is **South Asian** (`1,25,000`, not `125,000`),
 * - the digits are **Latin in both locales**,
 * - the dates are **Dhaka's**.
 */

import { describe, expect, it } from "vitest";
import {
  BUSINESS_TIME_ZONE,
  CURRENCY_CODE,
  formatAmountForInput,
  formatCurrency,
  formatCurrencyWhole,
  formatDate,
  formatDateTime,
  formatDiscountPercent,
  formatNumber,
  formatPercent,
  formatQuantity,
  formatSignedCurrency,
  formatTime,
  intlLocale,
  parseAmount,
} from "@/lib/format";

describe("the currency", () => {
  it("is BDT", () => {
    expect(CURRENCY_CODE).toBe("BDT");
  });

  it("is formatted as taka in English", () => {
    const formatted = formatCurrency("1250.50", "en");

    expect(formatted).toContain("1,250.50");
    // The taka sign, not the dollar sign.
    expect(formatted).not.toContain("$");
  });

  it("is formatted as taka in Bangla too", () => {
    const formatted = formatCurrency("1250.50", "bn");

    expect(formatted).toContain("1,250.50");
    expect(formatted).not.toContain("$");
  });

  it("groups in lakhs, the way a Bangladeshi cashier reads a total", () => {
    // 125,000 taka is one lakh twenty-five thousand.
    expect(formatCurrency("125000", "en")).toContain("1,25,000");
    expect(formatCurrency("125000", "bn")).toContain("1,25,000");
  });

  it("keeps the paise", () => {
    expect(formatCurrency("12.5", "en")).toContain("12.50");
    expect(formatCurrency("12.5", "en")).not.toContain("12.5 ");
  });

  it("can drop the paise for a column header", () => {
    expect(formatCurrencyWhole("12.50", "en")).toContain("13");
    expect(formatCurrencyWhole("12.50", "en")).not.toContain("12.50");
  });

  it("carries a sign on a ledger line", () => {
    expect(formatSignedCurrency("-42.00", "en")).toMatch(/^[-−]/);
    expect(formatSignedCurrency("42.00", "en")).toMatch(/^\+/);
  });

  it("renders nothing for a value that is not there", () => {
    expect(formatCurrency(null, "en")).toBe("");
    expect(formatCurrency(undefined, "en")).toBe("");
    expect(formatCurrency("", "en")).toBe("");
    expect(formatCurrency("not-a-number", "en")).toBe("");
  });
});

describe("the digits", () => {
  it("are Latin in English", () => {
    expect(formatCurrency("1234.50", "en")).toMatch(/[0-9]/);
    expect(formatCurrency("1234.50", "en")).not.toMatch(/[০-৯]/);
  });

  it("are Latin in Bangla too", () => {
    // A receipt that mixes numeral systems is harder to read than one
    // that is consistently Latin.
    expect(formatCurrency("1234.50", "bn")).toMatch(/[0-9]/);
    expect(formatCurrency("1234.50", "bn")).not.toMatch(/[০-৯]/);
  });

  it("are Latin in a Bangla date too", () => {
    expect(formatDate("2026-12-06", "bn")).toMatch(/[0-9]/);
    expect(formatDate("2026-12-06", "bn")).not.toMatch(/[০-৯]/);
  });
});

describe("the locales", () => {
  it("map to Intl locales that group in lakhs", () => {
    // `en-BD` would look right and be wrong: ICU resolves it to plain
    // `en`, which groups as `125,000`. `en-IN` gives English month names
    // with the lakh grouping.
    expect(intlLocale("en")).toBe("en-IN");
    expect(intlLocale("bn")).toBe("bn-BD");
  });

  it("really do group in lakhs at runtime", () => {
    // The mapping is checked against the runtime's ICU rather than
    // assumed — the whole point of the test.
    for (const locale of ["en", "bn"] as const) {
      const grouped = new Intl.NumberFormat(intlLocale(locale), {
        useGrouping: true,
        numberingSystem: "latn",
      }).format(125000);

      expect(grouped).toBe("1,25,000");
    }
  });
});

describe("the numbers", () => {
  it("renders a quantity as a whole number of units", () => {
    // A quantity is an integer count of whole units, so it never shows
    // a fraction — "10", not "10.000".
    expect(formatQuantity("10", "en")).toBe("10");
    expect(formatQuantity("10", "en")).not.toContain(".");
    expect(formatQuantity("0", "en")).toBe("0");
    expect(formatQuantity("-2", "en")).toContain("-2");
    // Bangla renders it the same way: Latin digits, no fraction.
    expect(formatQuantity("10", "bn")).toBe("10");
    // Grouping is still South Asian.
    expect(formatQuantity("1250", "en")).toContain("1,250");
  });

  it("count to three fraction digits by default", () => {
    expect(formatNumber("20.5", "en")).toContain("20.5");
    expect(formatNumber("20.5", "en")).not.toContain("20.500");
  });

  it("format a tax rate, which is a ratio", () => {
    // 0.1500 is 15%.
    expect(formatPercent("0.1500", "en")).toContain("15");
  });

  it("format a discount, which is a percentage number", () => {
    // 10.0000 is 10%.
    expect(formatDiscountPercent("10.0000", "en")).toContain("10");
  });

  it("do not confuse the two percentage scales", () => {
    expect(formatPercent("0.1500", "en")).not.toBe(
      formatDiscountPercent("0.1500", "en"),
    );
  });

  it("render an amount for an input field", () => {
    expect(formatAmountForInput("12.5")).toBe("12.50");
    expect(formatAmountForInput(null)).toBe("");
  });

  it("parse an amount", () => {
    expect(parseAmount("12.50")).toBe(12.5);
    expect(parseAmount(null)).toBeNull();
    expect(parseAmount("abc")).toBeNull();
  });
});

describe("the dates", () => {
  it("use the pharmacy's timezone", () => {
    expect(BUSINESS_TIME_ZONE).toBe("Asia/Dhaka");
  });

  it("read a bare calendar date as the business date", () => {
    // A bare `YYYY-MM-DD` is a calendar date, not an instant. Read as
    // UTC midnight and rendered in Dhaka, it is that same date.
    expect(formatDate("2026-12-06", "en")).toContain("06");
    expect(formatDate("2026-12-06", "en")).toContain("Dec");
    expect(formatDate("2026-12-06", "en")).toContain("2026");
  });

  it("move an instant into Dhaka's day", () => {
    // 18:30 UTC is already the next day in Dhaka (UTC+6).
    const rendered = formatDate("2026-12-06T18:30:00Z", "en");

    expect(rendered).toContain("07");
    expect(rendered).toContain("Dec");
  });

  it("render a date and a time", () => {
    const rendered = formatDateTime("2026-12-06T18:30:00Z", "en");

    expect(rendered).toContain("07");
    expect(rendered).toMatch(/[0-9]{2}:[0-9]{2}/);
  });

  it("render a time of day", () => {
    expect(formatTime("2026-12-06T18:30:00Z", "en")).toMatch(/[0-9]{2}:[0-9]{2}/);
  });

  it("render the Bangla month names in Bangla", () => {
    const english = formatDate("2026-12-06", "en");
    const bangla = formatDate("2026-12-06", "bn");

    expect(english).not.toBe(bangla);
  });

  it("render nothing for a date that is not there", () => {
    expect(formatDate(null, "en")).toBe("");
    expect(formatDate("", "en")).toBe("");
  });
});
