import type { Metadata } from "next";
import { Clock } from "lucide-react";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/settings/form-controls";

export const metadata: Metadata = {
  title: "Business Settings — BunotiQ",
};

const businessTypes = [
  { value: "retail", label: "Retail Pharmacy" },
  { value: "hospital", label: "Hospital Pharmacy" },
  { value: "wholesale", label: "Wholesale / Distribution" },
  { value: "clinic", label: "Clinic Pharmacy" },
];

export default function BusinessSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Business Settings"
        description="Configure your business operations and policies"
      />

      <SettingsSection title="Business Type">
        <SelectField
          label="Business Type"
          defaultValue="retail"
          options={businessTypes}
          className="sm:max-w-[460px]"
        />
      </SettingsSection>

      <SettingsSection title="Operating Hours">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <TextField
            label="Opening Time"
            defaultValue="08:00 AM"
            trailing={<Clock className="size-4 text-faint" strokeWidth={1.8} />}
          />
          <TextField
            label="Closing Time"
            defaultValue="10:00 PM"
            trailing={<Clock className="size-4 text-faint" strokeWidth={1.8} />}
          />
          <TextField label="Weekend Hours" defaultValue="09:00 - 20:00" />
        </div>
      </SettingsSection>

      <SettingsSection title="Policies & Limits">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <TextField
            label="Default Reorder Level"
            type="number"
            defaultValue={10}
          />
          <TextField
            label="Default Tax Rate (%)"
            type="number"
            defaultValue={10}
          />
          <TextField
            label="Max Discount Allowed (%)"
            type="number"
            defaultValue={25}
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Receipt Settings">
        <TextAreaField
          label="Receipt Footer Message"
          defaultValue="Thank you for choosing Pharmaly Pharmacy. Your health is our priority!"
          rows={3}
        />
      </SettingsSection>
    </div>
  );
}
