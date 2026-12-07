import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { InvoiceSettingsForm } from "@/components/settings/invoice-settings-form";

export const metadata: Metadata = {
  title: "Invoice Settings",
};

export default function InvoiceSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Invoice Settings"
        description="Customize your invoice format and layout"
      />

      {/* The form is a client component because it holds unsaved edits
          and talks to the server. The page stays a server component so
          that it can export `metadata`. */}
      <InvoiceSettingsForm />
    </div>
  );
}
