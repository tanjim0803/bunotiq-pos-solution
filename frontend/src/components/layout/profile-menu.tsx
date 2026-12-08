"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import {
  ChevronDown,
  CircleHelp,
  CreditCard,
  LogOut,
  Settings,
  User,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { useDismiss } from "@/hooks/use-dismiss";
import { useSession } from "@/components/auth/session-provider";
import { cn } from "@/lib/utils";

type MenuItem = {
  label: string;
  href: string;
  icon: LucideIcon;
};

const menuItems: MenuItem[] = [
  { label: "My Profile", href: "/profile", icon: User },
  { label: "Settings", href: "/settings", icon: Settings },
  { label: "Billing", href: "/settings/payment", icon: CreditCard },
  { label: "Help & Support", href: "/support", icon: CircleHelp },
];

export function ProfileMenu() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const { session, signOut } = useSession();

  useDismiss(containerRef, open, () => setOpen(false));

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Open profile menu"
        className={cn(
          "flex items-center gap-2.5 rounded-md py-1 pr-1.5 pl-1 transition-colors hover:bg-surface-hover",
          open && "bg-surface-hover"
        )}
      >
        <Avatar name={session?.full_name ?? ""} className="size-8" />
        <span className="hidden text-left leading-tight xl:block">
          <span className="block text-[13px] font-medium text-foreground">
            {session?.full_name ?? ""}
          </span>
          <span className="block text-[11px] text-muted-foreground">
            {session?.is_owner ? "Owner" : (session?.role_keys[0] ?? "")}
          </span>
        </span>
        <ChevronDown
          className={cn(
            "hidden size-3.5 text-faint transition-transform duration-200 xl:block",
            open && "rotate-180"
          )}
          strokeWidth={2}
        />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Account"
          className="motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-top-1 absolute top-[calc(100%+10px)] right-0 z-50 w-[min(300px,calc(100vw-2rem))] origin-top-right overflow-hidden rounded-md border border-line bg-popover p-1.5 shadow-popover duration-150"
        >
          <div className="flex items-center gap-3 px-2 pt-2 pb-3">
            <Avatar name={session?.full_name ?? ""} className="size-11 text-[13px]" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[15px] leading-tight font-semibold text-strong">
                {session?.full_name ?? ""}
              </span>
              <span className="mt-0.5 block truncate text-[12.5px] text-muted-foreground">
                {session?.email ?? ""}
              </span>
              <span className="mt-1.5 inline-flex items-center rounded-sm border border-brand/25 bg-brand-soft px-2 py-[3px] text-[11px] leading-none font-medium text-brand-strong">
                {session?.is_owner ? "Owner" : (session?.role_keys[0] ?? "")}
              </span>
            </span>
          </div>

          <div className="border-t border-line-soft" />

          <div className="py-1">
            {menuItems.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  role="menuitem"
                  onClick={() => setOpen(false)}
                  className="group flex h-10 items-center gap-3 rounded-sm px-2.5 text-[13.5px] font-medium text-body transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring/40 focus-visible:outline-none"
                >
                  <Icon
                    className="size-[18px] shrink-0 text-subtle transition-colors group-hover:text-foreground"
                    strokeWidth={1.8}
                  />
                  {item.label}
                </Link>
              );
            })}
          </div>

          <div className="border-t border-line-soft" />

          <div className="pt-1">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                void signOut();
              }}
              className="group flex h-10 w-full items-center gap-3 rounded-sm px-2.5 text-[13.5px] font-medium text-negative transition-colors hover:bg-negative/10 focus-visible:bg-negative/10 focus-visible:ring-2 focus-visible:ring-ring/40 focus-visible:outline-none"
            >
              <LogOut
                className="size-[18px] shrink-0"
                strokeWidth={1.8}
              />
              Sign Out
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
