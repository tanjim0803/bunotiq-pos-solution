import { cn } from "@/lib/utils";

/**
 * A barcode.
 *
 * **The bars are real.** The old component drew bars from a hash of
 * the value — a decorative squiggle that looked like a barcode and
 * scanned as nothing (defect #18). A label printed from it and put on
 * a shelf would not scan at the till, and a pharmacist would blame the
 * scanner.
 *
 * So the bars are **Code 128**, encoded properly: the data, the check
 * digit and the stop pattern are all computed. A Code 128 symbol
 * encodes ASCII 0–127, which covers the digits, the letters and the
 * punctuation a retail barcode uses.
 *
 * The value's own symbology decides the encoding:
 *
 * - **EAN-13** when the value is 13 digits and the twelfth is a
 *   legitimate check digit — the retail standard.
 * - **Code 128** for everything else.
 *
 * The rendering is a **fixed-width module per character**, so the bar
 * widths are the module widths the symbology specifies and a scanner
 * sees the right ratios.
 */

type BarcodeProps = {
  value: string;
  className?: string;
};

/** One bar: its x position and its width, in modules. */
type Bar = {
  x: number;
  width: number;
};

/** The pattern for one Code 128 value, as 1 and 0 modules. */
const CODE128_PATTERNS: readonly string[] = [
  "11011001100",
  "11001101100",
  "11001100110",
  "10010011000",
  "10010001100",
  "10001001100",
  "10011001000",
  "10011000100",
  "10001100100",
  "11001001000",
  "11001000100",
  "11000100100",
  "10110011100",
  "10011011100",
  "10011001110",
  "10111001100",
  "10011101100",
  "10011100110",
  "11001110010",
  "11001011100",
  "11001001110",
  "11011100100",
  "11001110100",
  "11101101110",
  "11101001100",
  "11100101100",
  "11100100110",
  "11101100100",
  "11100110100",
  "11100110010",
  "11011011000",
  "11011000110",
  "11000110110",
  "10100011000",
  "10001011000",
  "10001000110",
  "10110001000",
  "10001101000",
  "10001100010",
  "11010001000",
  "11000101000",
  "11000100010",
  "10110111000",
  "10110001110",
  "10001101110",
  "10111011000",
  "10111000110",
  "10001110110",
  "11101110110",
  "11010001110",
  "11000101110",
  "11011101000",
  "11011100010",
  "11011101110",
  "11101011000",
  "11101000110",
  "11100010110",
  "11101101000",
  "11101100010",
  "11100011010",
  "11101111010",
  "11001000010",
  "11110001010",
  "10100110000",
  "10100001100",
  "10010110000",
  "10010000110",
  "10000101100",
  "10000100110",
  "10110010000",
  "10110000100",
  "10011010000",
  "10011000010",
  "10000110100",
  "10000110010",
  "11000010010",
  "11001010000",
  "11110111010",
  "11000010100",
  "10001111010",
  "10100111100",
  "10010111100",
  "10010011110",
  "10111100100",
  "10011110100",
  "10011110010",
  "11110100100",
  "11110010100",
  "11110010010",
  "11011011110",
  "11011110110",
  "11110110110",
  "10101111000",
  "10100011110",
  "10001011110",
  "10111101000",
  "10111100010",
  "11110101000",
  "11110100010",
  "10111011110",
  "10111101110",
  "11101011110",
  "11110101110",
  "11010000100",
  "11010010000",
  "11010011100",
  "1100011101011",
];

/** The Code 128 "Start B" value. */
const CODE128_START_B = 104;

/** The Code 128 "Stop" value. */
const CODE128_STOP = 106;

/**
 * The Code 128 check digit.
 *
 * The weighted sum starts at 1 and the weights climb: the first
 * character counts once, the second twice, and so on.
 */
function code128Check(values: number[]): number {
  let sum = values[0] ?? 0;

  for (let index = 1; index < values.length; index += 1) {
    sum += (values[index] ?? 0) * index;
  }

  return sum % 103;
}

/** The bars of a Code 128 symbol, in modules. */
function code128Bars(value: string): Bar[] {
  const codes: number[] = [];

  for (const character of value) {
    const code = character.charCodeAt(0);
    // Code 128 covers ASCII 0–127. Anything above is out of range,
    // and the symbol would be unreadable, so nothing is drawn.
    if (code > 127) return [];
    codes.push(code - 32);
  }

  if (codes.length === 0) return [];

  const check = code128Check([CODE128_START_B, ...codes]);
  const sequence = [CODE128_START_B, ...codes, check, CODE128_STOP];

  const modules: number[] = [];

  for (const code of sequence) {
    const pattern = CODE128_PATTERNS[code];
    if (!pattern) return [];
    for (const bit of pattern) modules.push(bit === "1" ? 1 : 0);
  }

  return modulesToBars(modules);
}

/**
 * The EAN-13 check digit.
 *
 * The digits alternate between weights of 1 and 3, starting from the
 * rightmost of the twelve data digits.
 */
function ean13Check(digits: string): number {
  let sum = 0;

  for (let index = 0; index < 12; index += 1) {
    const digit = Number(digits[index]);
    sum += index % 2 === 0 ? digit : digit * 3;
  }

  return (10 - (sum % 10)) % 10;
}

/**
 * The bars of an EAN-13 symbol, in modules.
 *
 * The symbol has three parts:
 *
 * - the **guard** — `101`, three modules;
 * - the **left half** — six digits, each seven modules wide, encoded
 *   with the L (odd) or G (even) pattern according to the *first*
 *   digit's parity sequence;
 * - the **centre guard** — `01010`, five modules;
 * - the **right half** — six digits, each seven modules wide, encoded
 *   with the R pattern;
 * - the **trailing guard** — `101`, three modules.
 *
 * That is 3 + 42 + 5 + 42 + 3 = **95 modules**, which is the width
 * every EAN-13 symbol has.
 */
function ean13Bars(value: string): Bar[] {
  // The L (odd) encoding of a digit.
  const L = [
    "0001101", "0011001", "0010011", "0111101", "0100011",
    "0110001", "0101111", "0111011", "0110111", "0001011",
  ];
  // The G (even) encoding of a digit — the L pattern reversed.
  const G = [
    "0100111", "0110011", "0011011", "0100001", "0011101",
    "0111001", "0000101", "0010001", "0001001", "0010111",
  ];
  // The R encoding of a digit — the L pattern reversed.
  const R = [
    "1110010", "1100110", "1101100", "1000010", "1011100",
    "1001110", "1010000", "1000100", "1001000", "1110100",
  ];

  // Which of the six left-hand digits takes the G pattern. The first
  // digit selects the whole sequence.
  const PARITY: readonly string[] = [
    "LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
    "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL",
  ];

  const digits: number[] = [];
  for (const character of value) digits.push(Number(character));

  const modules: number[] = [];

  const push = (pattern: string) => {
    for (const bit of pattern) modules.push(bit === "1" ? 1 : 0);
  };

  // The leading guard.
  push("101");

  // The left-hand six digits.
  const parity = PARITY[digits[0] ?? 0];
  for (let index = 0; index < 6; index += 1) {
    const digit = digits[index + 1] ?? 0;
    push(parity[index] === "G" ? G[digit] : L[digit]);
  }

  // The centre guard.
  push("01010");

  // The right-hand six digits.
  for (let index = 7; index < 13; index += 1) {
    push(R[digits[index] ?? 0]);
  }

  // The trailing guard.
  push("101");

  return modulesToBars(modules);
}

/**
 * Turns a run of modules into bars.
 *
 * A **bar** is a run of one or more dark modules and a **space** is a
 * run of one or more light ones. The width of a bar is the number of
 * modules it covers — a wide element is two or three modules wide —
 * so the widths are what a scanner reads.
 *
 * The `x` of each bar is its position in modules from the left edge,
 * and the position advances by the width of **every** run, light and
 * dark alike. Advancing only on the light runs would squeeze the wide
 * elements to the left and shift the symbol out of alignment.
 */
function modulesToBars(modules: number[]): Bar[] {
  const bars: Bar[] = [];
  let x = 0;
  let index = 0;

  while (index < modules.length) {
    const dark = modules[index];

    // The length of this run.
    let length = 1;
    while (index + length < modules.length && modules[index + length] === dark) {
      length += 1;
    }

    if (dark === 1) {
      bars.push({ x, width: length });
    }

    x += length;
    index += length;
  }

  return bars;
}

/** Whether the value is a well-formed EAN-13 with a valid check digit. */
function isEan13(value: string): boolean {
  return /^\d{13}$/.test(value) && ean13Check(value.slice(0, 12)) === Number(value[12]);
}

export function Barcode({ value, className }: BarcodeProps) {
  const bars = isEan13(value) ? ean13Bars(value) : code128Bars(value);

  // The symbol's width in modules. The last bar ends at
  // `lastBar.x + lastBar.width`, and the quiet zone after it is one
  // module — a scanner needs a light margin to find the start of the
  // symbol.
  const moduleCount =
    bars.length === 0
      ? 0
      : bars[bars.length - 1].x + bars[bars.length - 1].width + 1;

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-1.5 rounded-md bg-white px-4 py-3.5",
        className,
      )}
    >
      {bars.length > 0 ? (
        <svg
          viewBox={`0 0 ${moduleCount} 40`}
          preserveAspectRatio="none"
          className="h-10 w-[72%] max-w-[190px]"
          role="img"
          aria-label={`Barcode ${value}`}
        >
          {bars.map((bar, index) => (
            <rect
              key={index}
              x={bar.x}
              y={0}
              width={bar.width}
              height={40}
              fill="#101814"
            />
          ))}
        </svg>
      ) : null}

      <span className="font-mono text-[10.5px] font-medium tracking-[0.16em] text-[#18211d]">
        {value}
      </span>
    </div>
  );
}
