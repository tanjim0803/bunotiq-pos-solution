"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { Bell, X } from "lucide-react";
import { useDismiss } from "@/hooks/use-dismiss";
import { cn } from "@/lib/utils";

type AppNotification = {
  id: number;
  title: string;
  message: string;
  time: string;
};

const notifications: AppNotification[] = [
  {
    id: 1,
    title: "Low Stock Alert",
    message: "Amoxicillin 500mg is running low (12 units remaining)",
    time: "2 min ago",
  },
  {
    id: 2,
    title: "Expiry Warning",
    message: "5 batches expiring within 30 days",
    time: "1 hour ago",
  },
  {
    id: 3,
    title: "New Purchase Order",
    message: "PO-2024-0012 approved by admin",
    time: "3 hours ago",
  },
];

export function NotificationsMenu() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useDismiss(containerRef, open, () => setOpen(false));

  const unread = notifications.length;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label="Notifications"
        className={cn(
          "relative grid size-9 place-items-center rounded-lg text-subtle transition-colors hover:bg-surface-hover hover:text-foreground",
          open && "bg-surface-hover text-foreground"
        )}
      >
        <Bell className="size-[18px]" strokeWidth={1.8} />
        {unread > 0 && (
          <span className="absolute top-1.5 right-1.5 size-2 rounded-full bg-negative ring-2 ring-background" />
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="animate-in fade-in zoom-in-95 slide-in-from-top-2 absolute top-[calc(100%+10px)] right-0 z-50 w-[min(340px,calc(100vw-2rem))] origin-top-right overflow-hidden rounded-2xl border border-line bg-popover shadow-[0_24px_70px_-24px_rgba(0,0,0,0.7)] duration-150"
        >
          <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3.5">
            <h2 className="text-[15.5px] leading-none font-semibold tracking-tight text-strong">
              Notifications
            </h2>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close notifications"
              className="grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              <X className="size-4" strokeWidth={2} />
            </button>
          </div>

          <ul className="scrollbar-thin max-h-[min(60vh,420px)] divide-y divide-line-soft overflow-y-auto">
            {notifications.map((notification) => (
              <li key={notification.id}>
                <Link
                  href="/notifications"
                  onClick={() => setOpen(false)}
                  className="block px-4 py-3.5 transition-colors hover:bg-surface-hover"
                >
                  <p className="text-[14px] leading-tight font-semibold text-strong">
                    {notification.title}
                  </p>
                  <p className="mt-1 text-[12.5px] leading-relaxed text-body">
                    {notification.message}
                  </p>
                  <p className="mt-1.5 text-[11.5px] text-faint">
                    {notification.time}
                  </p>
                </Link>
              </li>
            ))}
          </ul>

          <Link
            href="/notifications"
            onClick={() => setOpen(false)}
            className="block border-t border-line px-4 py-3.5 text-center text-[13.5px] font-semibold text-brand-strong transition-colors hover:bg-brand/[0.06]"
          >
            View All Notifications
          </Link>
        </div>
      )}
    </div>
  );
}
