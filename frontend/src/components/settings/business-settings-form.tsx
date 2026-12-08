"use client";

/**
 * The business settings screen.
 *
 * **Every field here is the shop's own.** There are no defaults typed
 * into the screen: the form is populated from the settings the server
 * holds, and what is saved goes back to the server. A settings screen
 * with hardcoded values in it is a screen that shows the shop one thing
 * and tells the receipt another.
 *
 * **Only the changed fields are sent.** The whole row is rewritten on a
 * save, so sending everything would wipe the fields this form does not
 * show. The form tracks what the operator actually touched.
 */

import { useMemo, useState } from "react";
import { Check, Loader2, TriangleAlert } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/settings/form-controls";
import { SettingToggle } from "@/components/settings/setting-toggle";
import { SystemVersion } from "@/components/settings/system-version";
import { useBusinessSettings } from "@/components/settings/business-settings-provider";
import type {
  BusinessSettings,
  BusinessSettingsUpdate,
} from "@/lib/api/settings";
import { cn } from "@/lib/utils";

/**
 * The rounding rules the server accepts.
 *
 * The server's `CHECK` constraint allows exactly these four. The old
 * form offered `nearest`, `up` and `down` — **none of which the server
 * accepts** — so choosing any of them was refused with a constraint
 * error, and the shop could not round its totals at all.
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

export function BusinessSettingsForm() {
  const { settings, loading, error } = useBusinessSettings();

  if (loading && !settings) {
    return (
      <p className="flex items-center gap-2 py-8 text-[12.5px] text-faint">
        <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
        Loading the business settings…
      </p>
    );
  }

  if (error && !settings) {
    return (
      <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
        <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
          <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
          The business settings could not be loaded
        </p>
        <p className="mt-1.5 text-[12px] text-subtle">{error.message}</p>
      </div>
    );
  }

  if (!settings) return null;

  // The form is keyed on the moment the settings were last written.
  // When the server's answer changes — a save, or a background refresh
  // that brought a newer row — React throws the old form away and
  // mounts a new one with no unsaved edits. That is what keeps a
  // refresh from wiping what someone is typing, without an effect
  // reaching in and resetting state behind React's back.
  return (
    <BusinessSettingsFields
      key={settings.updated_at ?? "initial"}
      settings={settings}
    />
  );
}

function BusinessSettingsFields({
  settings,
}: {
  settings: BusinessSettings;
}) {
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
    <div className="space-y-5">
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
              changes.business_type ??
              settings.business_type ??
              "retail"
            }
            onChange={(event) => set("business_type", event.target.value)}
            options={businessTypes}
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Invoices">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label="Invoice prefix"
            value={changes.invoice_prefix ?? settings.invoice_prefix}
            onChange={(event) => set("invoice_prefix", event.target.value)}
            hint="Prepended to every invoice number."
          />
          <TextField
            label="Invoice number format"
            value={
              changes.invoice_number_format ?? settings.invoice_number_format
            }
            onChange={(event) =>
              set("invoice_number_format", event.target.value)
            }
            hint="The placeholders are {YYYY}, {MM}, {DD} and {SEQ}."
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

      <SettingsSection title="Stock">
        <div className="space-y-4">
          <SettingToggle
            title="Allow negative stock"
            description="When off, a sale is refused if the shelf does not hold enough."
            checked={
              changes.allow_negative_stock ?? settings.allow_negative_stock
            }
            onChange={(checked) => set("allow_negative_stock", checked)}
          />
          <SettingToggle
            title="Low stock alerts"
            description="Show the items at or below their reorder level."
            checked={
              changes.low_stock_alert_enabled ??
              settings.low_stock_alert_enabled
            }
            onChange={(checked) => set("low_stock_alert_enabled", checked)}
          />
          <TextField
            label="Expiry alert days"
            type="number"
            min="1"
            max="365"
            className="sm:max-w-[220px]"
            value={changes.expiry_alert_days ?? settings.expiry_alert_days}
            onChange={(event) =>
              set("expiry_alert_days", Number(event.target.value))
            }
            hint="How far ahead a batch is flagged as expiring."
          />
        </div>
      </SettingsSection>

      <SettingsSection title="The receipt">
        <div className="space-y-4">
          <TextAreaField
            label="Receipt footer"
            value={changes.receipt_footer ?? settings.receipt_footer ?? ""}
            onChange={(event) => set("receipt_footer", event.target.value)}
            rows={2}
          />
          <TextAreaField
            label="Receipt terms"
            value={changes.receipt_terms ?? settings.receipt_terms ?? ""}
            onChange={(event) => set("receipt_terms", event.target.value)}
            rows={2}
          />
        </div>
      </SettingsSection>

      <SettingsSection title="This installation">
        <SystemVersion />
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
    </div>
  );
}
