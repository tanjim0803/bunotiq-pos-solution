import type { Metadata } from "next";
import { Palette } from "lucide-react";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import { ColorField } from "@/components/settings/form-controls";
import { ThemeSelector } from "@/components/settings/theme-selector";
import { PresetColors } from "@/components/settings/preset-colors";
import { SegmentedControl } from "@/components/settings/segmented-control";
import { SettingToggle } from "@/components/settings/setting-toggle";

export const metadata: Metadata = {
  title: "Appearance Settings — BunotiQ",
};

export default function AppearanceSettingsPage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Appearance Settings"
        description="Customize the look and feel of your dashboard"
      />

      <SettingsSection title="Theme">
        <ThemeSelector />
      </SettingsSection>

      <SettingsSection title="Colors" icon={Palette}>
        <div className="space-y-5">
          <div>
            <p className="mb-2.5 text-[12.5px] font-medium text-body">
              Preset Themes
            </p>
            <PresetColors />
          </div>
          <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
            <ColorField label="Primary Color" defaultValue="#0f3d32" />
            <ColorField label="Accent Color" defaultValue="#c9f15a" />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title="Layout"
        bodyClassName="divide-y divide-line-soft px-5 py-1.5 sm:px-6"
      >
        <SettingToggle
          title="Compact Mode"
          description="Reduce spacing and padding throughout the interface"
        />
        <SettingToggle
          title="Show Animations"
          description="Enable smooth transitions and animations"
          defaultChecked
        />
        <div className="py-4">
          <p className="mb-2.5 text-[12.5px] font-medium text-body">
            Font Size
          </p>
          <SegmentedControl
            options={["Small", "Medium", "Large"]}
            defaultValue="Medium"
            label="Font size"
          />
        </div>
      </SettingsSection>
    </div>
  );
}
