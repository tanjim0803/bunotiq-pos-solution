"use client";

/**
 * The notifications screen.
 *
 * **There is no notifications endpoint.** The contract specifies one and
 * the permission string `notifications.manage` exists, but the backend
 * has neither a router nor a model for it — there is nothing to call.
 *
 * The old screen showed ten invented notifications: expiry alerts for
 * batches that do not exist, sales "PH2401-0001" for a shop whose
 * invoice numbers are `INV-2026-0001`, amounts in **dollars** in a
 * country that spends in taka, and timestamps in **December 2024** —
 * two years before the business date the dashboard is computed for. A
 * pharmacist acting on "Low Stock Alert — Losartan 50mg is running low
 * (8 units remaining)" would go and reorder a medicine the server says
 * is in stock.
 *
 * So the screen says what is missing, and it says **where the alerts
 * actually are**: the dashboard already carries the expiry list, the
 * low-stock list and the recent sales, all computed from the
 * transaction tables. The alerts are real; they are on the dashboard.
 *
 * The endpoint is named precisely, because "it is not built yet" is a
 * vague thing to hear and `GET /notifications` is a precise one.
 */

import Link from "next/link";
import { BellRing } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";

export default function NotificationsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("notifications.title")}
        description={t("notifications.subtitle")}
      />

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.notifications} />

      <div className="flex items-start gap-3 rounded-lg border border-line bg-panel px-4 py-4">
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong ring-1 ring-brand/15 ring-inset">
          <BellRing className="size-[17px]" strokeWidth={1.9} aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <h2 className="text-[13.5px] font-semibold text-strong">
            {t("notifications.whereTheyLive")}
          </h2>
          <p className="mt-1 text-[12.5px] leading-relaxed text-muted-foreground">
            {t("notifications.whereTheyLive.detail")}
          </p>
          <Link
            href="/"
            className="mt-2 inline-block text-[12.5px] font-medium text-brand-strong underline underline-offset-2"
          >
            {t("notifications.goToDashboard")}
          </Link>
        </div>
      </div>
    </div>
  );
}
