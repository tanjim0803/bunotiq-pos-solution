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
import { formatDate, formatQuantity } from "@/lib/format";

export function DashboardScreen() {
  return (
    <DashboardProvider>
      <DashboardBody />
    </DashboardProvider>
  );
}

function DashboardBody() {
  const { data, error, loading, refresh } = useDashboard();

  const description = data
    ? `${formatDate(data.business_date)}. ${describeWaiting(
        data.stats.pending_prescriptions,
        data.stats.expiring_soon,
        data.stats.pending_purchase_orders,
      )}`
    : "The shop's figures, computed from its own transactions.";

  return (
    <div className="space-y-5">
      <PageHeader
        title="Dashboard"
        description={description}
        actions={
          <>
            <ActionButton
              variant="outline"
              onClick={refresh}
              disabled={loading}
              aria-label="Refresh the dashboard"
            >
              <RefreshCw
                className={loading ? "size-3.5 animate-spin" : "size-3.5"}
                strokeWidth={2}
              />
              Refresh
            </ActionButton>
            <Link
              href="/sales/pos"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-primary bg-primary px-4 text-[13px] font-semibold whitespace-nowrap text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              <ShoppingCart className="size-4" strokeWidth={2} />
              New sale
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
  prescriptions: number,
  expiring: number,
  purchaseOrders: number,
): string {
  const parts: string[] = [];

  if (prescriptions > 0) {
    parts.push(
      `${formatQuantity(prescriptions)} prescription${prescriptions === 1 ? "" : "s"} to dispense`,
    );
  }
  if (expiring > 0) {
    parts.push(
      `${formatQuantity(expiring)} batch${expiring === 1 ? "" : "es"} expiring this week`,
    );
  }
  if (purchaseOrders > 0) {
    parts.push(
      `${formatQuantity(purchaseOrders)} purchase order${purchaseOrders === 1 ? "" : "s"} to review`,
    );
  }

  if (parts.length === 0) {
    return "Nothing is waiting for attention.";
  }

  const sentence = parts.join(", ");
  return `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}.`;
}
