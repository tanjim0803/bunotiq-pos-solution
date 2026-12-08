/**
 * The tax rules — the shop's tax configuration.
 *
 * **The rate is a ratio, and it is a string.** `0.1500` is 15%, at the
 * column's own scale (`NUMERIC(7,4)`). It travels as a string because
 * a JSON number becomes a float on the way to the client, and a float
 * cannot hold every rate exactly.
 *
 * **The screen shows a percentage, the server holds a ratio.** The
 * operator thinks in percent — "15%" — and the server thinks in a
 * ratio — `0.1500`. The conversion happens at the screen's edge and
 * **only** there: what the operator types is turned into a ratio on the
 * way in, and the server's ratio is turned back into a percentage on
 * the way out. The server's own value is what is sent back, unchanged,
 * so a rule that the server stored at `0.1500` never becomes `0.15`
 * because the browser round-tripped it.
 *
 * **The rate is provisional.** DEC-7 leaves it pending the pilot
 * pharmacy, so the screen does not ship a default rate: the list is
 * whatever the shop has configured, and an empty list means the shop
 * has configured nothing — which resolves every sale to zero tax, a
 * valid and tested configuration.
 */

import { del, get, patch, post } from "@/lib/offline/api";

/** The tax types the server accepts — the table's `CHECK` allows exactly these. */
export const TAX_TYPES = ["sales", "exempt", "purchase"] as const;

export type TaxType = (typeof TAX_TYPES)[number];

/** One tax rule, as the server holds it. */
export type TaxRule = {
  id: string;
  /** The rule's short code. Unique among the **active** rules. */
  code: string;
  name: string;
  /** The rate, as a **ratio** at `NUMERIC(7,4)`: `"0.1500"` is 15%. */
  rate: string;
  tax_type: TaxType;
  /** Whether the tax is already inside the shelf price. */
  tax_included_in_price: boolean;
  applies_to_medicine_category_id: string | null;
  /** Whether this is **the** default rule for its type. */
  is_default: boolean;
  /** Whether the rule is in force. */
  is_active: boolean;
  effective_from: string | null;
  effective_to: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
};

/** The body for creating a rule. */
export type TaxRuleCreate = {
  code: string;
  name: string;
  /** The rate, as a **ratio**: `"0.1500"` is 15%. */
  rate: string;
  tax_type?: TaxType;
  tax_included_in_price?: boolean;
  is_default?: boolean;
};

/** The body for changing a rule. Every field is optional. */
export type TaxRuleUpdate = Partial<{
  name: string;
  rate: string;
  tax_type: TaxType;
  tax_included_in_price: boolean;
  is_default: boolean;
  is_active: boolean;
}>;

type Envelope<T> = { data: T };

/** The query the rules list takes. */
export type TaxRuleQuery = {
  is_active?: boolean;
  tax_type?: TaxType;
  code?: string;
  page?: number;
  page_size?: number;
};

/** The tax rules, the default first. */
export async function listTaxRules(
  query?: TaxRuleQuery,
): Promise<TaxRule[]> {
  const body = await get<TaxRule[]>("/tax-rules", query);
  return body;
}

/** One tax rule. */
export async function fetchTaxRule(id: string): Promise<TaxRule> {
  const body = await get<Envelope<TaxRule>>(`/tax-rules/${id}`);
  return body.data;
}

/** Create a tax rule. */
export async function createTaxRule(
  payload: TaxRuleCreate,
): Promise<TaxRule> {
  const body = await post<Envelope<TaxRule>>("/tax-rules", payload);
  return body.data;
}

/** Change a tax rule. */
export async function updateTaxRule(
  id: string,
  changes: TaxRuleUpdate,
): Promise<TaxRule> {
  const body = await patch<Envelope<TaxRule>>(`/tax-rules/${id}`, changes);
  return body.data;
}

/**
 * Delete a rule that has never been used on a sale.
 *
 * A rule that **has** been used is refused by the server with
 * `409 tax_rule.in_use` and is **deactivated** instead — the sale
 * lines reference it, and a receipt must be able to say which rule
 * priced it.
 */
export async function deleteTaxRule(id: string): Promise<void> {
  await del<void>(`/tax-rules/${id}`);
}

/**
 * The rate as a **percentage**, for the screen.
 *
 * `"0.1500"` → `15`. The screen shows percentages because that is how
 * a tax rate is spoken about; the server holds a ratio.
 */
export function rateToPercent(rate: string): string {
  const parsed = Number(rate);
  if (!Number.isFinite(parsed)) return "0";
  // Four decimal places of ratio → at most two of percentage, with the
  // trailing zeros taken off: 0.1500 → 15, 0.1750 → 17.5.
  return String(Number((parsed * 100).toFixed(2)));
}

/**
 * A percentage as the **ratio** the server holds.
 *
 * `15` → `"0.1500"`. The inverse of `rateToPercent`, and the only
 * place the two scales meet on the client.
 */
export function percentToRate(percent: string): string {
  const parsed = Number(percent);
  if (!Number.isFinite(parsed)) return "0.0000";
  return (parsed / 100).toFixed(4);
}
