import type { Metadata } from "next";
import { Award, Camera, Upload } from "lucide-react";
import { SettingsHeader } from "@/components/settings/settings-header";
import { SettingsSection } from "@/components/settings/settings-section";
import {
  TextAreaField,
  TextField,
} from "@/components/settings/form-controls";
import { ActionButton } from "@/components/inventory/action-button";

export const metadata: Metadata = {
  title: "Pharmacy Profile — BunotiQ",
};

export default function PharmacyProfilePage() {
  return (
    <div className="space-y-5">
      <SettingsHeader
        title="Pharmacy Profile"
        description="Manage your pharmacy profile and licensing information"
      />

      <SettingsSection title="Logo & Branding">
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-4">
            <div className="grid size-[104px] shrink-0 place-items-center rounded-xl border border-dashed border-line-strong bg-panel-raised text-faint">
              <Camera className="size-6" strokeWidth={1.7} />
            </div>
            <div className="space-y-2">
              <ActionButton variant="outline" size="sm">
                <Upload className="size-4" strokeWidth={2} />
                Upload Logo
              </ActionButton>
              <p className="text-[11.5px] text-faint">
                Recommended: 200x200px, PNG or JPG
              </p>
            </div>
          </div>

          <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
            <TextField label="Pharmacy Name" defaultValue="Pharmaly Pharmacy" />
            <TextField label="Owner / Director" defaultValue="Dr. James Taylor" />
            <TextField
              label="Established Year"
              type="number"
              defaultValue={2020}
            />
          </div>

          <TextAreaField
            label="Description"
            rows={3}
            defaultValue="Full-service pharmacy providing prescription medications, over-the-counter products, and health consultations."
          />
        </div>
      </SettingsSection>

      <SettingsSection title="Licensing Information" icon={Award}>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <TextField
            label="License Number"
            defaultValue="PH-2024-NYC-00123"
          />
          <TextField
            label="License Expiry"
            type="date"
            defaultValue="2025-12-31"
          />
          <TextField label="Tax ID / EIN" defaultValue="12-3456789" />
          <TextField
            label="Registration Number"
            defaultValue="REG-NY-2024-0456"
          />
        </div>
      </SettingsSection>
    </div>
  );
}
