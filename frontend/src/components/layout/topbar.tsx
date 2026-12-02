"use client";

import { usePathname } from "next/navigation";
import {
  Bell,
  ChevronDown,
  ChevronRight,
  Menu,
  Search,
} from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { navItems } from "@/components/layout/nav-data";

type TopbarProps = {
  onMenuClick: () => void;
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

export function Topbar({ onMenuClick }: TopbarProps) {
  const pathname = usePathname();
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
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center gap-2 border-b border-sidebar-border bg-background/90 px-4 backdrop-blur-xl sm:gap-3 sm:px-6">
      <button
        type="button"
        onClick={onMenuClick}
        className="grid size-9 shrink-0 place-items-center rounded-lg text-subtle transition-colors hover:bg-surface-hover hover:text-foreground lg:hidden"
        aria-label="Open navigation"
      >
        <Menu className="size-[18px]" />
      </button>

      <nav aria-label="Breadcrumb" className="hidden min-w-0 sm:block">
        <ol className="flex items-center gap-1.5 text-[13px]">
          {crumbs.map((crumb, index) => {
            const last = index === crumbs.length - 1;
            return (
              <li key={`${crumb.href}-${index}`} className="flex items-center gap-1.5">
                <span
                  className={
                    last
                      ? "font-medium text-foreground"
                      : "text-muted-foreground"
                  }
                  aria-current={last ? "page" : undefined}
                >
                  {crumb.label}
                </span>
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
          <span className="sr-only">Search medicines, sales</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-faint"
            strokeWidth={1.9}
          />
          <input
            type="search"
            placeholder="Search medicines, sales..."
            className="h-9 w-[240px] rounded-lg border border-line bg-surface-input pr-3 pl-9 text-[13px] text-foreground transition-[border-color,box-shadow,width] placeholder:text-faint focus:w-[280px] focus:border-brand-strong/60 focus:ring-2 focus:ring-brand/15 focus:outline-none xl:w-[300px] xl:focus:w-[340px]"
          />
        </label>

        <ThemeToggle />

        <button
          type="button"
          className="relative grid size-9 place-items-center rounded-lg text-subtle transition-colors hover:bg-surface-hover hover:text-foreground"
          aria-label="Notifications"
        >
          <Bell className="size-[18px]" strokeWidth={1.8} />
          <span className="absolute top-2 right-2 size-1.5 rounded-full bg-brand-strong ring-2 ring-background" />
        </button>

        <span className="mx-1 hidden h-6 w-px bg-line sm:block" />

        <button
          type="button"
          className="flex items-center gap-2.5 rounded-lg py-1 pr-1.5 pl-1 transition-colors hover:bg-surface-hover"
          aria-label="Open profile menu"
        >
          <Avatar name="Sarah Mitchell" className="size-8" />
          <span className="hidden text-left leading-tight xl:block">
            <span className="block text-[13px] font-medium text-foreground">
              Sarah Mitchell
            </span>
            <span className="block text-[11px] text-muted-foreground">
              Owner
            </span>
          </span>
          <ChevronDown
            className="hidden size-3.5 text-faint xl:block"
            strokeWidth={2}
          />
        </button>
      </div>
    </header>
  );
}
