"use client";

/**
 * The workspace.
 *
 * Every figure on this screen comes from **one** request to
 * `GET /api/v1/dashboard`, computed on the server from the shop's own
 * transactions. Nothing on this page is a made-up number.
 *
 * The screen's own description is built from the figures too — the
 * business date, and what is waiting — so the header cannot say one
 * thing while the tiles say another.
 */

import Link from "next/link";
import { RefreshCw, ShoppingCart } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { ErrorState } from "@/components/ui/resource-state";
import {
  DashboardProvider,
  useDashboard,
} from "@/components/dashboard/dashboard-provider";
import { PharmacyPulse } from "@/components/dashboard/pharmacy-pulse";
import { QuickActions } from "@/components/dashboard/quick-actions";
import { StatCards } from "@/components/dashboard/stat-cards";
import { PharmacyServices } from "@/components/dashboard/pharmacy-services";
import { PrescriptionQueue } from "@/components/dashboard/prescription-queue";
import { LowStockAlerts } from "@/components/dashboard/low-stock-alerts";
import { SalesChart } from "@/components/dashboard/sales-chart";
import { CategoryDonut } from "@/components/dashboard/category-donut";
import { RecentSales } from "@/components/dashboard/recent-sales";
import { TopSelling } from "@/components/dashboard/top-selling";
import { ExpiryAlerts } from "@/components/dashboard/expiry-alerts";
import { useMessages } from "@/components/offline/message-provider";
import { formatDate, formatQuantity } from "@/lib/format";

export function DashboardScreen() {
  return (
    <DashboardProvider>
      <DashboardBody />
    </DashboardProvider>
  );
}

function DashboardBody() {
  const { t, locale } = useMessages();
  const { data, error, loading, refresh } = useDashboard();

  const description = data
    ? `${formatDate(data.business_date, locale)}. ${describeWaiting(
        t,
        data.stats.pending_prescriptions,
        data.stats.expiring_soon,
        data.stats.pending_purchase_orders,
      )}`
    : t("dashboard.subtitle");

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("dashboard.title")}
        description={description}
        actions={
          <>
            <ActionButton
              variant="outline"
              onClick={refresh}
              disabled={loading}
              aria-label={t("dashboard.refreshLabel")}
            >
              <RefreshCw
                className={loading ? "size-3.5 animate-spin" : "size-3.5"}
                strokeWidth={2}
              />
              {t("dashboard.refresh")}
            </ActionButton>
            <Link
              href="/sales/pos"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-primary bg-primary px-4 text-[13px] font-semibold whitespace-nowrap text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              <ShoppingCart className="size-4" strokeWidth={2} />
              {t("dashboard.newSale")}
            </Link>
          </>
        }
      />

      {error ? (
        <ErrorState message={error.message} onRetry={refresh} />
      ) : (
        <>
          <PharmacyPulse />
          <QuickActions />
          <StatCards />
          <PharmacyServices />

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="min-w-0">
              <PrescriptionQueue />
            </div>
            <div className="min-w-0">
              <LowStockAlerts />
            </div>
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <div className="min-w-0 xl:col-span-2">
              <SalesChart />
            </div>
            <div className="min-w-0">
              <CategoryDonut />
            </div>
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <div className="min-w-0 xl:col-span-2">
              <RecentSales />
            </div>
            <div className="min-w-0">
              <TopSelling />
            </div>
          </div>

          <ExpiryAlerts />
        </>
      )}
    </div>
  );
}

/**
 * The sentence under the title.
 *
 * It says what is **waiting**, not what is alarming — a header that
 * cries wolf on a quiet Tuesday trains the manager to ignore it.
 */
function describeWaiting(
  t: (key: string, values?: Record<string, string | number>) => string,
  prescriptions: number,
  expiring: number,
  purchaseOrders: number,
): string {
  const parts: string[] = [];

  if (prescriptions > 0) {
    parts.push(
      t(
        prescriptions === 1
          ? "dashboard.waiting.prescriptions.one"
          : "dashboard.waiting.prescriptions.many",
        { count: formatQuantity(prescriptions) },
      ),
    );
  }
  if (expiring > 0) {
    parts.push(
      t(
        expiring === 1
          ? "dashboard.waiting.expiring.one"
          : "dashboard.waiting.expiring.many",
        { count: formatQuantity(expiring) },
      ),
    );
  }
  if (purchaseOrders > 0) {
    parts.push(
      t(
        purchaseOrders === 1
          ? "dashboard.waiting.purchaseOrders.one"
          : "dashboard.waiting.purchaseOrders.many",
        { count: formatQuantity(purchaseOrders) },
      ),
    );
  }

  if (parts.length === 0) {
    return t("dashboard.waiting.none");
  }

  const sentence = parts.join(", ");
  return `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}.`;
}
