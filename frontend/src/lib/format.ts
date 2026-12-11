/**
 * Locale-aware formatting for money, numbers and dates.
 *
 * **The currency is BDT.** The pharmacy is in Bangladesh; a receipt that
 * says USD is not a receipt. The old formatter hardcoded `"en-US"` and
 * `USD`, which was wrong on both counts.
 *
 * **The digits are Latin in both locales.** Bangladeshi pharmacies use
 * Latin digits on medicine packs, on SKUs and on the till. A receipt that
 * mixes numeral systems — Bengali for the total, Latin for the batch
 * number — is harder to read than one that is consistently Latin, so
 * `numberingSystem: "latn"` is set explicitly rather than left to the
 * locale's default.
 *
 * **The grouping is South Asian.** The totals group as `1,25,000`
 * (lakh), not `125,000`. A cashier reading a lakh-grouped total at a
 * glance is the whole point of the grouping.
 *
 * That grouping is not free from the locale tag, and the obvious
 * choice is wrong: **`en-BD` resolves to plain `en` in ICU**, which
 * groups as `125,000`. `bn-BD` does group in lakhs, but it also gives
 * Bengali month names — which is wanted for Bangla and *not* wanted for
 * English. `en-IN` is the tag that gives English names with lakh
 * grouping, so that is what the English locale maps to. The map was
 * checked against the runtime's ICU, not assumed.
 *
 * **The dates are Dhaka's.** The business date is the pharmacy's date,
 * not the browser's. A till in Dhaka and a browser in UTC can disagree
 * about what day it is, and the difference shows up on the receipt.
 *
 * The **server's** values are always authoritative for money and
 * quantities — these functions format what the server said, they never
 * recompute it.
 */

import type { Locale } from "@/lib/i18n";

/** The currency the pharmacy trades in. */
export const CURRENCY_CODE = "BDT";

/** The pharmacy's timezone. The business date is this zone's date. */
export const BUSINESS_TIME_ZONE = "Asia/Dhaka";

/**
 * The `Intl` locale for each catalogue locale.
 *
 * `en-IN` rather than `en-US`, because the *grouping* is what the
 * pharmacist reads, and the grouping is South Asian. `en-BD` would
 * look right and be wrong — ICU resolves it to plain `en`, which groups
 * as `125,000`. `en-IN` groups as `1,25,000` and still writes the
 * month names in English.
 *
 * `bn-BD` supplies both the Bengali month names and the lakh grouping.
 */
const INTL_LOCALES: Record<Locale, string> = {
  en: "en-IN",
  bn: "bn-BD",
};

/** The `Intl` locale for a catalogue locale. */
export function intlLocale(locale: Locale): string {
  return INTL_LOCALES[locale] ?? INTL_LOCALES.en;
}

/**
 * The shared `Intl.NumberFormat` options.
 *
 * `latn` keeps the digits Latin in both locales. `useGrouping` is on, and
 * the `en-IN` / `bn-BD` locale supplies the lakh grouping.
 *
 * The options are the **same** for both locales — the difference between
 * them is the locale tag, not the options — so there is nothing to pass
 * in.
 */
function numberOptions(): Intl.NumberFormatOptions {
  return { numberingSystem: "latn", useGrouping: true };
}

/**
 * A money amount.
 *
 * The value is a **string** from the server, in the column's own scale —
 * `12.50` is twelve taka fifty poisha, and a float would round what the
 * customer pays. The string is parsed exactly, not through a float.
 */
export function formatCurrency(
  value: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    style: "currency",
    currency: CURRENCY_CODE,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * A money amount, with the currency symbol but **no** fraction digits.
 *
 * For a column header or a summary where the paise are noise — but the
 * paise are still *there*, they are just not shown. This never rounds
 * the underlying value.
 */
export function formatCurrencyWhole(
  value: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    style: "currency",
    currency: CURRENCY_CODE,
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}

/**
 * A money amount with an explicit sign.
 *
 * Used for a credit or a debit on a ledger line, where the direction is
 * the point.
 */
export function formatSignedCurrency(
  value: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";

  const sign = amount < 0 ? "-" : "+";
  return `${sign}${formatCurrency(Math.abs(amount), locale)}`;
}

/**
 * A plain number.
 *
 * Counts, quantities and page numbers. A **quantity** is a whole
 * number of units, so it renders with no fraction digits — the
 * three-digit default only affects a value that already carries them
 * (a chart figure, say), and never pads an integer.
 */
export function formatNumber(
  value: string | number | null | undefined,
  locale: Locale = "en",
  options?: { maximumFractionDigits?: number },
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    minimumFractionDigits: 0,
    maximumFractionDigits: options?.maximumFractionDigits ?? 3,
  }).format(amount);
}

/**
 * A quantity — a whole number of units.
 *
 * A quantity is an **integer count of whole units** (`"10"`), never a
 * fraction: the column is `INTEGER`, so there is no scale to preserve
 * and `10` must never render as `10.000`.
 */
export function formatQuantity(
  value: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}

/**
 * A date, in the pharmacy's timezone.
 *
 * `dd MMM yyyy` in English — `06 Dec 2026` — and the Bengali month names
 * in Bangla.
 */
export function formatDate(
  value: string | Date | null | undefined,
  locale: Locale = "en",
): string {
  const date = toDate(value);
  if (date === null) return "";

  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: BUSINESS_TIME_ZONE,
    day: "2-digit",
    month: "short",
    year: "numeric",
    numberingSystem: "latn",
  }).format(date);
}

/**
 * A date and time, in the pharmacy's timezone.
 */
export function formatDateTime(
  value: string | Date | null | undefined,
  locale: Locale = "en",
): string {
  const date = toDate(value);
  if (date === null) return "";

  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: BUSINESS_TIME_ZONE,
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    numberingSystem: "latn",
  }).format(date);
}

/**
 * A time of day, in the pharmacy's timezone.
 */
export function formatTime(
  value: string | Date | null | undefined,
  locale: Locale = "en",
): string {
  const date = toDate(value);
  if (date === null) return "";

  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: BUSINESS_TIME_ZONE,
    hour: "2-digit",
    minute: "2-digit",
    numberingSystem: "latn",
  }).format(date);
}

/**
 * A percentage, from the server's **rate**.
 *
 * A tax rate is a ratio — `0.1500` is 15% — while a discount is a
 * percentage number — `10.0000` is 10%. The two scales meet here and
 * nowhere else.
 */
export function formatPercent(
  rate: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(rate);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    style: "percent",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * A discount, from the server's **percentage number**.
 *
 * `10.0000` is 10%, so the value is divided by a hundred and then
 * formatted as a percentage. It is the mirror image of `formatPercent`,
 * and the two must never be confused.
 */
export function formatDiscountPercent(
  percent: string | number | null | undefined,
  locale: Locale = "en",
): string {
  const amount = parseAmount(percent);
  if (amount === null) return "";

  return new Intl.NumberFormat(intlLocale(locale), {
    ...numberOptions(),
    style: "percent",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(amount / 100);
}

/**
 * The amount as a plain number, for an `<input>`.
 *
 * A form field needs the digits and nothing else — no currency symbol,
 * no grouping, no fraction padding. The label beside it says what the
 * unit is.
 */
export function formatAmountForInput(
  value: string | number | null | undefined,
): string {
  const amount = parseAmount(value);
  if (amount === null) return "";
  return amount.toFixed(2);
}

/**
 * The amount as a number, for a computation.
 *
 * The **only** place a server amount becomes a JavaScript number, and it
 * is for arithmetic the browser must do before sending it back — a
 * quantity typed into a cart. The server recomputes everything that
 * matters.
 */
export function parseAmount(
  value: string | number | null | undefined,
): number | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;

  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

/**
 * A date, from a server string.
 *
 * The server sends a `DATE` as `2026-12-06` and a `TIMESTAMPTZ` as an
 * ISO-8601 string with an offset. A bare `YYYY-MM-DD` is read as **UTC
** midnight**, because that is what the server meant — the business date
is a calendar date, not an instant — and the formatter then renders it in
the pharmacy's zone.
 */
function toDate(value: string | Date | null | undefined): Date | null {
  if (value === null || value === undefined || value === "") return null;
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;

  const bare = /^\d{4}-\d{2}-\d{2}$/.test(value);
  const parsed = new Date(bare ? `${value}T00:00:00Z` : value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}
