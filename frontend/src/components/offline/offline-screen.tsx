"use client";

import { useEffect, useState } from "react";
import { WifiOff } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { ActionButton } from "@/components/ui/action-button";

/**
 * The screen the service worker shows when the network is unreachable.
 *
 * It says what happened and what to do — it does not pretend the app is
 * working.
 */
export function OfflineScreen() {
  const { t } = useMessages();
  const [online, setOnline] = useState(true);

  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  return (
    <main className="flex min-h-dvh items-center justify-center bg-background px-6">
      <div className="w-full max-w-md text-center">
        <div className="mx-auto grid size-14 place-items-center rounded-full bg-surface-hover text-muted-foreground">
          <WifiOff className="size-6" strokeWidth={1.7} />
        </div>

        <h1 className="mt-5 text-lg font-semibold text-foreground">
          {t("network.offline")}
        </h1>

        <p className="mt-2 text-sm text-muted-foreground">
          {t("sync.offlineBanner")}
        </p>

        <ActionButton
          type="button"
          className="mt-6"
          variant="outline"
          onClick={() => window.location.reload()}
        >
          {t("common.retry")}
        </ActionButton>

        {online && (
          <p className="mt-4 text-xs text-faint">
            {t("network.restored")}
          </p>
        )}
      </div>
    </main>
  );
}
