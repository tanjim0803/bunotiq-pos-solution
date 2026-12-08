"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { clearLocalData } from "@/lib/db";
import { getLastSyncAt } from "@/lib/db/meta";
import { counts, type SyncCounts } from "@/lib/offline/outbox";
import { runSync, type SyncReport } from "@/lib/offline/sync-engine";
import { purgeCaches } from "@/lib/offline/service-worker";

/**
 * The sync state, shared by the header indicator, the conflict screen
 * and the provisional receipt.
 *
 * Sync runs on app open and on return to the foreground — **not**
 * exclusively on Background Sync, whose support varies by browser and OS
 * (spec §8, skill step 9).
 */

/** The states the header indicator shows. */
export type SyncStatus =
  | "idle"
  | "syncing"
  | "pending"
  | "failed"
  | "conflict"
  | "offline";

export type SyncContextValue = {
  status: SyncStatus;
  counts: SyncCounts;
  /** When the last successful sync finished, or null. */
  lastSyncAt: string | null;
  /** Whether the browser believes it is online. */
  online: boolean;
  /** Whether a sync is running right now. */
  syncing: boolean;
  /** Run a sync now — the "Sync now" action. */
  syncNow: () => Promise<SyncReport | null>;
  /** Wipe every local store and cache. */
  clearData: () => Promise<void>;
  /** Re-read the counts, after an outbox change. */
  refresh: () => Promise<void>;
};

const SyncContext = createContext<SyncContextValue | null>(null);

const EMPTY_COUNTS: SyncCounts = {
  pending: 0,
  failed: 0,
  conflicted: 0,
  synced: 0,
};

export function SyncProvider({ children }: { children: React.ReactNode }) {
  const [counts_, setCounts] = useState<SyncCounts>(EMPTY_COUNTS);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);
  const [online, setOnline] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const running = useRef(false);
  // Whether the provider is still mounted. A sync that is in flight when
  // the provider unmounts must not set state afterwards — the state
  // update would land on a torn-down tree.
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const refresh = useCallback(async () => {
    try {
      const next = await counts();
      const last = await getLastSyncAt();
      if (!mounted.current) return;
      setCounts(next);
      setLastSyncAt(last);
    } catch {
      // The local store is unavailable — the counts stay at zero.
    }
  }, []);

  const syncNow = useCallback(async (): Promise<SyncReport | null> => {
    // One sync at a time. A second click while a sync is running is
    // ignored rather than queued.
    if (running.current) return null;

    running.current = true;
    if (mounted.current) setSyncing(true);

    try {
      const report = await runSync();

      if (report.revoked) {
        // The device is no longer trusted. Its local cache holds data the
        // server no longer trusts it with, so both the IndexedDB stores
        // and the service worker's caches go.
        await clearLocalData();
        await purgeCaches();
      }

      await refresh();
      return report;
    } catch {
      await refresh();
      return null;
    } finally {
      running.current = false;
      if (mounted.current) setSyncing(false);
    }
  }, [refresh]);

  // The counts and the last-sync time on mount.
  useEffect(() => {
    // Deferred onto a microtask, so the state update lands outside the
    // effect body.
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);

  // Connectivity.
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

  // Sync on app open, and again when the app comes back to the
  // foreground. A foreground sync is the path that always works —
  // Background Sync is not available everywhere.
  useEffect(() => {
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        void syncNow();
      }
    };

    const timer = window.setTimeout(() => void syncNow(), 0);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [syncNow]);

  const status = useMemo<SyncStatus>(() => {
    if (syncing) return "syncing";
    if (!online) return "offline";
    if (counts_.conflicted > 0) return "conflict";
    if (counts_.failed > 0) return "failed";
    if (counts_.pending > 0) return "pending";
    return "idle";
  }, [syncing, online, counts_]);

  const value = useMemo<SyncContextValue>(
    () => ({
      status,
      counts: counts_,
      lastSyncAt,
      online,
      syncing,
      syncNow,
      clearData: async () => {
        await clearLocalData();
        await purgeCaches();
        await refresh();
      },
      refresh,
    }),
    [status, counts_, lastSyncAt, online, syncing, syncNow, refresh],
  );

  return <SyncContext.Provider value={value}>{children}</SyncContext.Provider>;
}

/** The sync state. */
export function useSync(): SyncContextValue {
  const context = useContext(SyncContext);
  if (!context) {
    throw new Error("useSync must be used inside a SyncProvider.");
  }
  return context;
}
