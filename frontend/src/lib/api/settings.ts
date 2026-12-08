/**
 * The settings' client.
 *
 * The settings are read by the till, the printer and the dashboard.
 * The shop's name, its currency and its invoice format all come from
 * here, so there is one place that says what the shop is called.
 *
 * **The bank accounts and the appearance are the owner's own rows.**
 * The bank details are what the shop takes money into and what an
 * invoice prints; the palette is what every screen in the shop is
 * painted with. Both are read and written through the server, and both
 * are gated on a permission the till does not hold.
 */

import { del, get, patch, post, put } from "@/lib/offline/api";

/** The pharmacy's business settings. */
export type BusinessSettings = {
  business_name: string;
  business_type: string | null;
  currency_code: string;
  currency_symbol: string;
  timezone: string;
  locale: string;
  invoice_prefix: string;
  invoice_number_format: string;
  fiscal_year_start_month: number;
  rounding_rule: string;
  rounding_amount: string;
  default_credit_limit: string;
  allow_negative_stock: boolean;
  receipt_footer: string | null;
  receipt_terms: string | null;
  paper_size: string;
  receipt_show_logo: boolean;
  receipt_show_tax_breakdown: boolean;
  receipt_show_discount_lines: boolean;
  receipt_show_signature: boolean;
  receipt_auto_print: boolean;
  low_stock_alert_enabled: boolean;
  expiry_alert_days: number;
  updated_at: string | null;
};

/** The settings that may be changed. */
export type BusinessSettingsUpdate = Partial<
  Omit<BusinessSettings, "updated_at">
>;

type Envelope<T> = { data: T };

/** Read the business settings. */
export async function fetchBusinessSettings(): Promise<BusinessSettings> {
  const body = await get<Envelope<BusinessSettings>>("/settings/business");
  return body.data;
}

/** Change the business settings. */
export async function saveBusinessSettings(
  changes: BusinessSettingsUpdate,
): Promise<BusinessSettings> {
  const body = await put<Envelope<BusinessSettings>>(
    "/settings/business",
    changes,
  );
  return body.data;
}

// --- the bank accounts --------------------------------------------------------

/**
 * One of the shop's bank accounts.
 *
 * **The account number is a string, and it is carried whole.** The owner
 * typed it in and needs to read it back to check it against the bank's
 * own paper. It is redacted from the **server's logs**, not from the
 * owner — a screen that showed `**** 4507` would leave the owner
 * unable to tell which of their accounts they are looking at.
 */
export type BankAccount = {
  id: string;
  bank_name: string;
  account_name: string;
  account_number: string;
  /** The Bangladesh routing identifier. */
  routing_number: string | null;
  branch: string | null;
  /** Whether this is **the** account printed on an invoice. */
  is_default: boolean;
  /** Whether the account is still in use. */
  is_active: boolean;
  /** When the account was retired. A retired account is never listed. */
  deleted_at: string | null;
  created_at: string | null;
  updated_at: string | null;
};

/** The body for adding a bank account. */
export type BankAccountCreate = {
  bank_name: string;
  account_name: string;
  account_number: string;
  routing_number?: string | null;
  branch?: string | null;
  is_default?: boolean;
};

/**
 * The body for changing a bank account.
 *
 * **Every field is optional, and an omitted field is left alone.**
 * A field sent as `""` is **cleared** — that is how a browser says
 * "the operator emptied this" — which is a different instruction from
 * "leave it alone", and the server keeps the two apart.
 */
export type BankAccountUpdate = Partial<{
  bank_name: string;
  account_name: string;
  account_number: string;
  routing_number: string | null;
  branch: string | null;
  is_default: boolean;
  is_active: boolean;
}>;

/**
 * The shop's bank accounts.
 *
 * **The answer is a bare array** — no envelope. The default comes
 * first.
 *
 * **A retired account is never listed.** It survives on the server so
 * that a printed invoice keeps its reference, but it is not one of the
 * shop's accounts any more. An **inactive** account is still the
 * shop's, and is listed only when the caller asks for it.
 */
export async function fetchBankAccounts(options?: {
  include_inactive?: boolean;
}): Promise<BankAccount[]> {
  return get<BankAccount[]>("/settings/bank-accounts", options);
}

/** Add one of the shop's bank accounts. */
export async function createBankAccount(
  body: BankAccountCreate,
): Promise<BankAccount> {
  const envelope = await post<Envelope<BankAccount>>(
    "/settings/bank-accounts",
    body,
  );
  return envelope.data;
}

/**
 * Change one of the shop's bank accounts.
 *
 * **Only the fields that changed are sent.** The server treats an
 * omitted field as "leave it alone".
 */
export async function updateBankAccount(
  id: string,
  changes: BankAccountUpdate,
): Promise<BankAccount> {
  const envelope = await patch<Envelope<BankAccount>>(
    `/settings/bank-accounts/${id}`,
    changes,
  );
  return envelope.data;
}

/**
 * Retire one of the shop's bank accounts.
 *
 * **This is a soft delete, and the reason is paper.** The bank details
 * appear on an invoice, and an invoice is a document that has already
 * been handed to a customer. The server sets `deleted_at` and the row
 * survives, so the shop can still answer "which account did we print
 * on that invoice?".
 */
export async function deleteBankAccount(id: string): Promise<void> {
  await del<void>(`/settings/bank-accounts/${id}`);
}

// --- the appearance ----------------------------------------------------------

/**
 * The shop's palette override.
 *
 * **The palette is an override, not the palette.** The design system's
 * colours are compiled into `globals.css` and stay there — the build
 * must not depend on a database to be legible. What this carries is
 * what the shop has **changed**, keyed by CSS custom property, and the
 * frontend applies it as a CSS-variable override on top of the
 * compiled palette.
 *
 * **An empty map is a valid answer** — it means the shop uses the
 * application's own colours, which is where every shop starts.
 */
export type Appearance = {
  palette: Record<string, string>;
  updated_at: string | null;
};

/** Read the shop's palette override. */
export async function fetchAppearance(): Promise<Appearance> {
  const body = await get<Envelope<Appearance>>("/settings/appearance");
  return body.data;
}

/**
 * Replace the shop's palette override.
 *
 * **The whole map is replaced, not merged.** A `PUT` carries the
 * complete map the shop wants, so a token the operator has removed
 * from the palette is removed from the override too.
 *
 * An **empty map** is allowed and means "use the application's own
 * colours": that is how an operator takes an override off entirely.
 */
export async function saveAppearance(
  palette: Record<string, string>,
): Promise<Appearance> {
  const body = await put<Envelope<Appearance>>("/settings/appearance", {
    palette,
  });
  return body.data;
}
