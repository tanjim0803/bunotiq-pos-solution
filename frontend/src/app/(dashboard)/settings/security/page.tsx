import type { Metadata } from "next";
import { KeyRound, Lock, Shield } from "lucide-react";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { TextField } from "@/components/settings/form-controls";
import { PasswordField } from "@/components/settings/password-field";
import { SettingToggle } from "@/components/settings/setting-toggle";

export const metadata: Metadata = {
  title: "Security Settings — BunotiQ",
};

export default function SecuritySettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Security Settings"
        description="Manage your account security and access controls"
      />

      <SettingsSection title="Change Password" icon={Lock}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <PasswordField
            label="Current Password"
            placeholder="Enter current password"
            autoComplete="current-password"
          />
          <PasswordField
            label="New Password"
            placeholder="Enter new password"
            autoComplete="new-password"
          />
          <PasswordField
            label="Confirm Password"
            placeholder="Confirm new password"
            autoComplete="new-password"
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Two-Factor Authentication" icon={Shield}>
        <div className="rounded-xl border border-line bg-panel-raised px-4">
          <SettingToggle
            title="Enable 2FA"
            description="Add an extra layer of security to your account"
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Password Policy" icon={KeyRound}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label="Minimum Password Length"
            type="number"
            defaultValue={8}
          />
          <TextField
            label="Session Timeout (minutes)"
            type="number"
            defaultValue={30}
          />
          <TextField
            label="Max Login Attempts"
            type="number"
            defaultValue={5}
          />
        </div>

        <div className="mt-1 divide-y divide-line-soft">
          <SettingToggle
            title="Require uppercase letters"
            defaultChecked
          />
          <SettingToggle title="Require numbers" defaultChecked />
          <SettingToggle title="Require special characters" />
        </div>
      </SettingsSection>
    </div>
  );
}
