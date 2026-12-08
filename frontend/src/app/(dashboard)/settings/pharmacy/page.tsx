"use client";

/**
 * The pharmacy profile page.
 *
 * **The profile is the server's.** `GET /api/v1/settings/pharmacy`
 * returns the shop's own row, and the form below is that answer.
 *
 * The table, the model and the migration have always existed —
 * migration `0001_initial_schema.py` creates the table and seeds one
 * row — and `receipt_service.py` has always read it to print the
 * pharmacy's name, address, phone, licence and logo on the receipt.
 * What was missing was the schema and the route, so there was nothing
 * for the screen to read.
 *
 * The old page was worse than empty. It typed in **"BunotiQ
 * Pharmacy"**, **"Dr. James Taylor"**, an established year of 2020, a
 * licence number of **`PH-2024-NYC-00123`** — a New York licence for a
 * pharmacy in Dhaka — a registration number of `REG-NY-2024-0456`, a
 * **tax ID of `12-3456789`**, and a licence expiry of **2025-12-31**,
 * which is in the past. Every one of those was invented, and every one
 * of them was saved nowhere. The "Upload Logo" button had no handler
 * at all.
 *
 * **There are two identity rows in the schema, and this is the second
 * one.** `business_settings` carries the shop's trading name and the
 * receipt's paper and toggles, and it is served by
 * `GET /api/v1/settings/business` — that row is editable too. This row
 * carries the pharmacy's *registered* identity: the licence, the logo
 * and the owner's signature. Neither reads the other.
 */

import { PageHeader } from "@/components/layout/page-header";
import { ResourceState } from "@/components/ui/resource-state";
import { PharmacyProfileForm } from "@/components/settings/pharmacy-profile";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { fetchPharmacyProfile } from "@/lib/api/pharmacy";

export default function PharmacyProfilePage() {
  const { t } = useMessages();
  const profile = useResource(() => fetchPharmacyProfile(), []);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.pharmacy.title")}
        description={t("settings.pharmacy.subtitle")}
      />

      <ResourceState
        loading={profile.loading}
        error={profile.error}
        onRetry={profile.reload}
      >
        {profile.data ? (
          <PharmacyProfileForm
            profile={profile.data}
            onChanged={profile.reload}
          />
        ) : null}
      </ResourceState>
    </div>
  );
}
