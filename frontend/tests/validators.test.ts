/**
 * The quantity validator.
 *
 * A quantity is a whole number of units, so the predicate the quotation
 * and stock-document forms use to decide whether a line is filled must
 * refuse a fraction — `1.5` is not a quantity the server accepts.
 */

import { describe, expect, it } from "vitest";
import { isWholeQuantity } from "@/lib/validators";

describe("isWholeQuantity", () => {
  it("accepts a whole number of units", () => {
    expect(isWholeQuantity("10")).toBe(true);
    expect(isWholeQuantity("0")).toBe(true);
    expect(isWholeQuantity(" 2 ")).toBe(true);
  });

  it("refuses a fraction", () => {
    expect(isWholeQuantity("1.5")).toBe(false);
    expect(isWholeQuantity("10.000")).toBe(false);
  });

  it("refuses an empty or non-numeric value", () => {
    // Empty is not whole; the caller decides whether empty is allowed.
    expect(isWholeQuantity("")).toBe(false);
    expect(isWholeQuantity("   ")).toBe(false);
    expect(isWholeQuantity("abc")).toBe(false);
  });
});
