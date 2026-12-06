"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { ActionButton } from "@/components/ui/action-button";
import {
  applyUpdate,
  isSaleInProgress,
  onUpdateChange,
  type UpdateState,
} from "@/lib/offline/service-worker";

/**
 * The update prompt (spec §8, skill step 8).
 *
 * The update flow is **explicit** — the app prompts and the user
 * accepts. It never replaces the worker silently, and it never
 * interrupts an in-progress sale: while a sale is open, the prompt says
 * the update will wait.
 */
export function UpdatePrompt() {
  const { t } = useMessages();
  const [state, setState] = useState<UpdateState>({
    available: false,
    installing: false,
    activated: false,
  });
  const [waiting, setWaiting] = useState(false);

  useEffect(() => onUpdateChange(setState), []);

  // While a sale is in progress the prompt says so, and the update waits.
  useEffect(() => {
    if (!state.available) return;

    const timer = window.setInterval(() => {
      setWaiting(isSaleInProgress());
    }, 500);

    return () => window.clearInterval(timer);
  }, [state.available]);

  if (!state.available) return null;

  return (
    <div className="fixed inset-x-0 bottom-0 z-50 flex justify-center p-4">
      <div className="w-full max-w-md rounded-lg border border-line bg-panel-raised p-4 shadow-lg">
        <p className="text-[13px] font-semibold text-foreground">
          {t("sync.update.title")}
        </p>
        <p className="mt-1 text-[12.5px] text-muted-foreground">
          {waiting ? t("sync.update.pending") : t("sync.update.body")}
        </p>

        <div className="mt-3 flex gap-2">
          <ActionButton
            type="button"
            variant="primary"
            size="sm"
            disabled={waiting}
            onClick={async () => {
              const applied = await applyUpdate();
              if (applied) window.location.reload();
            }}
          >
            <Download className="size-3.5" strokeWidth={2} />
            {t("sync.update.apply")}
          </ActionButton>

          <ActionButton
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => setState((current) => ({ ...current, available: false }))}
          >
            {t("sync.update.later")}
          </ActionButton>
        </div>
      </div>
    </div>
  );
}
