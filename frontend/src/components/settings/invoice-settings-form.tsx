"use client";

/**
 * The invoice settings screen.
 *
 * **This screen was a mock.** Its paper size was `thermal-80` because
 * that was typed into the markup, its toggles were on because that is
 * what `defaultChecked` said, and none of it was saved anywhere. The
 * receipt, meanwhile, was printed from whatever the server held. So
 * the screen showed the operator one thing and the printer another.
 *
 * **Now every field is the shop's own.** The paper size and the five
 * toggles come from `business_settings` — the same row the receipt
 * reads — and what is saved goes back to the server.
 *
 * **Only the changed fields are sent.** The whole row is rewritten on a
 * save, so sending everything would wipe the fields this screen does
 * not show — the shop's name, the currency, the rounding rule.
 *
 * **The paper size is explained, not just offered.** A shop that does
 * not know what it has plugged in cannot choose, and a receipt printed
 * on the wrong paper is a receipt that does not fit.
 */

import { useMemo, useState } from "react";
import { Check, Loader2, TriangleAlert } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import {
  SelectField,
  TextAreaField,
} from "@/components/settings/form-controls";
import { SettingToggle } from "@/components/settings/setting-toggle";
import { useBusinessSettings } from "@/components/settings/business-settings-provider";
import type { BusinessSettingsUpdate } from "@/lib/api/settings";
import { cn } from "@/lib/utils";

const paperSizes = [
  { value: "thermal-80", label: "Thermal (80mm)" },
  { value: "thermal-58", label: "Thermal (58mm)" },
  { value: "a4", label: "A4" },
  { value: "letter", label: "Letter" },
];

/** What each paper is, for the operator choosing one. */
const paperNotes: Record<string, string> = {
  "thermal-80":
    "The usual thermal roll. Carries the items, the tax and the total in a table.",
  "thermal-58":
    "The narrow thermal roll. The items are stacked rather than in columns, so that nothing is cut off.",
  a4: "A plain sheet. Carries the shop's address, the terms and the signature.",
  letter: "A plain letter-sized sheet. The same as A4, on Letter paper.",
};

export function InvoiceSettingsForm() {
  const { settings, loading, error, save } = useBusinessSettings();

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

  if (loading && !settings) {
    return (
      <p className="flex items-center gap-2 py-8 text-[12.5px] text-faint">
        <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
        Loading the invoice settings…
      </p>
    );
  }

  if (error && !settings) {
    return (
      <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
        <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
          <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
          The invoice settings could not be loaded
        </p>
        <p className="mt-1.5 text-[12px] text-subtle">{error.message}</p>
      </div>
    );
  }

  if (!settings) return null;

  const paper = changes.paper_size ?? settings.paper_size;

  return (
    <div className="space-y-5">
      <SettingsSection title="The paper">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <SelectField
            label="Paper size"
            value={paper}
            onChange={(event) => set("paper_size", event.target.value)}
            options={paperSizes}
            hint={paperNotes[paper]}
            className="sm:max-w-[460px]"
          />
        </div>
      </SettingsSection>

      <SettingsSection
        title="What the receipt carries"
        bodyClassName="divide-y divide-line-soft px-5 py-1.5 sm:px-6"
      >
        <SettingToggle
          title="Show pharmacy logo"
          description="Print the shop's logo at the top of the receipt."
          checked={changes.receipt_show_logo ?? settings.receipt_show_logo}
          onChange={(checked) => set("receipt_show_logo", checked)}
        />
        <SettingToggle
          title="Show tax breakdown"
          description="Print the tax on its own line, so the customer can see it."
          checked={
            changes.receipt_show_tax_breakdown ??
            settings.receipt_show_tax_breakdown
          }
          onChange={(checked) => set("receipt_show_tax_breakdown", checked)}
        />
        <SettingToggle
          title="Show discount lines"
          description="Print each line's discount against that line."
          checked={
            changes.receipt_show_discount_lines ??
            settings.receipt_show_discount_lines
          }
          onChange={(checked) => set("receipt_show_discount_lines", checked)}
        />
        <SettingToggle
          title="Show pharmacist signature"
          description="Print the pharmacist's signature at the foot of the receipt."
          checked={changes.receipt_show_signature ?? settings.receipt_show_signature}
          onChange={(checked) => set("receipt_show_signature", checked)}
        />
        <SettingToggle
          title="Auto-print after sale"
          description="Open the print dialog by itself once a sale is posted."
          checked={changes.receipt_auto_print ?? settings.receipt_auto_print}
          onChange={(checked) => set("receipt_auto_print", checked)}
        />
      </SettingsSection>

      <SettingsSection title="The receipt's text">
        <div className="grid gap-x-5 gap-y-4">
          <TextAreaField
            label="Footer text"
            rows={3}
            value={changes.receipt_footer ?? settings.receipt_footer ?? ""}
            onChange={(event) => set("receipt_footer", event.target.value)}
            hint="Printed at the foot of the receipt, above the shop's own thanks."
          />
          <TextAreaField
            label="Terms"
            rows={3}
            value={changes.receipt_terms ?? settings.receipt_terms ?? ""}
            onChange={(event) => set("receipt_terms", event.target.value)}
            hint="The return and exchange terms printed on the receipt."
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
    </div>
  );
}
