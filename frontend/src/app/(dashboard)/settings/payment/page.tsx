import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { TextField } from "@/components/settings/form-controls";
import { PaymentMethods } from "@/components/settings/payment-methods";

export const metadata: Metadata = {
  title: "Payment Settings — BunotiQ",
};

export default function PaymentSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Payment Settings"
        description="Configure payment methods and gateway settings"
      />

      <SettingsSection title="Payment Methods">
        <PaymentMethods />
      </SettingsSection>

      <SettingsSection title="Bank Account Details">
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <TextField label="Bank Name" defaultValue="National Bank" />
          <TextField label="Account Number" defaultValue="**** 4507" />
          <TextField label="Routing Number" defaultValue="021000021" />
        </div>
      </SettingsSection>
    </div>
  );
}
