"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ChevronRight,
  Maximize2,
  Menu,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
} from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { NotificationsMenu } from "@/components/layout/notifications-menu";
import { ProfileMenu } from "@/components/layout/profile-menu";
import { navItems } from "@/components/layout/nav-data";
import { SyncIndicator } from "@/components/offline/sync-indicator";

type TopbarProps = {
  onMenuClick: () => void;
  onToggleSidebar: () => void;
  sidebarCollapsed: boolean;
};

const navLabels = new Map<string, string>();
const groupLabels = new Map<string, string>();
const crumbLabels = new Map<string, string>([
  ["/sales", "All"],
  ["/sales/returns", "Returns"],
  ["/purchases", "All"],
  ["/purchases/returns", "Returns"],
  ["/customers", "All"],
  ["/prescriptions", "All"],
  ["/prescriptions/details", "Details"],
  ["/prescriptions/history", "History"],
  ["/reports/sales", "Sales"],
  ["/reports/purchases", "Purchases"],
  ["/reports/inventory", "Inventory"],
  ["/reports/expiry", "Expiry Management"],
  ["/reports/profit-loss", "Profit & Loss"],
  ["/reports/tax", "Tax Reports"],
  ["/reports/customers", "Customers"],
]);

for (const item of navItems) {
  if (item.href) navLabels.set(item.href, item.label);
  for (const child of item.children ?? []) {
    navLabels.set(child.href, child.label);
  }

  const firstChild = item.children?.[0];
  if (firstChild) {
    const segment = firstChild.href.split("/").filter(Boolean)[0];
    if (segment) groupLabels.set(segment, item.label);
  }
}

function toLabel(segment: string) {
  return segment
    .split("-")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function Topbar({
  onMenuClick,
  onToggleSidebar,
  sidebarCollapsed,
}: TopbarProps) {
  const pathname = usePathname();
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    function handleFullscreenChange() {
      setIsFullscreen(Boolean(document.fullscreenElement));
    }

    document.addEventListener("fullscreenchange", handleFullscreenChange);
    return () =>
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
  }, []);

  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
      } else {
        await document.documentElement.requestFullscreen();
      }
    } catch {
      // Browsers can block fullscreen (e.g. permissions); fail silently.
    }
  }

  const segments = pathname.split("/").filter(Boolean);
  const crumbs: { label: string; href: string }[] = [
    { label: "Home", href: "/" },
  ];

  segments.forEach((segment, index) => {
    const href = `/${segments.slice(0, index + 1).join("/")}`;
    const label =
      crumbLabels.get(href) ?? navLabels.get(href) ?? toLabel(segment);
    const group = index === 0 ? groupLabels.get(segment) : undefined;

    if (group && group !== label) {
      crumbs.push({ label: group, href });
      if (segments.length === 1) crumbs.push({ label, href });
      return;
    }

    crumbs.push({ label, href });
  });

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center gap-2 border-b border-sidebar-border bg-background/90 px-4 backdrop-blur-md sm:gap-3 sm:px-6">
      <button
        type="button"
        onClick={onMenuClick}
        className="grid size-9 shrink-0 place-items-center rounded-md text-subtle transition-colors hover:bg-surface-hover hover:text-foreground lg:hidden"
        aria-label="Open navigation"
      >
        <Menu className="size-[18px]" />
      </button>

      <button
        type="button"
        onClick={onToggleSidebar}
        className="hidden size-9 shrink-0 place-items-center rounded-md text-subtle transition-colors hover:bg-surface-hover hover:text-foreground lg:grid"
        aria-label={sidebarCollapsed ? "Expand sidebar" : "Minimize sidebar"}
        title={sidebarCollapsed ? "Expand sidebar" : "Minimize sidebar"}
      >
        {sidebarCollapsed ? (
          <PanelLeftOpen className="size-[18px]" strokeWidth={1.8} />
        ) : (
          <PanelLeftClose className="size-[18px]" strokeWidth={1.8} />
        )}
      </button>

      <nav aria-label="Breadcrumb" className="hidden min-w-0 sm:block">
        <ol className="flex items-center gap-1.5 text-[13px]">
          {crumbs.map((crumb, index) => {
            const last = index === crumbs.length - 1;
            return (
              <li
                key={`${crumb.href}-${index}`}
                className="flex items-center gap-1.5"
              >
                {last ? (
                  <span
                    className="font-medium text-foreground"
                    aria-current="page"
                  >
                    {crumb.label}
                  </span>
                ) : (
                  <Link
                    href={crumb.href}
                    className="text-muted-foreground transition-colors hover:text-foreground"
                  >
                    {crumb.label}
                  </Link>
                )}
                {!last && (
                  <ChevronRight
                    className="size-3 text-faint"
                    strokeWidth={2}
                  />
                )}
              </li>
            );
          })}
        </ol>
      </nav>

      <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
        <label className="relative hidden md:block">
          <span className="sr-only">Search medicines and sales</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-faint"
            strokeWidth={1.9}
          />
          <input
            type="search"
            placeholder="Search medicines, prescriptions, sales…"
            className="h-9 w-[220px] rounded-md border border-line bg-surface-input pr-3 pl-9 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none xl:w-[280px]"
          />
        </label>

        <button
          type="button"
          onClick={toggleFullscreen}
          className="hidden size-9 shrink-0 place-items-center rounded-md text-subtle transition-colors hover:bg-surface-hover hover:text-foreground sm:grid"
          aria-label={isFullscreen ? "Exit full screen" : "Enter full screen"}
          title={isFullscreen ? "Exit full screen" : "Enter full screen"}
        >
          {isFullscreen ? (
            <Minimize2 className="size-[18px]" strokeWidth={1.8} />
          ) : (
            <Maximize2 className="size-[18px]" strokeWidth={1.8} />
          )}
        </button>

        <ThemeToggle />

        <SyncIndicator />

        <NotificationsMenu />

        <span className="mx-1 hidden h-6 w-px bg-line sm:block" />

        <ProfileMenu />
      </div>
    </header>
  );
}