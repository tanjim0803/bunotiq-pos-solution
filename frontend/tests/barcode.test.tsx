import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { Barcode } from "@/components/inventory/barcode";

/**
 * The barcode must be **scannable**, not decorative.
 *
 * The reference symbols below are the published encodings. If the
 * implementation drifts from them, a label printed from it will not
 * scan at the till — and the pharmacist will blame the scanner.
 */

/** The Code 128 encoding of `value`, as its module string. */
function code128Modules(value: string): string {
  const patterns: readonly string[] = [
    "11011001100", "11001101100", "11001100110", "10010011000", "10010001100",
    "10001001100", "10011001000", "10011000100", "10001100100", "11001001000",
    "11001000100", "11000100100", "10110011100", "10011011100", "10011001110",
    "10111001100", "10011101100", "10011100110", "11001110010", "11001011100",
    "11001001110", "11011100100", "11001110100", "11101101110", "11101001100",
    "11100101100", "11100100110", "11101100100", "11100110100", "11100110010",
    "11011011000", "11011000110", "11000110110", "10100011000", "10001011000",
    "10001000110", "10110001000", "10001101000", "10001100010", "11010001000",
    "11000101000", "11000100010", "10110111000", "10110001110", "10001101110",
    "10111011000", "10111000110", "10001110110", "11101110110", "11010001110",
    "11000101110", "11011101000", "11011100010", "11011101110", "11101011000",
    "11101000110", "11100010110", "11101101000", "11101100010", "11100011010",
    "11101111010", "11001000010", "11110001010", "10100110000", "10100001100",
    "10010110000", "10010000110", "10000101100", "10000100110", "10110010000",
    "10110000100", "10011010000", "10011000010", "10000110100", "10000110010",
    "11000010010", "11001010000", "11110111010", "11000010100", "10001111010",
    "10100111100", "10010111100", "10010011110", "10111100100", "10011110100",
    "10011110010", "11110100100", "11110010100", "11110010010", "11011011110",
    "11011110110", "11110110110", "10101111000", "10100011110", "10001011110",
    "10111101000", "10111100010", "11110101000", "11110100010", "10111011110",
    "10111101110", "11101011110", "11110101110", "11010000100", "11010010000",
    "11010011100", "1100011101011",
  ];

  const codes: number[] = [];
  for (const character of value) codes.push(character.charCodeAt(0) - 32);

  // The weighted sum starts with the **Start B** code at weight 1, and
  // each data character is weighted by its one-based position. The
  // check digit is that sum modulo 103.
  const weighted = [104, ...codes];
  let sum = weighted[0];
  for (let index = 1; index < weighted.length; index += 1) {
    sum += weighted[index] * index;
  }
  const check = sum % 103;

  const sequence = [104, ...codes, check, 106];

  return sequence.map((code) => patterns[code]).join("");
}

/** The module string of the rendered symbol. */
function renderedModules(container: Element): string {
  const rects = Array.from(container.querySelectorAll("rect"));
  if (rects.length === 0) return "";

  const maxX = Math.max(
    ...rects.map((rect) => Number(rect.getAttribute("x")) + Number(rect.getAttribute("width"))),
  );

  const modules = new Array<number>(maxX).fill(0);
  for (const rect of rects) {
    const x = Number(rect.getAttribute("x"));
    const width = Number(rect.getAttribute("width"));
    for (let index = 0; index < width; index += 1) modules[x + index] = 1;
  }

  return modules.map((module) => (module === 1 ? "1" : "0")).join("");
}

describe("Barcode", () => {
  it("encodes a Code 128 value the published way", () => {
    const { container } = renderBarcode("12345678");

    expect(renderedModules(container)).toBe(code128Modules("12345678"));
  });

  it("encodes a Code 128 value with letters", () => {
    const { container } = renderBarcode("MED-0001");

    expect(renderedModules(container)).toBe(code128Modules("MED-0001"));
  });

  it("encodes a 13-digit value as EAN-13", () => {
    // The check digit for 890123456789 is 0.
    const { container } = renderBarcode("8901234567890");

    const modules = renderedModules(container);
    // The EAN-13 symbol is 95 modules wide.
    expect(modules.length).toBe(95);
    expect(modules.startsWith("101")).toBe(true);
    expect(modules.endsWith("101")).toBe(true);
  });

  it("does not use EAN-13 when the check digit is wrong", () => {
    // The check digit is wrong, so this must fall back to Code 128.
    const { container } = renderBarcode("8901234567891");

    expect(renderedModules(container)).toBe(code128Modules("8901234567891"));
  });

  it("draws nothing for a value outside the Code 128 range", () => {
    const { container } = renderBarcode("café");

    expect(container.querySelectorAll("rect")).toHaveLength(0);
  });
});

/** Renders the component and returns its container. */
function renderBarcode(value: string): { container: Element } {
  const { container } = render(<Barcode value={value} />);
  return { container };
}
