"use client";

import Link from "next/link";
import {
  AlertTriangle,
  Check,
  CloudOff,
  RefreshCw,
  WifiOff,
} from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { useSync } from "@/components/offline/sync-provider";
import { cn } from "@/lib/utils";

/**
 * The header sync indicator (spec §8, skill step 9).
 *
 * It shows the sync state: idle, syncing, the pending count, the failed
 * count and the offline state. The pending and failed counts are the
 * point — an operation that is stuck must be **visible to staff**, never
 * invisible.
 */
export function SyncIndicator() {
  const { t } = useMessages();
  const { status, counts, syncing, syncNow } = useSync();

  const label = describe(t, status, counts.pending, counts.failed);

  const icon = (() => {
    switch (status) {
      case "syncing":
        return (
          <RefreshCw className="size-[15px] animate-spin" strokeWidth={2} />
        );
      case "offline":
        return <WifiOff className="size-[15px]" strokeWidth={2} />;
      case "failed":
        return <AlertTriangle className="size-[15px]" strokeWidth={2} />;
      case "conflict":
        return <AlertTriangle className="size-[15px]" strokeWidth={2} />;
      case "pending":
        return <CloudOff className="size-[15px]" strokeWidth={2} />;
      default:
        return <Check className="size-[15px]" strokeWidth={2} />;
    }
  })();

  const tone = (() => {
    switch (status) {
      case "failed":
      case "conflict":
        return "border-danger/30 bg-danger/[0.06] text-danger";
      case "offline":
        return "border-warning/30 bg-warning/[0.06] text-warning";
      case "pending":
      case "syncing":
        return "border-line bg-panel text-body";
      default:
        return "border-transparent bg-transparent text-subtle";
    }
  })();

  const needsAttention = status === "failed" || status === "conflict";

  const content = (
    <>
      {icon}
      <span className="hidden sm:inline">{label}</span>
      <span className="sm:hidden" aria-hidden>
        {counts.pending > 0 ? counts.pending : null}
      </span>
    </>
  );

  const classes = cn(
    "inline-flex h-9 items-center gap-2 rounded-md border px-2.5 text-[12.5px] font-semibold transition-colors",
    tone,
  );

  // A failure or a conflict goes to the review screen; the rest is a
  // plain status, with "Sync now" as its own action.
  if (needsAttention) {
    return (
      <Link
        href="/settings/sync"
        className={classes}
        title={label}
        aria-label={label}
      >
        {content}
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-1.5">
      <span className={classes} title={label} aria-live="polite">
        {content}
      </span>
      <button
        type="button"
        onClick={() => void syncNow()}
        disabled={syncing}
        className="inline-flex size-9 items-center justify-center rounded-md border border-transparent text-subtle transition-colors hover:bg-surface-hover hover:text-foreground disabled:cursor-not-allowed disabled:opacity-50"
        aria-label={t("sync.syncNow")}
        title={t("sync.syncNow")}
      >
        <RefreshCw
          className={cn("size-[15px]", syncing && "animate-spin")}
          strokeWidth={2}
        />
      </button>
    </div>
  );
}

/** The indicator's label, for the current state. */
function describe(
  t: (key: string, values?: Record<string, string | number>) => string,
  status: string,
  pending: number,
  failed: number,
): string {
  switch (status) {
    case "syncing":
      return t("sync.status.syncing");
    case "offline":
      return t("sync.status.offline", { count: pending });
    case "failed":
      return t("sync.status.failed", { count: failed });
    case "conflict":
      return t("sync.status.conflict", { count: pending });
    case "pending":
      return t("sync.status.pending", { count: pending });
    default:
      return t("sync.status.idle");
  }
}
