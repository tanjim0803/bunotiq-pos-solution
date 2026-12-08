"use client";

/**
 * The notifications screen — **the caller's own inbox**.
 *
 * **The list is the server's.** It comes from
 * `GET /api/v1/notifications`, which reads the `notification_recipients`
 * table — the server's record of *who each notification was addressed
 * to* — bounded by the caller's own id. So the page sends no member id
 * and offers no filter that could widen the inbox.
 *
 * **The content is a catalogue key, not a display string.** The server
 * sends `title` and `message_key` — names of entries in the frontend's
 * message catalogue — and `message_params` carrying their parameters
 * (api-contracts §1.3). It never sends an English sentence for the
 * screen to print. So the title and the body are rendered through `t()`,
 * and a key the catalogue does not hold renders as **the key itself**
 * rather than as a blank space or an invented sentence (F-111).
 *
 * **Reading and dismissing are the server's, too.** Both write to the
 * caller's own recipient row. A dismissed notification leaves the inbox
 * — but it is not deleted, and the toggle shows it again.
 *
 * **The old screen is gone.** It showed ten invented notifications:
 * expiry alerts for batches that do not exist, sales "PH2401-0001" for a
 * shop whose invoice numbers are `INV-2026-0001`, amounts in **dollars**
 * in a country that spends in taka, and timestamps in **December 2024** —
 * two years before the business date the dashboard is computed for. A
 * pharmacist acting on "Low Stock Alert — Losartan 50mg is running low
 * (8 units remaining)" would go and reorder a medicine the server says
 * is in stock.
 */

import { useMemo, useState } from "react";
import { Check, X } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, Select } from "@/components/inventory/toolbar";
import { SummaryCard } from "@/components/inventory/summary-card";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  dismissNotification,
  listNotifications,
  markNotificationRead,
  NOTIFICATION_SEVERITIES,
  NOTIFICATION_TYPES,
  type NotificationItem,
  type NotificationSeverity,
  type NotificationType,
} from "@/lib/api/notifications";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 25;

/**
 * The parameters for a message key, as the catalogue wants them.
 *
 * The server's `message_params` is a `JSONB` object, so a value may be
 * a string, a number or a nested object. The catalogue's placeholders
 * are filled with the **scalar** values, and anything else is left out —
 * a nested object rendered into a sentence would print `[object Object]`.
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

/** The tone a severity wears. */
function toneForSeverity(severity: NotificationSeverity) {
  if (severity === "critical") return "negative" as const;
  if (severity === "warning") return "warning" as const;
  return "info" as const;
}

export default function NotificationsPage() {
  const { t, locale } = useMessages();
  const { busy, error, run } = useAction();

  const [type, setType] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [includeDismissed, setIncludeDismissed] = useState(false);
  const [page, setPage] = useState(1);

  const inbox = useResource<{ data: NotificationItem[] }>(
    () =>
      listNotifications({
        page,
        page_size: PAGE_SIZE,
        type: type === "all" ? undefined : (type as NotificationType),
        severity: severity === "all" ? undefined : (severity as NotificationSeverity),
        unread_only: unreadOnly || undefined,
        include_dismissed: includeDismissed || undefined,
      }),
    [type, severity, unreadOnly, includeDismissed, page],
  );

  const rows = useMemo(() => inbox.data?.data ?? [], [inbox.data]);

  const unread = useMemo(() => rows.filter((row) => !row.is_read).length, [rows]);
  const critical = useMemo(
    () => rows.filter((row) => row.severity === "critical").length,
    [rows],
  );

  const typeOptions = [
    { value: "all", label: t("common.all") },
    ...NOTIFICATION_TYPES.map((value) => ({
      value,
      label: t(`notifications.type.${value}`) || value,
    })),
  ];

  const severityOptions = [
    { value: "all", label: t("common.all") },
    ...NOTIFICATION_SEVERITIES.map((value) => ({
      value,
      label: t(`notifications.severity.${value}`) || value,
    })),
  ];

  async function markRead(item: NotificationItem) {
    const failure = await run(() => markNotificationRead(item.id));
    if (failure) return;
    inbox.reload();
  }

  async function dismiss(item: NotificationItem) {
    const failure = await run(() => dismissNotification(item.id));
    if (failure) return;
    inbox.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("notifications.title")}
        description={t("notifications.subtitle")}
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard
          label={t("notifications.shown")}
          value={rows.length}
          tone="brand"
          valueTone="brand"
        />
        <SummaryCard
          label={t("notifications.unread")}
          value={unread}
          tone="warning"
          valueTone="warning"
        />
        <SummaryCard
          label={t("notifications.critical")}
          value={critical}
          tone="negative"
          valueTone="negative"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <Select
          className="min-w-[150px]"
          ariaLabel={t("notifications.filterByType")}
          options={typeOptions}
          value={type}
          onChange={(value) => {
            setType(value);
            setPage(1);
          }}
        />
        <Select
          className="min-w-[150px]"
          ariaLabel={t("notifications.filterBySeverity")}
          options={severityOptions}
          value={severity}
          onChange={(value) => {
            setSeverity(value);
            setPage(1);
          }}
        />
        <label className="flex items-center gap-2 text-[12.5px] text-body">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(event) => {
              setUnreadOnly(event.target.checked);
              setPage(1);
            }}
            className="size-4 rounded border-line-strong accent-brand-strong"
          />
          {t("notifications.unreadOnly")}
        </label>
        <label className="flex items-center gap-2 text-[12.5px] text-body">
          <input
            type="checkbox"
            checked={includeDismissed}
            onChange={(event) => {
              setIncludeDismissed(event.target.checked);
              setPage(1);
            }}
            className="size-4 rounded border-line-strong accent-brand-strong"
          />
          {t("notifications.includeDismissed")}
        </label>
      </Toolbar>

      {error ? (
        <p className="text-[12.5px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      <ResourceState
        loading={inbox.loading}
        error={inbox.error}
        empty={rows.length === 0}
        emptyMessage={t("notifications.empty")}
        hasRows={rows.length > 0}
        onRetry={inbox.reload}
      >
        <ul className="divide-y divide-line-soft overflow-hidden rounded-lg border border-line bg-panel">
          {rows.map((item) => {
            const params = messageParams(item);

            return (
              <li
                key={item.id}
                className={cn(
                  "flex flex-col gap-3 px-5 py-4 transition-colors sm:flex-row sm:items-start sm:justify-between",
                  !item.is_read && "bg-brand/[0.03]",
                )}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone={toneForSeverity(item.severity)}>
                      {t(`notifications.severity.${item.severity}`) ||
                        item.severity}
                    </StatusBadge>
                    {!item.is_read ? (
                      <span className="size-1.5 rounded-full bg-brand-strong" />
                    ) : null}
                    <span className="text-[11.5px] text-faint">
                      {formatDateTime(item.created_at, locale)}
                    </span>
                  </div>

                  {/*
                    The title and the body are **catalogue keys**. The
                    server never sends a sentence for the screen to
                    print, so the screen renders the key through the
                    catalogue. A key the catalogue does not hold renders
                    as the key itself — the frontend never invents a
                    title for a notification whose key it does not hold
                    (F-111).
                  */}
                  <p className="mt-1.5 text-[13.5px] font-semibold text-strong">
                    {t(item.title)}
                  </p>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-body">
                    {t(item.message_key, params)}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {!item.is_read ? (
                    <ActionButton
                      variant="outline"
                      size="sm"
                      disabled={busy}
                      onClick={() => void markRead(item)}
                    >
                      <Check className="size-3.5" strokeWidth={2.2} />
                      {t("notifications.markRead")}
                    </ActionButton>
                  ) : null}
                  {item.is_dismissible && !item.is_dismissed ? (
                    <ActionButton
                      variant="soft"
                      size="sm"
                      disabled={busy}
                      onClick={() => void dismiss(item)}
                    >
                      <X className="size-3.5" strokeWidth={2.2} />
                      {t("notifications.dismiss")}
                    </ActionButton>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      </ResourceState>

      {rows.length > 0 ? (
        <div className="flex items-center justify-between gap-3 text-[12.5px] text-faint">
          <span>
            {t("common.page")} {page} · {t("notifications.shown")}{" "}
            {rows.length}
          </span>
          <div className="flex items-center gap-2">
            <ActionButton
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((value) => value - 1)}
            >
              {t("common.back")}
            </ActionButton>
            <ActionButton
              variant="outline"
              size="sm"
              disabled={rows.length < PAGE_SIZE}
              onClick={() => setPage((value) => value + 1)}
            >
              {t("common.next")}
            </ActionButton>
          </div>
        </div>
      ) : null}
    </div>
  );
}
