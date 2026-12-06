"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, Trash2 } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { useSync } from "@/components/offline/sync-provider";
import { ActionButton } from "@/components/ui/action-button";
import { db } from "@/lib/db";
import type { SyncConflictRecord } from "@/lib/db/schema";
import { discardOperation, retryOperation } from "@/lib/offline/outbox";

/**
 * The conflict review screen (spec §8, skill step 9).
 *
 * A conflict is **never auto-resolved**. It stays here, with enough
 * context for a human to decide: what the operation was, why it was
 * refused, and when it was received.
 *
 * The two actions a staff member has are **retry** (the same
 * idempotency key, so it is safe) and **discard** (an explicit,
 * deliberate act — nothing is ever discarded automatically).
 */
export function ConflictList() {
  const { t } = useMessages();
  const { refresh } = useSync();
  const [conflicts, setConflicts] = useState<SyncConflictRecord[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    const all = await db().sync_conflicts.orderBy("created_at").reverse().toArray();
    setConflicts(all);
  }, []);

  useEffect(() => {
    // The load is deferred onto a microtask, so the state update lands
    // outside the effect body. The list is read from a live store, so
    // it is loaded when the screen mounts and again after every action.
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function handleRetry(operationId: string) {
    setBusy(operationId);
    try {
      await retryOperation(operationId);
      await load();
      await refresh();
    } finally {
      setBusy(null);
    }
  }

  async function handleDiscard(operationId: string) {
    setBusy(operationId);
    try {
      await discardOperation(operationId);
      await load();
      await refresh();
    } finally {
      setBusy(null);
    }
  }

  if (conflicts.length === 0) {
    return (
      <div className="rounded-lg border border-line bg-panel px-5 py-10 text-center">
        <p className="text-sm text-muted-foreground">
          {t("sync.conflicts.empty")}
        </p>
      </div>
    );
  }

  return (
    <ul className="space-y-3">
      {conflicts.map((conflict) => (
        <li
          key={conflict.operation_id}
          className="rounded-lg border border-line bg-panel p-4"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-[13px] font-semibold text-foreground">
                <AlertTriangle className="size-4 text-warning" strokeWidth={2} />
                {conflict.operation_type}
              </p>

              <p className="mt-1 text-[12.5px] text-muted-foreground">
                {t("sync.conflicts.reason")}:{" "}
                <span className="font-mono text-foreground">
                  {conflict.error_code ?? conflict.result_status}
                </span>
              </p>

              <p className="mt-1 text-[12px] text-faint">
                {t("sync.conflicts.received")}:{" "}
                {new Date(conflict.processed_at).toLocaleString()}
              </p>
            </div>

            <div className="flex shrink-0 gap-2">
              <ActionButton
                type="button"
                variant="outline"
                size="sm"
                disabled={busy === conflict.operation_id}
                onClick={() => void handleRetry(conflict.operation_id)}
              >
                <RefreshCw className="size-3.5" strokeWidth={2} />
                {t("sync.retryOperation")}
              </ActionButton>

              <ActionButton
                type="button"
                variant="secondary"
                size="sm"
                disabled={busy === conflict.operation_id}
                onClick={() => void handleDiscard(conflict.operation_id)}
              >
                <Trash2 className="size-3.5" strokeWidth={2} />
                {t("sync.discardOperation")}
              </ActionButton>
            </div>
          </div>

          <button
            type="button"
            onClick={() =>
              setExpanded((current) =>
                current === conflict.operation_id ? null : conflict.operation_id,
              )
            }
            className="mt-3 text-[12.5px] font-medium text-brand-strong underline-offset-2 hover:underline"
          >
            {t("sync.conflicts.viewPayload")}
          </button>

          {expanded === conflict.operation_id && (
            <pre className="mt-2 max-h-72 overflow-auto rounded-md bg-surface-hover p-3 font-mono text-[11.5px] leading-relaxed text-body">
              {JSON.stringify(conflict.payload, null, 2)}
            </pre>
          )}
        </li>
      ))}
    </ul>
  );
}
