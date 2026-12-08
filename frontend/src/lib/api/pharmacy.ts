/**
 * The pharmacy profile — the identity printed on receipts.
 *
 * **This is the shop's own row.** The old screen typed in
 * `"BunotiQ Pharmacy"`, `"Dr. James Taylor"`, an established year of
 * 2020, a licence number of `PH-2024-NYC-00123` — a New York licence
 * for a pharmacy in Dhaka — a registration number of `REG-NY-2024-0456`,
 * a **tax ID of `12-3456789`**, and a licence expiry of **2025-12-31**,
 * which is in the past. Every one of those was invented, and every one
 * of them was saved nowhere. The "Upload Logo" button had no handler
 * at all.
 *
 * **The profile is not the business settings.** There are genuinely
 * two identity rows in the schema: `business_settings` carries the
 * shop's trading name and the receipt's paper and toggles, and
 * `pharmacy_profile` carries the pharmacy's *registered* identity — the
 * licence, the logo and the owner's signature. Neither reads the other,
 * and this module reads the second one.
 *
 * **`nid_number` is not here.** It is the owner's national ID. The
 * server's response schema does not name it, so there is nothing to
 * read and nothing to send — a PATCH naming it is refused with a
 * `422` rather than being quietly dropped.
 */

import { get, patch } from "@/lib/offline/api";

/** The pharmacy profile, as the server holds it. */
export type PharmacyProfile = {
  id: string;
  /** The pharmacy's registered name — the one on the licence. */
  pharmacy_name: string;
  /** The name the shop trades under, if it differs. */
  trade_name: string | null;
  address_line1: string | null;
  address_line2: string | null;
  area: string | null;
  city: string | null;
  postal_code: string | null;
  /** The two-letter country code, `BD` by default. */
  country_code: string;
  phone: string | null;
  email: string | null;
  /** The pharmacy's registration or licence number. */
  license_number: string | null;
  logo_url: string | null;
  owner_name: string | null;
  owner_signature_url: string | null;
  created_at: string;
  updated_at: string;
};

/**
 * The fields that may be changed. Every one is optional, and an
 * omitted field is left alone — the row is a receipt's header, and a
 * partial update that cleared everything would wipe the name printed
 * on every receipt.
 */
export type PharmacyProfileUpdate = Partial<{
  pharmacy_name: string;
  trade_name: string;
  address_line1: string;
  address_line2: string;
  area: string;
  city: string;
  postal_code: string;
  country_code: string;
  phone: string;
  email: string;
  license_number: string;
  logo_url: string;
  owner_name: string;
  owner_signature_url: string;
}>;

type Envelope<T> = { data: T };

/** Read the pharmacy profile. */
export async function fetchPharmacyProfile(): Promise<PharmacyProfile> {
  const body = await get<Envelope<PharmacyProfile>>("/settings/pharmacy");
  return body.data;
}

/** Change the pharmacy profile. */
export async function savePharmacyProfile(
  changes: PharmacyProfileUpdate,
): Promise<PharmacyProfile> {
  const body = await patch<Envelope<PharmacyProfile>>(
    "/settings/pharmacy",
    changes,
  );
  return body.data;
}
