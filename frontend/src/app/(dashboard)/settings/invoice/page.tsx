import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/settings/form-controls";
import { SettingToggle } from "@/components/settings/setting-toggle";

export const metadata: Metadata = {
  title: "Invoice Settings — BunotiQ",
};

const paperSizes = [
  { value: "thermal-80", label: "Thermal (80mm)" },
  { value: "thermal-58", label: "Thermal (58mm)" },
  { value: "a4", label: "A4" },
  { value: "letter", label: "Letter" },
];

export default function InvoiceSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Invoice Settings"
        description="Customize your invoice format and layout"
      />

      <SettingsSection title="Invoice Numbering">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField label="Invoice Prefix" defaultValue="PH" />
          <TextField
            label="Next Invoice Number"
            type="number"
            defaultValue={1001}
          />
          <p className="text-[12.5px] text-muted-foreground sm:col-span-2">
            Preview:{" "}
            <span className="font-medium text-strong">PH2412-1001</span>
          </p>
        </div>
      </SettingsSection>

      <SettingsSection
        title="Display Options"
        bodyClassName="divide-y divide-line-soft px-5 py-1.5 sm:px-6"
      >
        <SettingToggle
          title="Show pharmacy logo"
          description="Display logo at the top of invoices"
          defaultChecked
        />
        <SettingToggle
          title="Show tax breakdown"
          description="Display detailed tax information on invoice"
          defaultChecked
        />
        <SettingToggle
          title="Show discount lines"
          description="Show individual discount amounts"
          defaultChecked
        />
        <SettingToggle
          title="Show pharmacist signature"
          description="Include signature line on prescriptions"
        />
        <SettingToggle
          title="Auto-print after sale"
          description="Automatically print receipt after POS transaction"
          defaultChecked
        />
      </SettingsSection>

      <SettingsSection title="Receipt Settings">
        <div className="grid gap-x-5 gap-y-4">
          <SelectField
            label="Paper Size"
            defaultValue="thermal-80"
            options={paperSizes}
            className="sm:max-w-[460px]"
          />
          <TextAreaField
            label="Footer Text"
            rows={3}
            defaultValue="Thank you for your purchase! Please retain this receipt for your records."
          />
        </div>
      </SettingsSection>
    </div>
  );
}
