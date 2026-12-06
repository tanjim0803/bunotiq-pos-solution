"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Trash2 } from "lucide-react";
import { ConflictList } from "@/components/offline/conflict-list";
import { useMessages } from "@/components/offline/message-provider";
import { useSync } from "@/components/offline/sync-provider";
import { ActionButton } from "@/components/ui/action-button";
import { db } from "@/lib/db";
import type { PendingOperationRecord } from "@/lib/db/schema";
import { retryOperation } from "@/lib/offline/outbox";

/**
 * The sync screen.
 *
 * It holds the "Sync now" action, the list of operations that have not
 * been confirmed, and the conflict review list. Every operation that
 * is not confirmed is **visible here** — nothing disappears quietly.
 */
export default function SyncSettingsPage() {
  const { t } = useMessages();
  const { counts, lastSyncAt, online, syncing, syncNow, clearData, refresh } =
    useSync();
  const [operations, setOperations] = useState<PendingOperationRecord[]>([]);

  const load = useCallback(async () => {
    const all = await db().pending_operations
      .orderBy("created_at")
      .reverse()
      .toArray();
    setOperations(all.filter((op) => op.status !== "synced"));
  }, []);

  useEffect(() => {
    // Deferred onto a microtask, so the state update lands outside the
    // effect body. The list is read from a live store, so it is loaded
    // when the screen mounts and again after every action.
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load, counts]);

  async function handleClear() {
    if (!window.confirm(t("sync.clearData.body"))) return;
    await clearData();
    await load();
  }

  async function handleRetry(operationId: string) {
    await retryOperation(operationId);
    await load();
    await refresh();
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-lg font-semibold text-foreground">
          {t("sync.title")}
        </h1>
        <p className="mt-1 text-[13px] text-muted-foreground">
          {lastSyncAt
            ? t("sync.lastSynced", {
                time: new Date(lastSyncAt).toLocaleString(),
              })
            : t("sync.neverSynced")}
        </p>
      </header>

      {!online && (
        <p className="rounded-md border border-warning/30 bg-warning/[0.06] px-4 py-3 text-[13px] text-warning">
          {t("sync.offlineBanner")}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <ActionButton
          type="button"
          variant="primary"
          disabled={syncing}
          onClick={async () => {
            await syncNow();
            await load();
          }}
        >
          <RefreshCw
            className={syncing ? "size-4 animate-spin" : "size-4"}
            strokeWidth={2}
          />
          {t("sync.syncNow")}
        </ActionButton>

        <ActionButton type="button" variant="secondary" onClick={handleClear}>
          <Trash2 className="size-4" strokeWidth={2} />
          {t("sync.clearData.confirm")}
        </ActionButton>
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-foreground">
          {t("sync.pendingCount", { count: counts.pending })}
        </h2>

        {operations.length === 0 ? (
          <p className="rounded-lg border border-line bg-panel px-5 py-8 text-center text-[13px] text-muted-foreground">
            {t("sync.status.idle")}
          </p>
        ) : (
          <ul className="space-y-2">
            {operations.map((operation) => (
              <li
                key={operation.operation_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-panel px-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-[13px] font-medium text-foreground">
                    {operation.operation_type}
                  </p>
                  <p className="mt-0.5 text-[12px] text-muted-foreground">
                    {new Date(operation.client_created_at).toLocaleString()}
                    {operation.error_code
                      ? ` · ${operation.error_code}`
                      : ""}
                  </p>
                </div>

                <ActionButton
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void handleRetry(operation.operation_id)}
                >
                  {t("sync.retryOperation")}
                </ActionButton>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-foreground">
          {t("sync.conflicts.title")}
        </h2>
        <p className="text-[13px] text-muted-foreground">
          {t("sync.conflicts.subtitle")}
        </p>
        <ConflictList />
      </section>
    </div>
  );
}
