"use client";

/**
 * The pharmacy profile screen.
 *
 * **Every field here is the shop's own.** The form is populated from
 * the row the server holds, and what is saved goes back to the server.
 * There are no defaults typed into it.
 *
 * The old screen was worse than empty. It typed in **"BunotiQ
 * Pharmacy"**, **"Dr. James Taylor"**, an established year of 2020, a
 * licence number of **`PH-2024-NYC-00123`** — a New York licence for a
 * pharmacy in Dhaka — a registration number of `REG-NY-2024-0456`, a
 * **tax ID of `12-3456789`**, and a licence expiry of **2025-12-31**,
 * which is in the past. Every one of those was invented, and every one
 * of them was saved nowhere. The "Upload Logo" button had no handler at
 * all.
 *
 * **Only the changed fields are sent.** The row is a receipt's header,
 * so a partial update that cleared everything would wipe the name
 * printed on every receipt because somebody corrected a phone number.
 *
 * **There are two identity rows, and this is the second one.** The
 * business settings carry the shop's trading name and the receipt's
 * paper and toggles; this row carries the pharmacy's *registered*
 * identity — the licence, the logo and the owner's signature. Neither
 * reads the other.
 */

import { useMemo, useState } from "react";
import { Check, Loader2, TriangleAlert } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import { TextField } from "@/components/settings/form-controls";
import { ActionButton } from "@/components/ui/action-button";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { savePharmacyProfile } from "@/lib/api/pharmacy";
import type {
  PharmacyProfile,
  PharmacyProfileUpdate,
} from "@/lib/api/pharmacy";

/**
 * The fields the form edits, in the order they appear.
 *
 * `nid_number` is **not** in this list and **not** in the API module's
 * type: it is the owner's national ID, and the server's response
 * schema does not name it either. There is no field to read and no
 * field to send.
 */
const FIELDS = [
  "pharmacy_name",
  "trade_name",
  "address_line1",
  "address_line2",
  "area",
  "city",
  "postal_code",
  "country_code",
  "phone",
  "email",
  "license_number",
  "logo_url",
  "owner_name",
  "owner_signature_url",
] as const;

export function PharmacyProfileForm({
  profile,
  onChanged,
}: {
  profile: PharmacyProfile;
  onChanged: () => void;
}) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  /** What the operator has actually changed. */
  const [changes, setChanges] = useState<PharmacyProfileUpdate>({});
  const [saved, setSaved] = useState(false);

  const dirty = useMemo(() => Object.keys(changes).length > 0, [changes]);

  function set<K extends keyof PharmacyProfileUpdate>(
    key: K,
    value: PharmacyProfileUpdate[K],
  ) {
    setSaved(false);
    setChanges((current) => ({ ...current, [key]: value }));
  }

  async function submit() {
    const failure = await run(() => savePharmacyProfile(changes));
    if (failure) return;

    setChanges({});
    setSaved(true);
    onChanged();
  }

  /** The value shown in a field: the change, or the server's. */
  function valueOf(key: (typeof FIELDS)[number]): string {
    const changed = changes[key];
    if (typeof changed === "string") return changed;
    const original = profile[key];
    return original ?? "";
  }

  return (
    <div className="space-y-5">
      <SettingsSection
        title={t("settings.pharmacy.identity.title")}
        description={t("settings.pharmacy.identity.detail")}
      >
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label={t("settings.pharmacy.form.pharmacyName")}
            value={valueOf("pharmacy_name")}
            onChange={(event) => set("pharmacy_name", event.target.value)}
            hint={t("settings.pharmacy.form.pharmacyNameHint")}
          />

          <TextField
            label={t("settings.pharmacy.form.tradeName")}
            value={valueOf("trade_name")}
            onChange={(event) => set("trade_name", event.target.value)}
            hint={t("settings.pharmacy.form.tradeNameHint")}
          />
        </div>
      </SettingsSection>

      <SettingsSection title={t("settings.pharmacy.address.title")}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label={t("settings.pharmacy.form.addressLine1")}
            value={valueOf("address_line1")}
            onChange={(event) => set("address_line1", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.addressLine2")}
            value={valueOf("address_line2")}
            onChange={(event) => set("address_line2", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.area")}
            value={valueOf("area")}
            onChange={(event) => set("area", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.city")}
            value={valueOf("city")}
            onChange={(event) => set("city", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.postalCode")}
            value={valueOf("postal_code")}
            onChange={(event) => set("postal_code", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.countryCode")}
            value={valueOf("country_code")}
            onChange={(event) => set("country_code", event.target.value)}
            maxLength={2}
            hint={t("settings.pharmacy.form.countryCodeHint")}
          />
        </div>
      </SettingsSection>

      <SettingsSection title={t("settings.pharmacy.contact.title")}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label={t("settings.pharmacy.form.phone")}
            value={valueOf("phone")}
            onChange={(event) => set("phone", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.email")}
            type="email"
            value={valueOf("email")}
            onChange={(event) => set("email", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.ownerName")}
            value={valueOf("owner_name")}
            onChange={(event) => set("owner_name", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.ownerSignatureUrl")}
            value={valueOf("owner_signature_url")}
            onChange={(event) => set("owner_signature_url", event.target.value)}
            hint={t("settings.pharmacy.form.ownerSignatureUrlHint")}
          />
        </div>
      </SettingsSection>

      <SettingsSection title={t("settings.pharmacy.licence.title")}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label={t("settings.pharmacy.form.licenseNumber")}
            value={valueOf("license_number")}
            onChange={(event) => set("license_number", event.target.value)}
          />

          <TextField
            label={t("settings.pharmacy.form.logoUrl")}
            value={valueOf("logo_url")}
            onChange={(event) => set("logo_url", event.target.value)}
            hint={t("settings.pharmacy.form.logoUrlHint")}
          />
        </div>
      </SettingsSection>

      {error ? (
        <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
          <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            {error.message}
          </p>
        </div>
      ) : null}

      {saved && !error ? (
        <p className="flex items-center gap-1.5 text-[12.5px] font-medium text-positive">
          <Check className="size-3.5 shrink-0" strokeWidth={2.4} />
          {t("settings.pharmacy.saved")}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-end gap-2.5">
        <ActionButton
          variant="outline"
          size="sm"
          onClick={() => {
            setChanges({});
            setSaved(false);
          }}
          disabled={!dirty || busy}
        >
          {t("settings.pharmacy.discard")}
        </ActionButton>

        <ActionButton
          variant="primary"
          size="sm"
          onClick={submit}
          disabled={!dirty || busy}
        >
          {busy ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : null}
          {t("settings.pharmacy.save")}
        </ActionButton>
      </div>
    </div>
  );
}
