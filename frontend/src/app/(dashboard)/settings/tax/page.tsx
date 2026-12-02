import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { TextField } from "@/components/settings/form-controls";
import { InlineToggle } from "@/components/settings/inline-toggle";
import { TaxRulesTable } from "@/components/settings/tax-rules-table";

export const metadata: Metadata = {
  title: "Tax Settings — BunotiQ",
};

export default function TaxSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Tax Settings"
        description="Configure tax rates and rules for your pharmacy"
      />

      <SettingsSection title="Default Tax Configuration">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField label="Tax ID / VAT Number" defaultValue="12-3456789" />
          <TextField
            label="Default Tax Name"
            defaultValue="Standard Sales Tax"
          />
          <div className="grid items-end gap-x-5 gap-y-4 sm:col-span-2 sm:grid-cols-2">
            <TextField
              label="Default Tax Rate (%)"
              type="number"
              defaultValue={10}
            />
            <div className="pb-2.5">
              <InlineToggle label="Tax included in product prices" />
            </div>
          </div>
        </div>
      </SettingsSection>

      <TaxRulesTable />
    </div>
  );
}
