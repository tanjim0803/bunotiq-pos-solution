/**
 * The business settings' client.
 *
 * The settings are read by the till, the printer and the dashboard.
 * The shop's name, its currency and its invoice format all come from
 * here, so there is one place that says what the shop is called.
 */

import { get, put } from "@/lib/offline/api";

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
