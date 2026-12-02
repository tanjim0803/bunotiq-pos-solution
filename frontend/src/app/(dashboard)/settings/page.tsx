import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { SelectField, TextField } from "@/components/settings/form-controls";

export const metadata: Metadata = {
  title: "General Settings — BunotiQ",
};

const timezones = [
  { value: "et", label: "Eastern Time (ET)" },
  { value: "ct", label: "Central Time (CT)" },
  { value: "mt", label: "Mountain Time (MT)" },
  { value: "pt", label: "Pacific Time (PT)" },
  { value: "utc", label: "UTC" },
];

const currencies = [
  { value: "usd", label: "USD - US Dollar" },
  { value: "eur", label: "EUR - Euro" },
  { value: "gbp", label: "GBP - British Pound" },
  { value: "bdt", label: "BDT - Bangladeshi Taka" },
  { value: "inr", label: "INR - Indian Rupee" },
];

const languages = [
  { value: "en", label: "English" },
  { value: "bn", label: "Bengali" },
  { value: "es", label: "Spanish" },
  { value: "fr", label: "French" },
  { value: "ar", label: "Arabic" },
];

export default function GeneralSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="General Settings"
        description="Configure your pharmacy basic information"
      />

      <SettingsSection title="Pharmacy Information">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField label="Pharmacy Name" defaultValue="Pharmaly Pharmacy" />
          <TextField
            label="Email"
            type="email"
            defaultValue="info@pharmaly.com"
          />
          <TextField label="Phone" defaultValue="+1-555-0100" />
          <TextField
            label="Address"
            defaultValue="123 Health Street, Medical District"
          />
          <div className="grid gap-x-5 gap-y-4 sm:col-span-2 sm:grid-cols-[1.4fr_1fr_1fr]">
            <TextField label="City" defaultValue="New York" />
            <TextField label="State" defaultValue="NY" />
            <TextField label="ZIP Code" defaultValue="10001" />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Regional Settings">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <SelectField
            label="Timezone"
            defaultValue="et"
            options={timezones}
          />
          <SelectField
            label="Currency"
            defaultValue="usd"
            options={currencies}
          />
          <SelectField
            label="Language"
            defaultValue="en"
            options={languages}
          />
        </div>
      </SettingsSection>
    </div>
  );
}
