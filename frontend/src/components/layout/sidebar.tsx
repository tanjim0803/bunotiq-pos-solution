"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { ChevronDown, ChevronRight, Cross, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { Avatar } from "@/components/ui/avatar";
import { useVisibleNav } from "@/components/layout/use-visible-nav";
import { useSession } from "@/components/auth/session-provider";

type SidebarProps = {
  open: boolean;
  onClose: () => void;
  collapsed: boolean;
  onExpand: () => void;
};

function isChildActive(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

function getActiveChildHref(pathname: string, hrefs: string[]) {
  return hrefs
    .filter((href) => isChildActive(pathname, href))
    .sort((a, b) => b.length - a.length)[0];
}

export function Sidebar({ open, onClose, collapsed, onExpand }: SidebarProps) {
  const pathname = usePathname();
  const navItems = useVisibleNav();
  const { session } = useSession();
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
        "fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col border-r border-sidebar-border bg-sidebar pharmacy-pattern transition-[width,transform] duration-200 ease-out lg:translate-x-0",
        open ? "translate-x-0" : "-translate-x-full",
        collapsed && "lg:w-[72px]"
      )}
      aria-label="Main navigation"
    >
      <div
        className={cn(
          "flex h-16 shrink-0 items-center gap-3 border-b border-sidebar-border px-4",
          collapsed && "lg:justify-center lg:gap-0 lg:px-0"
        )}
      >
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-primary text-primary-foreground">
          <Cross className="size-[17px]" strokeWidth={2.4} />
        </span>
        <div className={cn("min-w-0 flex-1", collapsed && "lg:hidden")}>
          <p className="truncate text-[16px] leading-tight font-semibold tracking-tight text-foreground">
            BunotiQ
          </p>
          <p className="truncate text-[11px] leading-tight text-muted-foreground">
            Pharmacy operations
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="grid size-8 place-items-center rounded-sm text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground lg:hidden"
          aria-label="Close navigation"
        >
          <X className="size-4" />
        </button>
      </div>

      <nav
        className={cn(
          "scrollbar-thin flex-1 overflow-y-auto px-2.5 py-4",
          collapsed && "lg:px-2"
        )}
      >
        <ul className="flex flex-col gap-0.5">
          {navItems.map((item) => {
            const activeChildHref = item.children
              ? getActiveChildHref(
                  pathname,
                  item.children.map((child) => child.href)
                )
              : undefined;
            const childActive = Boolean(activeChildHref);
            const active = item.href ? pathname === item.href : childActive;
            const isOpen = expanded.includes(item.label);
            const Icon = item.icon;

            return (
              <li key={item.label}>
                {item.href ? (
                  <Link
                    href={item.href}
                    onClick={onClose}
                    aria-current={active ? "page" : undefined}
                    title={item.label}
                    className={cn(
                      "group relative flex h-9 items-center gap-2.5 rounded-md px-3 text-[13.5px] font-medium transition-colors",
                      active
                        ? "bg-brand-soft text-brand-strong"
                        : "text-body hover:bg-surface-hover hover:text-foreground",
                      collapsed && "lg:justify-center lg:px-0"
                    )}
                  >
                    {active && (
                      <span className="absolute top-1/2 left-0 h-4 w-[2px] -translate-y-1/2 bg-primary" />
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
                    <span
                      className={cn(
                        "flex-1 truncate",
                        collapsed && "lg:hidden"
                      )}
                    >
                      {item.label}
                    </span>
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      if (collapsed) {
                        onExpand();
                        setExpanded((current) =>
                          current.includes(item.label)
                            ? current
                            : [...current, item.label]
                        );
                        return;
                      }
                      toggleGroup(item.label);
                    }}
                    aria-expanded={isOpen}
                    title={item.label}
                    className={cn(
                      "group relative flex h-9 w-full items-center gap-2.5 rounded-md px-3 text-[13.5px] font-medium transition-colors",
                      childActive
                        ? "text-brand-strong"
                        : "text-body hover:bg-surface-hover hover:text-foreground",
                      collapsed && "lg:justify-center lg:px-0"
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
                    <span
                      className={cn(
                        "flex-1 truncate text-left",
                        collapsed && "lg:hidden"
                      )}
                    >
                      {item.label}
                    </span>
                    <ChevronDown
                      className={cn(
                        "size-3.5 shrink-0 text-faint transition-transform duration-200",
                        isOpen && "rotate-180",
                        collapsed && "lg:hidden"
                      )}
                      strokeWidth={2}
                    />
                  </button>
                )}

                {item.children && isOpen && (
                  <ul
                    className={cn(
                      "mt-0.5 mb-1 ml-[26px] flex flex-col gap-0.5 border-l border-line pl-3",
                      collapsed && "lg:hidden"
                    )}
                  >
                    {item.children.map((child) => {
                      const childIsActive = child.href === activeChildHref;
                      const ChildIcon = child.icon;
                      return (
                        <li key={child.href}>
                          <Link
                            href={child.href}
                            onClick={onClose}
                            aria-current={childIsActive ? "page" : undefined}
                            className={cn(
                              "group flex h-8 items-center gap-2 rounded-sm px-2 text-[12.5px] transition-colors",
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
        <Link
          href="/profile"
          onClick={onClose}
          title="Profile"
          className={cn(
            "flex w-full items-center gap-2.5 rounded-md p-1.5 text-left transition-colors hover:bg-surface-hover",
            collapsed && "lg:justify-center"
          )}
          aria-label="Open your profile"
        >
          <Avatar name={session?.full_name ?? ""} className="size-8" />
          <span
            className={cn("min-w-0 flex-1", collapsed && "lg:hidden")}
          >
            <span className="block truncate text-[13px] font-medium text-foreground">
              {session?.full_name ?? ""}
            </span>
            <span className="block truncate text-[11px] text-muted-foreground">
              {session?.is_owner
                ? "Owner, BunotiQ"
                : (session?.role_keys.join(", ") ?? "")}
            </span>
          </span>
          <ChevronRight
            className={cn(
              "size-4 shrink-0 text-faint",
              collapsed && "lg:hidden"
            )}
            strokeWidth={1.8}
          />
        </Link>
      </div>
    </aside>
  );
}