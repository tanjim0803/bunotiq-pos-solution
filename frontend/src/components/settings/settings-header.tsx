"use client";

import { PageHeader } from "@/components/layout/page-header";

type SettingsHeaderProps = {
  title: string;
  description: string;
};

/**
 * The settings page's header.
 *
 * **There is no Save button here.** The old header carried one that
 * showed a tick for two seconds and changed nothing — a control that
 * claims to save the screen and does not is worse than no control at
 * all, because an operator who presses it believes their change
 * happened.
 *
 * A settings screen that can be saved puts its own save bar next to
 * the fields it saves, where the operator can see what is about to be
 * written. `BusinessSettingsForm` and `InvoiceSettingsForm` both do
 * that.
 */
export function SettingsHeader({ title, description }: SettingsHeaderProps) {
  return <PageHeader title={title} description={description} />;
}
