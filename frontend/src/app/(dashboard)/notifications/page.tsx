"use client";

import { useMemo, useState } from "react";
import {
  BellOff,
  BellRing,
  Check,
  CheckCheck,
  PackageCheck,
  PackageX,
  ShoppingCart,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { StatusBadge } from "@/components/inventory/status-badge";
import { SectionCard } from "@/components/dashboard/section-card";
import { FilterChip } from "@/components/ui/filter-chip";
import { cn } from "@/lib/utils";

type NotificationType =
  | "expiry"
  | "low-stock"
  | "sale"
  | "purchase"
  | "system";

type Notification = {
  id: number;
  type: NotificationType;
  title: string;
  message: string;
  time: string;
  read: boolean;
};

const typeStyles: Record<
  NotificationType,
  { icon: LucideIcon; tile: string }
> = {
  expiry: {
    icon: TriangleAlert,
    tile: "bg-negative/12 text-negative ring-negative/15",
  },
  "low-stock": {
    icon: PackageX,
    tile: "bg-warning/12 text-warning ring-warning/15",
  },
  sale: {
    icon: ShoppingCart,
    tile: "bg-positive/12 text-positive ring-positive/15",
  },
  purchase: {
    icon: PackageCheck,
    tile: "bg-info/12 text-info ring-info/15",
  },
  system: {
    icon: BellRing,
    tile: "bg-brand/12 text-brand-strong ring-brand/15",
  },
};

const initialNotifications: Notification[] = [
  {
    id: 1,
    type: "expiry",
    title: "Expiry Alert",
    message: "Amoxicillin 250mg (BAT-2024-006) expires in 7 days",
    time: "2024-12-15 08:00",
    read: false,
  },
  {
    id: 2,
    type: "low-stock",
    title: "Low Stock Alert",
    message: "Losartan 50mg is running low (8 units remaining)",
    time: "2024-12-15 07:30",
    read: false,
  },
  {
    id: 3,
    type: "sale",
    title: "Sale Completed",
    message: "Invoice PH2401-0001 completed - $151.25",
    time: "2024-12-15 08:45",
    read: false,
  },
  {
    id: 4,
    type: "purchase",
    title: "Purchase Received",
    message: "PO-2024-001 received - 12 items from PharmaCorp",
    time: "2024-12-15 10:00",
    read: true,
  },
  {
    id: 5,
    type: "expiry",
    title: "Expiry Warning",
    message: "Paracetamol Syrup (BAT-2023-020) expires in 13 days",
    time: "2024-12-14 08:00",
    read: true,
  },
  {
    id: 6,
    type: "low-stock",
    title: "Low Stock Alert",
    message: "Azithromycin 250mg is critically low (3 units)",
    time: "2024-12-14 07:30",
    read: true,
  },
  {
    id: 7,
    type: "sale",
    title: "Large Sale",
    message: "Invoice PH2401-0005 - $311.30 (unpaid)",
    time: "2024-12-13 14:30",
    read: true,
  },
  {
    id: 8,
    type: "system",
    title: "System Update",
    message: "BunotiQ POS updated to v2.4.1 with faster checkout",
    time: "2024-12-13 02:00",
    read: true,
  },
  {
    id: 9,
    type: "purchase",
    title: "PO Approved",
    message: "PO-2024-003 approved and sent to supplier",
    time: "2024-12-12 11:00",
    read: true,
  },
  {
    id: 10,
    type: "sale",
    title: "Payment Received",
    message: "Payment of $200 received from John Smith",
    time: "2024-12-12 09:15",
    read: true,
  },
];

const filters: { value: string; label: string }[] = [
  { value: "all", label: "All" },
  { value: "unread", label: "Unread" },
  { value: "expiry", label: "Expiry" },
  { value: "low-stock", label: "Low Stock" },
  { value: "sale", label: "Sale" },
  { value: "purchase", label: "Purchase" },
  { value: "system", label: "System" },
];

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState(initialNotifications);
  const [filter, setFilter] = useState("all");

  const unreadCount = notifications.filter((item) => !item.read).length;

  const visible = useMemo(() => {
    if (filter === "all") return notifications;
    if (filter === "unread") {
      return notifications.filter((item) => !item.read);
    }
    return notifications.filter((item) => item.type === filter);
  }, [notifications, filter]);

  function markAllRead() {
    setNotifications((current) =>
      current.map((item) => ({ ...item, read: true }))
    );
  }

  function markRead(id: number) {
    setNotifications((current) =>
      current.map((item) =>
        item.id === id ? { ...item, read: true } : item
      )
    );
  }

  function remove(id: number) {
    setNotifications((current) =>
      current.filter((item) => item.id !== id)
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Notifications"
        description={
          <>
            Stay updated with pharmacy alerts and activities
            {unreadCount > 0 && (
              <StatusBadge tone="brand" className="ml-1.5 align-middle">
                {unreadCount} unread
              </StatusBadge>
            )}
          </>
        }
        actions={
          <ActionButton
            variant="outline"
            onClick={markAllRead}
            disabled={unreadCount === 0}
          >
            <CheckCheck className="size-4" strokeWidth={1.9} />
            Mark All Read
          </ActionButton>
        }
      />

      <div className="dash-in flex flex-wrap items-center gap-2">
        {filters.map((item) => (
          <FilterChip
            key={item.value}
            active={filter === item.value}
            onClick={() => setFilter(item.value)}
          >
            {item.label}
          </FilterChip>
        ))}
      </div>

      {visible.length === 0 ? (
        <SectionCard className="dash-in flex flex-col items-center px-6 py-16 text-center">
          <span className="grid size-12 place-items-center rounded-2xl bg-surface-hover text-faint ring-1 ring-line ring-inset">
            <BellOff className="size-6" strokeWidth={1.7} />
          </span>
          <p className="mt-4 text-[14px] font-medium text-strong">
            You&apos;re all caught up
          </p>
          <p className="mt-1 max-w-xs text-[12.5px] text-muted-foreground">
            There are no notifications in this category right now.
          </p>
        </SectionCard>
      ) : (
        <ul className="dash-in space-y-2.5">
          {visible.map((notification) => {
            const style = typeStyles[notification.type];
            const Icon = style.icon;

            return (
              <li
                key={notification.id}
                className={cn(
                  "group relative flex items-start gap-4 rounded-xl border px-4 py-4 transition-colors sm:px-5",
                  !notification.read
                    ? "border-brand/30 bg-brand/[0.035]"
                    : "border-line bg-panel hover:border-line-strong hover:bg-panel-raised"
                )}
              >
                {!notification.read && (
                  <span className="absolute inset-y-4 left-0 w-[3px] rounded-r-full bg-brand-strong" />
                )}

                <span
                  className={cn(
                    "grid size-10 shrink-0 place-items-center rounded-[11px] ring-1 ring-inset",
                    style.tile
                  )}
                >
                  <Icon className="size-[18px]" strokeWidth={1.9} />
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p className="text-[13px] font-semibold text-strong">
                      {notification.title}
                    </p>
                    {!notification.read && (
                      <span className="size-1.5 rounded-full bg-brand-strong" />
                    )}
                  </div>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-body">
                    {notification.message}
                  </p>
                  <p className="mt-1.5 text-[11px] text-faint tabular-nums">
                    {notification.time}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-1 self-center">
                  {!notification.read && (
                    <button
                      type="button"
                      onClick={() => markRead(notification.id)}
                      className="grid size-8 place-items-center rounded-lg text-subtle transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-brand/40 focus-visible:outline-none"
                      aria-label={`Mark ${notification.title} as read`}
                      title="Mark as read"
                    >
                      <Check className="size-4" strokeWidth={1.9} />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => remove(notification.id)}
                    className="grid size-8 place-items-center rounded-lg text-faint transition-colors hover:bg-negative/10 hover:text-negative focus-visible:ring-2 focus-visible:ring-brand/40 focus-visible:outline-none"
                    aria-label={`Delete ${notification.title} notification`}
                    title="Delete notification"
                  >
                    <Trash2 className="size-4" strokeWidth={1.8} />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
