import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { BusinessSettingsForm } from "@/components/settings/business-settings-form";

export const metadata: Metadata = {
  title: "Business Settings",
};

export default function BusinessSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Business Settings"
        description="Configure your business operations and policies"
      />

      {/* The form is a client component because it holds unsaved edits
          and talks to the server. The page stays a server component so
          that it can export `metadata`. */}
      <BusinessSettingsForm />
    </div>
  );
}
