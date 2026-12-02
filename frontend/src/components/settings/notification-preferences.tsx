"use client";

import { useState } from "react";
import { Bell, Mail } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

type Preference = {
  id: string;
  title: string;
  description: string;
  email: boolean;
  push: boolean;
};

const initialPreferences: Preference[] = [
  {
    id: "low-stock",
    title: "Low Stock Alerts",
    description: "When inventory falls below reorder level",
    email: true,
    push: true,
  },
  {
    id: "expiry",
    title: "Expiry Warnings",
    description: "When medicines are approaching expiry",
    email: true,
    push: true,
  },
  {
    id: "sales",
    title: "Sales Notifications",
    description: "New sale completions and large transactions",
    email: false,
    push: true,
  },
  {
    id: "purchase",
    title: "Purchase Updates",
    description: "PO approvals, deliveries, and returns",
    email: true,
    push: true,
  },
  {
    id: "payment",
    title: "Payment Alerts",
    description: "Payment received, overdue invoices",
    email: true,
    push: true,
  },
];

export function NotificationPreferences() {
  const [preferences, setPreferences] = useState(initialPreferences);

  function toggle(id: string, channel: "email" | "push", value: boolean) {
    setPreferences((current) =>
      current.map((preference) =>
        preference.id === id
          ? { ...preference, [channel]: value }
          : preference
      )
    );
  }

  return (
    <SettingsSection title="Notification Preferences" bodyClassName="px-0 pt-4 pb-0">
      <div className="border-t border-line">
        <div className="grid grid-cols-[1fr_58px_58px] items-center gap-2 px-5 py-3 sm:px-6">
          <span className="text-[10.5px] font-medium tracking-[0.09em] text-faint uppercase">
            Notification
          </span>
          <Mail className="mx-auto size-4 text-subtle" strokeWidth={1.8} />
          <Bell className="mx-auto size-4 text-subtle" strokeWidth={1.8} />
        </div>

        <div className="divide-y divide-line-soft border-t border-line">
          {preferences.map((preference) => (
            <div
              key={preference.id}
              className="grid grid-cols-[1fr_58px_58px] items-center gap-2 px-5 py-3.5 sm:px-6"
            >
              <div className="min-w-0">
                <p className="text-[13.5px] font-medium text-strong">
                  {preference.title}
                </p>
                <p className="mt-0.5 text-[12px] text-muted-foreground">
                  {preference.description}
                </p>
              </div>
              <div className="flex justify-center">
                <ToggleSwitch
                  checked={preference.email}
                  onChange={(value) => toggle(preference.id, "email", value)}
                  label={`${preference.title} email`}
                />
              </div>
              <div className="flex justify-center">
                <ToggleSwitch
                  checked={preference.push}
                  onChange={(value) => toggle(preference.id, "push", value)}
                  label={`${preference.title} notifications`}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </SettingsSection>
  );
}
