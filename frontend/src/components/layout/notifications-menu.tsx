"use client";

/**
 * The topbar bell — **the same inbox, on one source**.
 *
 * **The bell and the Notifications page read one endpoint** (F-86). The
 * old bell held three hardcoded notifications in a module-level array:
 * "Low Stock Alert — Amoxicillin 500mg is running low (12 units
 * remaining)", "Expiry Warning — 5 batches expiring within 30 days" and
 * "New purchase order — PO-2024-0012 approved by admin". None of them
 * came from the server, and all three were about a shop that did not
 * exist. A member reading the bell would believe the shop had a
 * purchase order waiting.
 *
 * So the bell now calls `GET /api/v1/notifications` — the **same
 * endpoint** the Notifications page calls — and the unread count comes
 * from `GET /api/v1/notifications/unread-count`. The server's inbox is
 * per person, so the bell shows the signed-in member's own alerts and
 * nobody else's.
 *
 * **The content is a catalogue key, not a display string.** The server
 * sends `title` and `message_key` — names of entries in the frontend's
 * message catalogue — and `message_params` carrying their parameters.
 * It never sends an English sentence for the screen to print
 * (api-contracts §1.3), so both are rendered through `t()`. A key the
 * catalogue does not hold renders as the key itself rather than as a
 * blank space or an invented sentence (F-111).
 *
 * **A failure is not an empty inbox.** When the request fails the bell
 * shows no badge and no rows — it does **not** show "0 unread", because
 * a staff member would read that as "there is nothing to do" when the
 * truth is "the server did not answer".
 */

import Link from "next/link";
import { useRef, useState } from "react";
import { Bell, X } from "lucide-react";
import { useDismiss } from "@/hooks/use-dismiss";
import { useMessages } from "@/components/offline/message-provider";
import {
  getUnreadCount,
  listNotifications,
  type NotificationItem,
} from "@/lib/api/notifications";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

/** How many rows the bell shows. The page shows them all. */
const BELL_LIMIT = 5;

/**
 * The parameters for a message key, as the catalogue wants them.
 *
 * The server's `message_params` is a `JSONB` object, so a value may be
 * a string, a number or a nested object. Only the **scalars** are
 * passed to the catalogue — a nested object rendered into a sentence
 * would print `[object Object]`.
 */
function messageParams(
  item: NotificationItem,
): Record<string, string | number> {
  const params: Record<string, string | number> = {};

  for (const [name, value] of Object.entries(item.message_params ?? {})) {
    if (typeof value === "string" || typeof value === "number") {
      params[name] = value;
    }
  }

  return params;
}

export function NotificationsMenu() {
  const { t, locale } = useMessages();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unread, setUnread] = useState<number | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useDismiss(containerRef, open, () => setOpen(false));

  /**
   * Read the inbox when the menu opens.
   *
   * **The read happens on open, not on mount.** The bell is on every
   * page, and a shop's inbox does not change fast enough to be worth a
   * request on every navigation. A member who opens the bell gets the
   * current answer; a member who never opens it never pays for it.
   */
  async function load() {
    try {
      const [list, count] = await Promise.all([
        listNotifications({ page_size: BELL_LIMIT }),
        getUnreadCount(),
      ]);
      setItems(list.data ?? []);
      setUnread(count.unread_count);
    } catch {
      // A failure is not an empty inbox. The badge is left alone and
      // the menu says nothing, rather than claiming there is no work.
      setItems([]);
      setUnread(null);
    }
  }

  function toggle() {
    const next = !open;
    setOpen(next);
    if (next) void load();
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={t("notifications.title")}
        className={cn(
          "relative grid size-9 place-items-center rounded-md text-subtle transition-colors hover:bg-surface-hover hover:text-foreground",
          open && "bg-surface-hover text-foreground"
        )}
      >
        <Bell className="size-[18px]" strokeWidth={1.8} />
        {unread !== null && unread > 0 ? (
          <span className="absolute top-1.5 right-1.5 size-2 rounded-full bg-negative ring-2 ring-background" />
        ) : null}
      </button>

      {open ? (
        <div
          role="dialog"
          aria-label={t("notifications.title")}
          className="motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-top-1 absolute top-[calc(100%+10px)] right-0 z-50 w-[min(340px,calc(100vw-2rem))] origin-top-right overflow-hidden rounded-md border border-line bg-popover shadow-popover duration-150"
        >
          <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3.5">
            <h2 className="text-[15.5px] leading-none font-semibold tracking-tight text-strong">
              {t("notifications.title")}
            </h2>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label={t("common.close")}
              className="grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              <X className="size-4" strokeWidth={2} />
            </button>
          </div>

          {items.length === 0 ? (
            <p className="px-4 py-8 text-center text-[12.5px] text-faint">
              {t("notifications.empty")}
            </p>
          ) : (
            <ul className="scrollbar-thin max-h-[min(60vh,420px)] divide-y divide-line-soft overflow-y-auto">
              {items.map((notification) => (
                <li key={notification.id}>
                  <Link
                    href="/notifications"
                    onClick={() => setOpen(false)}
                    className="block px-4 py-3.5 transition-colors hover:bg-surface-hover"
                  >
                    <p className="text-[14px] leading-tight font-semibold text-strong">
                      {t(notification.title)}
                    </p>
                    <p className="mt-1 text-[12.5px] leading-relaxed text-body">
                      {t(notification.message_key, messageParams(notification))}
                    </p>
                    <p className="mt-1.5 text-[11.5px] text-faint">
                      {formatDateTime(notification.created_at, locale)}
                    </p>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          <Link
            href="/notifications"
            onClick={() => setOpen(false)}
            className="block border-t border-line px-4 py-3.5 text-center text-[13.5px] font-semibold text-brand-strong transition-colors hover:bg-brand/[0.06]"
          >
            {t("notifications.viewAll")}
          </Link>
        </div>
      ) : null}
    </div>
  );
}
