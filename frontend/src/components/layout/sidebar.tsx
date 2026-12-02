"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Cross,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Avatar } from "@/components/ui/avatar";
import { navItems } from "@/components/layout/nav-data";

type SidebarProps = {
  open: boolean;
  onClose: () => void;
};

function isChildActive(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

function getActiveChildHref(pathname: string, hrefs: string[]) {
  return hrefs
    .filter((href) => isChildActive(pathname, href))
    .sort((a, b) => b.length - a.length)[0];
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const pathname = usePathname();
  const [expanded, setExpanded] = useState<string[]>(() =>
    navItems
      .filter((item) =>
        item.children?.some((child) => isChildActive(pathname, child.href))
      )
      .map((item) => item.label)
  );

  function toggleGroup(label: string) {
    setExpanded((current) =>
      current.includes(label)
        ? current.filter((entry) => entry !== label)
        : [...current, label]
    );
  }

  return (
    <aside
      className={cn(
        "fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col border-r border-sidebar-border bg-sidebar transition-transform duration-300 ease-out lg:translate-x-0",
        open ? "translate-x-0" : "-translate-x-full"
      )}
      aria-label="Main navigation"
    >
      <div className="flex h-16 shrink-0 items-center gap-3 border-b border-sidebar-border px-4">
        <span className="grid size-9 shrink-0 place-items-center rounded-[11px] bg-brand shadow-[0_0_20px_-6px_rgba(201,241,90,0.65)]">
          <Cross className="size-[18px] text-brand-ink" strokeWidth={2.6} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-[16px] leading-tight font-semibold tracking-tight text-foreground">
            BunotiQ
          </p>
          <p className="truncate text-[10.5px] leading-tight tracking-wide text-muted-foreground">
            Inventory Management
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="grid size-7 place-items-center rounded-md text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground lg:hidden"
          aria-label="Close navigation"
        >
          <X className="size-4" />
        </button>
      </div>

      <nav className="scrollbar-thin flex-1 overflow-y-auto px-2.5 py-4">
        <ul className="flex flex-col gap-0.5">
          {navItems.map((item) => {
            const activeChildHref = item.children
              ? getActiveChildHref(
                  pathname,
                  item.children.map((child) => child.href)
                )
              : undefined;
            const childActive = Boolean(activeChildHref);
            const active = item.href
              ? pathname === item.href
              : childActive;
            const isOpen = expanded.includes(item.label);
            const Icon = item.icon;

            return (
              <li key={item.label}>
                {item.href ? (
                  <Link
                    href={item.href}
                    onClick={onClose}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "group relative flex h-9 items-center gap-2.5 rounded-lg px-3 text-[14px] font-medium transition-colors",
                      active
                        ? "bg-brand-soft text-brand-strong"
                        : "text-body hover:bg-surface-hover hover:text-foreground"
                    )}
                  >
                    {active && (
                      <span className="absolute top-1/2 left-0 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-strong" />
                    )}
                    <Icon
                      className={cn(
                        "size-[17px] shrink-0 transition-colors",
                        active
                          ? "text-brand-strong"
                          : "text-subtle group-hover:text-foreground"
                      )}
                      strokeWidth={1.8}
                    />
                    <span className="flex-1 truncate">{item.label}</span>
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => toggleGroup(item.label)}
                    aria-expanded={isOpen}
                    className={cn(
                      "group relative flex h-9 w-full items-center gap-2.5 rounded-lg px-3 text-[14px] font-medium transition-colors",
                      childActive
                        ? "text-brand-strong"
                        : "text-body hover:bg-surface-hover hover:text-foreground"
                    )}
                  >
                    <Icon
                      className={cn(
                        "size-[17px] shrink-0 transition-colors",
                        childActive
                          ? "text-brand-strong"
                          : "text-subtle group-hover:text-foreground"
                      )}
                      strokeWidth={1.8}
                    />
                    <span className="flex-1 truncate text-left">
                      {item.label}
                    </span>
                    <ChevronDown
                      className={cn(
                        "size-3.5 shrink-0 text-faint transition-transform duration-200",
                        isOpen && "rotate-180"
                      )}
                      strokeWidth={2}
                    />
                  </button>
                )}

                {item.children && isOpen && (
                  <ul className="mt-0.5 mb-1 ml-[26px] flex flex-col gap-0.5 border-l border-line pl-3">
                    {item.children.map((child) => {
                      const childIsActive =
                        child.href === activeChildHref;
                      const ChildIcon = child.icon;
                      return (
                        <li key={child.href}>
                          <Link
                            href={child.href}
                            onClick={onClose}
                            aria-current={
                              childIsActive ? "page" : undefined
                            }
                            className={cn(
                              "group flex h-8 items-center gap-2 rounded-md px-2 text-[13px] transition-colors",
                              childIsActive
                                ? "bg-brand-soft font-medium text-brand-strong"
                                : "text-subtle hover:bg-surface-hover hover:text-foreground"
                            )}
                          >
                            <ChildIcon
                              className={cn(
                                "size-[14px] shrink-0 transition-colors",
                                childIsActive
                                  ? "text-brand-strong"
                                  : "text-faint group-hover:text-foreground"
                              )}
                              strokeWidth={1.8}
                            />
                            <span className="flex-1 truncate">
                              {child.label}
                            </span>
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="shrink-0 border-t border-sidebar-border p-2.5">
        <button
          type="button"
          className="flex w-full items-center gap-2.5 rounded-lg p-1.5 text-left transition-colors hover:bg-surface-hover"
          aria-label="Open account menu"
        >
          <Avatar name="Sarah Mitchell" className="size-8" />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-medium text-foreground">
              Sarah Mitchell
            </span>
            <span className="block truncate text-[11px] text-muted-foreground">
              Pharmacy Owner
            </span>
          </span>
          <ChevronRight
            className="size-4 shrink-0 text-faint"
            strokeWidth={1.8}
          />
        </button>
      </div>
    </aside>
  );
}
