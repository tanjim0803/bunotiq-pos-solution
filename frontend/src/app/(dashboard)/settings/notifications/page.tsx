"use client";

/**
 * The notification settings page.
 *
 * **There is no endpoint for this yet.** The preferences are the
 * **server's** — `staff_members.notification_preferences` is a JSONB
 * column, and the staff schemas carry it — but the contract's
 * `GET`/`PATCH /api/v1/notifications/preferences` (§11.4) is not
 * served, so there is nothing to read and nothing to write.
 *
 * The old page held five **invented** preferences in local state —
 * "Low Stock Alerts", "Expiry Warnings", "Sales Notifications",
 * "Purchase Updates", "Payment Alerts" — each with an email toggle and
 * a push toggle, and **no save button**. A toggle that flips and then
 * vanishes on refresh is worse than no toggle: it tells the operator
 * their choice was taken.
 *
 * The screen keeps its place and says what is missing. The **alerts
 * themselves are real** and they are on the dashboard, computed by
 * `GET /api/v1/dashboard` from the shop's own transactions — so the
 * page points there rather than pretending the preference list is the
 * only way to see them.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function NotificationSettingsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.notifications.title")}
        description={t("settings.notifications.subtitle")}
      />

      <UnavailablePanel
        endpoint={UNAVAILABLE_ENDPOINTS.notificationPreferences}
      />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.notifications.whereTheyLive.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.notifications.whereTheyLive.detail")}
        </p>
      </div>
    </div>
  );
}
