"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import {
  Bell,
  Check,
  Eye,
  EyeOff,
  KeyRound,
  Mail,
  Save,
  Smartphone,
  Upload,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { StatusBadge } from "@/components/inventory/status-badge";
import { SectionCard } from "@/components/dashboard/section-card";
import { Avatar } from "@/components/ui/avatar";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

const inputClassName =
  "h-11 w-full rounded-lg border border-line bg-surface-input px-3.5 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none";

const labelClassName = "block text-[12.5px] font-medium text-body";

type Preference = {
  id: "email" | "push" | "sms";
  title: string;
  description: string;
  icon: LucideIcon;
};

const preferences: Preference[] = [
  {
    id: "email",
    title: "Email Notifications",
    description: "Receive notifications via email",
    icon: Mail,
  },
  {
    id: "push",
    title: "Push Notifications",
    description: "Receive browser push notifications",
    icon: Bell,
  },
  {
    id: "sms",
    title: "SMS Notifications",
    description: "Receive text message alerts",
    icon: Smartphone,
  },
];

function SectionHeading({
  icon,
  title,
}: {
  icon: LucideIcon;
  title: string;
}) {
  const Icon = icon;
  return (
    <h2 className="flex items-center gap-2 text-[15.5px] leading-none font-medium tracking-tight text-strong">
      <span className="grid size-7 place-items-center rounded-lg bg-brand/10 text-brand-strong ring-1 ring-brand/15 ring-inset">
        <Icon className="size-[15px]" strokeWidth={1.9} />
      </span>
      {title}
    </h2>
  );
}

function ProfileMetaRow({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[12.5px] text-subtle">{label}</span>
      <span className="text-[12.5px] font-medium text-body">{children}</span>
    </div>
  );
}

export default function ProfilePage() {
  const [saved, setSaved] = useState(false);
  const [showPasswords, setShowPasswords] = useState(false);
  const [notifications, setNotifications] = useState({
    email: true,
    push: true,
    sms: false,
  });

  function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2200);
  }

  function setPreference(id: Preference["id"], checked: boolean) {
    setNotifications((current) => ({ ...current, [id]: checked }));
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="My Profile"
        description="Manage your personal information and preferences"
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[330px_minmax(0,1fr)]">
        <SectionCard className="dash-in flex flex-col p-6">
          <div className="flex flex-col items-center text-center">
            <div className="relative">
              <Avatar name="Sarah Mitchell" className="size-24 text-[24px]" />
              <span className="absolute right-1 bottom-1 size-4 rounded-full bg-positive ring-[3px] ring-panel" />
            </div>

            <h2 className="mt-4 text-[17px] font-semibold tracking-tight text-strong">
              Sarah Mitchell
            </h2>
            <p className="mt-0.5 text-[12.5px] text-muted-foreground">
              Pharmacy Owner
            </p>

            <ActionButton variant="primary" className="mt-5 w-full">
              <Upload className="size-4" strokeWidth={2} />
              Upload Photo
            </ActionButton>
          </div>

          <div className="mt-6 space-y-3 border-t border-line pt-5">
            <ProfileMetaRow label="Status">
              <StatusBadge tone="brand">Active</StatusBadge>
            </ProfileMetaRow>
            <ProfileMetaRow label="Joined">Mar 15, 2022</ProfileMetaRow>
            <ProfileMetaRow label="Last Active">Today</ProfileMetaRow>
          </div>
        </SectionCard>

        <div className="space-y-5">
          <SectionCard className="dash-in p-5">
            <h2 className="text-[15.5px] font-medium tracking-tight text-strong">
              Personal Information
            </h2>

            <form onSubmit={handleSave}>
              <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <label className="min-w-0">
                  <span className={labelClassName}>Full Name</span>
                  <input
                    type="text"
                    defaultValue="Sarah Mitchell"
                    className={`mt-2 ${inputClassName}`}
                  />
                </label>

                <label className="min-w-0">
                  <span className={labelClassName}>Email</span>
                  <input
                    type="email"
                    defaultValue="sarah@bunotiq.com"
                    className={`mt-2 ${inputClassName}`}
                  />
                </label>

                <label className="min-w-0">
                  <span className={labelClassName}>Phone</span>
                  <input
                    type="tel"
                    defaultValue="+1-555-2001"
                    className={`mt-2 ${inputClassName}`}
                  />
                </label>

                <label className="min-w-0">
                  <span className={labelClassName}>Role</span>
                  <input
                    type="text"
                    value="Pharmacy Owner"
                    readOnly
                    className={`mt-2 ${inputClassName} cursor-default text-subtle`}
                  />
                </label>
              </div>

              <div className="mt-5 flex justify-end">
                <ActionButton variant="primary" type="submit">
                  {saved ? (
                    <Check className="size-4" strokeWidth={2.2} />
                  ) : (
                    <Save className="size-4" strokeWidth={1.9} />
                  )}
                  {saved ? "Saved" : "Save Changes"}
                </ActionButton>
              </div>
            </form>
          </SectionCard>

          <SectionCard className="dash-in p-5">
            <SectionHeading icon={KeyRound} title="Change Password" />

            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
              {[
                { id: "current", label: "Current Password", placeholder: "Current password" },
                { id: "new", label: "New Password", placeholder: "New password" },
                { id: "confirm", label: "Confirm Password", placeholder: "Confirm password" },
              ].map((field) => (
                <label key={field.id} className="min-w-0">
                  <span className={labelClassName}>{field.label}</span>
                  <span className="relative mt-2 block">
                    <input
                      type={showPasswords ? "text" : "password"}
                      placeholder={field.placeholder}
                      className={`${inputClassName} pr-10`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPasswords((current) => !current)}
                      className="absolute top-1/2 right-2.5 grid size-7 -translate-y-1/2 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                      aria-label={
                        showPasswords ? "Hide passwords" : "Show passwords"
                      }
                    >
                      {showPasswords ? (
                        <EyeOff className="size-[15px]" strokeWidth={1.9} />
                      ) : (
                        <Eye className="size-[15px]" strokeWidth={1.9} />
                      )}
                    </button>
                  </span>
                </label>
              ))}
            </div>

            <div className="mt-5 flex justify-end">
              <ActionButton variant="primary">
                <KeyRound className="size-4" strokeWidth={1.9} />
                Update Password
              </ActionButton>
            </div>
          </SectionCard>

          <SectionCard className="dash-in p-5">
            <SectionHeading icon={Bell} title="Notification Preferences" />

            <div className="mt-2 divide-y divide-line">
              {preferences.map((preference) => {
                const Icon = preference.icon;
                return (
                  <div
                    key={preference.id}
                    className="flex items-center gap-3.5 py-4"
                  >
                    <span className="grid size-9 shrink-0 place-items-center rounded-[10px] bg-surface-hover text-subtle ring-1 ring-line ring-inset">
                      <Icon className="size-4" strokeWidth={1.8} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[13px] font-medium text-strong">
                        {preference.title}
                      </span>
                      <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                        {preference.description}
                      </span>
                    </span>
                    <ToggleSwitch
                      label={preference.title}
                      checked={notifications[preference.id]}
                      onChange={(checked) =>
                        setPreference(preference.id, checked)
                      }
                    />
                  </div>
                );
              })}
            </div>
          </SectionCard>
        </div>
      </div>
    </div>
  );
}
