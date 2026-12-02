import type { Metadata } from "next";
import Link from "next/link";
import { ShoppingCart } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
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

export const metadata: Metadata = {
  title: "Dashboard",
};

export default function DashboardPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Dashboard"
        description="Wednesday, 2 December. Three batches expire this week and two purchase orders are waiting for review."
        actions={
          <Link
            href="/sales/pos"
            className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-primary bg-primary px-4 text-[13px] font-semibold whitespace-nowrap text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <ShoppingCart className="size-4" strokeWidth={2} />
            New sale
          </Link>
        }
      />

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
    </div>
  );
}