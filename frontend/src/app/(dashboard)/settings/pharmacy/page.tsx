"use client";

/**
 * The pharmacy profile page.
 *
 * **There is no endpoint for this yet.** The `pharmacy_profile` **table**
 * and model exist — migration `0001_initial_schema.py` creates the table
 * and seeds one row — but there is **no schema and no route**. Its only
 * consumer is `receipt_service.py`, which prints the pharmacy's name,
 * address, phone, licence and logo on the receipt.
 *
 * The old page was worse than empty. It typed in **"BunotiQ Pharmacy"**,
 * **"Dr. James Taylor"**, an established year of 2020, a licence number
 * of **`PH-2024-NYC-00123`** — a New York licence for a pharmacy in
 * Dhaka — a registration number of `REG-NY-2024-0456`, a **tax ID of
 * `12-3456789`**, and a licence expiry of **2025-12-31**, which is in
 * the past. Every one of those was invented, and every one of them was
 * saved nowhere. The "Upload Logo" button had no handler at all.
 *
 * **There are two identity rows in the schema, and only one is
 * editable.** `business_settings` carries its own `business_name`,
 * `receipt_footer`, `receipt_terms` and the receipt's paper and toggles,
 * and it is served by `GET /api/v1/settings/business` — that row **is**
 * editable today. `pharmacy_profile` is the other one, and it is not.
 * The page says so and links to the row that can be edited, rather than
 * pretending the second row is the first.
 */

import Link from "next/link";
import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function PharmacyProfilePage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.pharmacy.title")}
        description={t("settings.pharmacy.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.pharmacyProfile} />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.pharmacy.whereTheIdentityLives.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.pharmacy.whereTheIdentityLives.detail")}
        </p>

        <Link
          href="/settings/business"
          className="mt-3 inline-block text-[12.5px] font-medium text-brand-strong underline underline-offset-2"
        >
          {t("settings.pharmacy.goToBusinessSettings")}
        </Link>
      </div>
    </div>
  );
}
