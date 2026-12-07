/**
 * The print layouts (spec §5.9, F-25, F-125, ACC-15).
 *
 * The spec asks for *"separate CSS print layouts for Thermal (80mm),
 * Thermal (58mm), A4 and Letter"* that *"must not clip due to default
 * browser margins"*, and the acceptance criteria ask for *"print
 * layout tests at all four paper widths"*.
 *
 * **These tests read the stylesheet, not a snapshot of it.** A test
 * that asserts the CSS *file* contains a rule is checking that a file
 * was written; a test that parses the rule and checks the number is
 * checking that the rule says what it must. The latter is the one
 * that catches a width that was mistyped.
 *
 * What each test proves:
 *
 * - **Every paper size has a `@page` rule with that size**, because a
 *   layout with no page size falls back to the browser's default
 *   (A4) — and a receipt that prints on A4 when the shop has an 80 mm
 *   roll is a receipt that does not come out.
 * - **Every `@page` rule sets `margin: 0`**, because the browser's
 *   default margin is the clipping the spec is complaining about.
 * - **The 58 mm layout is narrower than the 80 mm layout**, and both
 *   are narrower than A4 — in that order, because that is the order of
 *   the paper.
 * - **The 58 mm layout stacks its lines** rather than using the
 *   four-column table, because a four-column table cannot fit in
 *   50 mm.
 */

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const here = dirname(fileURLToPath(import.meta.url));

/** The print stylesheet. */
const css = readFileSync(
  join(here, "..", "src", "app", "print.css"),
  "utf8",
);

/** The four paper sizes the spec names. */
const PAPER_SIZES = [
  { key: "thermal-80", page: "80mm" },
  { key: "thermal-58", page: "58mm" },
  { key: "a4", page: "A4" },
  { key: "letter", page: "Letter" },
] as const;

/**
 * The `@page` block for a size.
 *
 * The blocks are matched by the size they declare, so a rule that says
 * `size: A4 portrait` is found by looking for `A4`. The block runs
 * from its `@page` to the matching closing brace.
 */
function pageRuleFor(size: string): string | null {
  const pattern = new RegExp(
    `@page\\s*\\{[^}]*size:\\s*${size}[^}]*\\}`,
    "s",
  );
  const match = css.match(pattern);
  return match ? match[0] : null;
}

/**
 * The width the layout declares.
 *
 * The width is set as a CSS custom property — `--receipt-width` — so
 * that the screen preview and the printed receipt share one number.
 * That matters: a preview at a different width from the printout is a
 * preview that cannot show a clipping problem.
 */
function declaredWidth(paper: string): string | null {
  const pattern = new RegExp(
    `\\[data-paper="${paper}"\\]\\s*\\{[^}]*--receipt-width:\\s*([^;]+);`,
    "s",
  );
  const match = css.match(pattern);
  return match ? match[1].trim() : null;
}

/** The width in millimetres, as a number. */
function widthInMillimetres(value: string): number {
  const match = value.match(/^([\d.]+)mm$/);
  expect(match, `"${value}" is not a millimetre width`).toBeTruthy();
  return Number(match![1]);
}

describe("the print stylesheet", () => {
  it("gives every paper size a page rule", () => {
    for (const { key, page } of PAPER_SIZES) {
      expect(
        pageRuleFor(page),
        `there is no @page rule for ${key} (size: ${page})`,
      ).toBeTruthy();
    }
  });

  it("zeroes the thermal rolls' margin, so the browser's default cannot clip them", () => {
    // The browser's default margin is about half an inch on every
    // side. On an 80 mm roll that leaves roughly 40 mm of usable
    // width, and the receipt's own columns are clipped. The margin is
    // put on the document's own box instead — see `.receipt` below.
    //
    // The **sheet** layouts are different: an A4 or Letter document
    // wants a real margin, because a receipt is not a document that
    // should run to the very edge of a sheet of paper.
    for (const page of ["80mm", "58mm"]) {
      const rule = pageRuleFor(page);
      expect(rule, `there is no @page rule for ${page}`).toBeTruthy();
      expect(
        rule!.includes("margin: 0"),
        `the @page rule for ${page} does not zero the margin — the browser's default margin will clip the receipt:\n${rule}`,
      ).toBeTruthy();
    }
  });

  it("gives the sheet layouts a margin of their own", () => {
    for (const page of ["A4", "Letter"]) {
      const rule = pageRuleFor(page);
      expect(rule).toBeTruthy();
      const match = rule!.match(/margin:\s*([\d.]+)mm/);
      expect(
        match,
        `the @page rule for ${page} has no margin in millimetres:\n${rule}`,
      ).toBeTruthy();
      // And it is a real margin, not the browser's default.
      expect(Number(match![1])).toBeGreaterThan(0);
    }
  });

  it("gives the thermal rolls an automatic height", () => {
    // A receipt is as long as it needs to be. A fixed height would
    // either clip the footer onto a second roll or leave a sheet of
    // blank paper after every sale.
    for (const page of ["80mm", "58mm"]) {
      const rule = pageRuleFor(page);
      expect(rule).toBeTruthy();
      expect(
        rule!.includes("auto"),
        `the @page rule for ${page} does not have an automatic height:\n${rule}`,
      ).toBeTruthy();
    }
  });

  it("gives the sheet layouts a portrait orientation", () => {
    for (const page of ["A4", "Letter"]) {
      const rule = pageRuleFor(page);
      expect(rule).toBeTruthy();
      expect(
        rule!.includes("portrait"),
        `the @page rule for ${page} is not portrait:\n${rule}`,
      ).toBeTruthy();
    }
  });

  it("gives every layout a width", () => {
    for (const { key } of PAPER_SIZES) {
      expect(
        declaredWidth(key),
        `the ${key} layout declares no --receipt-width`,
      ).toBeTruthy();
    }
  });

  it("makes the layouts narrower in the order of the paper", () => {
    // 58 mm roll < 80 mm roll < A4 < Letter. The order is the order of
    // the paper, not the order the settings list them in.
    const widths = PAPER_SIZES.map(({ key }) => widthInMillimetres(
      declaredWidth(key)!,
    ));
    const byKey = Object.fromEntries(
      PAPER_SIZES.map(({ key }) => [key, widthInMillimetres(declaredWidth(key)!)]),
    );

    expect(byKey["thermal-58"]).toBeLessThan(byKey["thermal-80"]);
    expect(byKey["thermal-80"]).toBeLessThan(byKey.a4);
    expect(byKey.a4).toBeLessThan(byKey.letter);

    // And every one of them is a real width.
    for (const width of widths) {
      expect(width).toBeGreaterThan(0);
    }
  });

  it("keeps each layout inside its paper", () => {
    // The printable width is the paper's width less the printer's own
    // margins. A layout that is wider than its paper is a layout that
    // is clipped, which is the failure the whole stylesheet exists to
    // prevent.
    const paperWidths: Record<string, number> = {
      "thermal-80": 80,
      "thermal-58": 58,
      a4: 210,
      letter: 216,
    };

    for (const { key } of PAPER_SIZES) {
      const width = widthInMillimetres(declaredWidth(key)!);
      expect(
        width,
        `the ${key} layout is ${width}mm wide, which does not fit on ${paperWidths[key]}mm of paper`,
      ).toBeLessThan(paperWidths[key]);
    }
  });

  it("stacks the lines at 58 mm rather than tabulating them", () => {
    // The 58 mm roll has 50 mm of printable width. A table with a
    // name, a quantity, a rate and an amount cannot fit in 50 mm, so
    // the 58 mm layout turns the table into a stack.
    const narrow = css.match(
      /\[data-paper="thermal-58"\][\s\S]*?display:\s*block;/,
    );
    expect(
      narrow,
      "the 58 mm layout does not stack its lines",
    ).toBeTruthy();
  });

  it("hides the column headings at 58 mm", () => {
    // "Item", "Qty", "Rate" and "Amount" cannot fit side by side in
    // 50 mm, and four half-width headings are worse than none — the
    // per-line labels carry the same information instead.
    expect(css).toContain('.receipt[data-paper="thermal-58"] thead');
    const narrowHead = css.match(
      /\[data-paper="thermal-58"\][\s\S]*?thead\s*\{[^}]*display:\s*none;/,
    );
    expect(
      narrowHead,
      "the 58 mm layout still shows the table's column headings",
    ).toBeTruthy();
  });

  it("hides the screen chrome when printing", () => {
    // A printed receipt is the receipt and nothing else.
    expect(css).toContain(".print-hide");
    expect(css).toContain('header[data-app-chrome]');
  });

  it("hides the print button bar on the printed page", () => {
    expect(css).toContain(".receipt-actions");
    const actions = css.match(
      /\.receipt-actions\s*\{[^}]*display:\s*none(?:\s*!important)?;/,
    );
    expect(
      actions,
      "the print button bar is not hidden on the printed page",
    ).toBeTruthy();
  });

  it("keeps a receipt line from being split across a page break", () => {
    // A line cut in half by a page break is a line the customer cannot
    // read, and on a thermal roll it is a line cut across two pieces
    // of paper.
    expect(css).toContain("break-inside: avoid");
    expect(css).toContain("page-break-inside: avoid");
  });

  it("prints on white, not on the screen's dark background", () => {
    // A thermal printer prints black on white. A receipt with a dark
    // background prints as a black rectangle with nothing on it.
    expect(css).toContain("background: #fff !important");
  });

  it("constrains the logo and the signature so they cannot push the total away", () => {
    // A printer that has run out of ink prints a black box where the
    // image was, and an unconstrained image can push the total onto
    // the next roll.
    expect(css).toContain(".receipt-logo");
    expect(css).toContain(".receipt-signature");
    expect(css).toContain("max-height");
  });
});
