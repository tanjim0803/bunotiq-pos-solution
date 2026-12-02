import type { Metadata } from "next";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { SettingToggle } from "@/components/settings/setting-toggle";
import { NotificationPreferences } from "@/components/settings/notification-preferences";

export const metadata: Metadata = {
  title: "Notification Settings — BunotiQ",
};

export default function NotificationSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Notification Settings"
        description="Configure how and when you receive notifications"
      />

      <NotificationPreferences />

      <SettingsSection
        title="Digest & Reports"
        bodyClassName="divide-y divide-line-soft px-5 py-1.5 sm:px-6"
      >
        <SettingToggle
          title="Daily Digest"
          description="Receive a daily summary of pharmacy activities"
          defaultChecked
        />
        <SettingToggle
          title="Weekly Report"
          description="Receive weekly sales and inventory summary"
          defaultChecked
        />
      </SettingsSection>
    </div>
  );
}
