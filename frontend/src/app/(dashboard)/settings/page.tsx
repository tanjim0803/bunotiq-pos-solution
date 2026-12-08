"use client";

/**
 * The general settings page.
 *
 * **Every value is the server's.** The page reads
 * `GET /settings/business` — the same row the receipt and the till
 * read — and saves back to it. There is no hardcoded default in the
 * markup: the old page had "BunotiQ Pharmacy", "New York", "USD" and
 * five US timezones typed into it, in a country where the pharmacy
 * trades in taka and dates its business in Dhaka.
 *
 * **The fields the server does not have are not offered.** The old page
 * asked for a pharmacy address, a city, a state, a ZIP code and a
 * language. The business settings row has none of them: the address
 * lives on the `pharmacy_profile` table, which has its own screen at
 * `/settings/pharmacy`, and the language lives on the staff member, not
 * on the shop.
 *
 * **The currency and the timezone are the shop's.** They are read-only
 * here, because changing the currency under a ledger of prices and
 * taxes is not a settings edit — it is a migration, and the server
 * does not offer one.
 */

import { useMemo, useState } from "react";
import { Check, Loader2, TriangleAlert } from "lucide-react";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { SelectField, TextField } from "@/components/settings/form-controls";
import { useBusinessSettings } from "@/components/settings/business-settings-provider";
import type {
  BusinessSettings,
  BusinessSettingsUpdate,
} from "@/lib/api/settings";
import { cn } from "@/lib/utils";

/**
 * The rounding rules the server accepts.
 *
 * The server's `CHECK` constraint allows exactly these four, and the
 * old form offered `nearest`, `up` and `down` — **none of which the
 * server accepts**. Choosing "Up to the next taka" would have been
 * refused with a constraint error.
 */
const roundingRules = [
  { value: "none", label: "None — the amount is not rounded" },
  { value: "nearest_0.01", label: "Nearest 0.01" },
  { value: "nearest_0.05", label: "Nearest 0.05" },
  { value: "nearest_0.10", label: "Nearest 0.10" },
];

const businessTypes = [
  { value: "retail", label: "Retail Pharmacy" },
  { value: "hospital", label: "Hospital Pharmacy" },
  { value: "wholesale", label: "Wholesale / Distribution" },
  { value: "clinic", label: "Clinic Pharmacy" },
];

export default function GeneralSettingsPage() {
  const { settings, loading, error } = useBusinessSettings();

  if (loading && !settings) {
    return (
      <div className="space-y-5">
        <SettingsHeader
          title="General Settings"
          description="The shop's own settings."
        />
        <p className="flex items-center gap-2 py-8 text-[12.5px] text-faint">
          <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          Loading the settings…
        </p>
      </div>
    );
  }

  if (error && !settings) {
    return (
      <div className="space-y-5">
        <SettingsHeader
          title="General Settings"
          description="The shop's own settings."
        />
        <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
          <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            The settings could not be loaded
          </p>
          <p className="mt-1.5 text-[12px] text-subtle">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!settings) return null;

  // The form is keyed on the moment the settings were last written, so
  // a save or a background refresh discards the old form rather than
  // reaching in and resetting what somebody is typing.
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="General Settings"
        description="The shop's own settings."
      />
      <SettingsFields key={settings.updated_at ?? "initial"} settings={settings} />
    </div>
  );
}

/** The form, once the settings have arrived. */
function SettingsFields({ settings }: { settings: BusinessSettings }) {
  const { save } = useBusinessSettings();

  /** What the operator has actually changed. */
  const [changes, setChanges] = useState<BusinessSettingsUpdate>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const dirty = useMemo(
    () => Object.keys(changes).length > 0,
    [changes],
  );

  function set<K extends keyof BusinessSettingsUpdate>(
    key: K,
    value: BusinessSettingsUpdate[K],
  ) {
    setSaved(false);
    setSaveError(null);
    setChanges((current) => ({ ...current, [key]: value }));
  }

  async function submit() {
    setSaving(true);
    setSaveError(null);

    try {
      await save(changes);
      setChanges({});
      setSaved(true);
    } catch (caught) {
      setSaveError(
        caught instanceof Error
          ? caught.message
          : "The settings could not be saved.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <SettingsSection title="The shop">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label="Business name"
            value={changes.business_name ?? settings.business_name}
            onChange={(event) => set("business_name", event.target.value)}
            hint="This is the name printed on every receipt."
          />
          <SelectField
            label="Business type"
            value={
              changes.business_type ?? settings.business_type ?? "retail"
            }
            onChange={(event) => set("business_type", event.target.value)}
            options={businessTypes}
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Regional">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label="Currency"
            value={`${settings.currency_code} — ${settings.currency_symbol}`}
            readOnly
            hint="The currency is fixed by the ledger's own columns."
          />
          <TextField
            label="Timezone"
            value={settings.timezone}
            readOnly
            hint="The business date is this zone's date."
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Rounding">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <SelectField
            label="Rounding rule"
            value={changes.rounding_rule ?? settings.rounding_rule}
            onChange={(event) => set("rounding_rule", event.target.value)}
            options={roundingRules}
            hint="Applied once, at the total, and the receipt shows the same total as the ledger."
          />
          <TextField
            label="Rounding amount"
            type="number"
            step="0.01"
            min="0"
            value={changes.rounding_amount ?? settings.rounding_amount}
            onChange={(event) => set("rounding_amount", event.target.value)}
          />
        </div>
      </SettingsSection>

      {/* The save bar. It is only there when there is something to save,
          so a screen that is merely being read does not invite a click
          that changes nothing. */}
      <div
        className={cn(
          "sticky bottom-4 flex flex-wrap items-center justify-end gap-3 rounded-lg border border-line bg-panel/95 px-4 py-3 shadow-lg backdrop-blur transition-opacity",
          !dirty && !saved && !saveError && "pointer-events-none opacity-0",
        )}
      >
        {saveError ? (
          <p className="mr-auto flex items-center gap-1.5 text-[12px] font-medium text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            {saveError}
          </p>
        ) : null}

        {saved && !saveError ? (
          <p className="mr-auto flex items-center gap-1.5 text-[12px] font-medium text-positive">
            <Check className="size-3.5 shrink-0" strokeWidth={2.4} />
            Saved
          </p>
        ) : null}

        <button
          type="button"
          onClick={() => {
            setChanges({});
            setSaved(false);
            setSaveError(null);
          }}
          disabled={!dirty || saving}
          className="h-9 rounded-md border border-line px-3.5 text-[12.5px] font-medium text-body transition-colors hover:bg-surface-hover disabled:opacity-50"
        >
          Discard
        </button>

        <button
          type="button"
          onClick={submit}
          disabled={!dirty || saving}
          className="inline-flex h-9 items-center gap-1.5 rounded-md border border-primary bg-primary px-4 text-[12.5px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
        >
          {saving ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : null}
          Save changes
        </button>
      </div>
    </>
  );
}
