import type { Metadata } from "next";
import { QuickActions } from "@/components/dashboard/quick-actions";
import { StatCards } from "@/components/dashboard/stat-cards";
import { SalesChart } from "@/components/dashboard/sales-chart";
import { CategoryDonut } from "@/components/dashboard/category-donut";
import { RecentSales } from "@/components/dashboard/recent-sales";
import { TopSelling } from "@/components/dashboard/top-selling";
import { ExpiryAlerts } from "@/components/dashboard/expiry-alerts";

export const metadata: Metadata = {
  title: "Dashboard — BunotiQ",
};

export default function DashboardPage() {
  return (
    <div className="space-y-5">
      <header className="dash-in">
        <h1 className="text-[26px] leading-tight font-semibold tracking-tight text-foreground">
          Dashboard
        </h1>
        <p className="mt-1 text-[13.5px] text-muted-foreground">
          Welcome back, Sarah. Here&apos;s your pharmacy overview.
        </p>
      </header>

      <QuickActions />
      <StatCards />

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

      <footer className="flex flex-wrap items-center justify-between gap-2 px-1 pt-1 pb-1 text-[11px] text-faint">
        <p>© 2026 BunotiQ. All rights reserved.</p>
        <p>Last updated just now</p>
      </footer>
    </div>
  );
}
