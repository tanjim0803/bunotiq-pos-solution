"use client";

/**
 * The dashboard's figures.
 *
 * The whole screen is fed by **one** request to `GET /api/v1/dashboard`.
 * Every tile, the chart and the three tables read from this one answer,
 * so they cannot disagree with each other — and a screen that shows
 * "Today's sales 4,280" from one call and "23 low-stock items" from
 * another call, taken minutes apart, is a screen whose numbers do not
 * add up to anything.
 *
 * The provider re-fetches when the operator asks it to, which is what
 * the refresh button does.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  fetchDashboard,
  type DashboardData,
} from "@/lib/api/dashboard";
import { ApiError } from "@/lib/offline/api";

type DashboardContextValue = {
  /** The figures, or `null` while the request is in flight. */
  data: DashboardData | null;

  /** Whether the request is in flight. */
  loading: boolean;

  /** The error, if the request failed. */
  error: { message: string } | null;

  /** Ask the server for the figures again. */
  refresh: () => void;
};

const DashboardContext = createContext<DashboardContextValue | null>(null);

export function DashboardProvider({ children }: { children: React.ReactNode }) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string } | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      setLoading(true);
      try {
        const result = await fetchDashboard();
        if (cancelled) return;

        setData(result);
        setError(null);
      } catch (caught) {
        if (cancelled) return;

        // A revoked device is told to purge its local cache rather than
        // left staring at an error it cannot fix.
        if (caught instanceof ApiError && caught.isRevoked) {
          setError({ message: caught.message });
        } else if (caught instanceof ApiError) {
          setError({ message: caught.message });
        } else {
          setError({
            message:
              "The dashboard could not be loaded. Check that the server is running.",
          });
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [nonce]);

  const refresh = useCallback(() => {
    setNonce((value) => value + 1);
  }, []);

  const value = useMemo<DashboardContextValue>(
    () => ({ data, loading, error, refresh }),
    [data, loading, error, refresh],
  );

  return (
    <DashboardContext.Provider value={value}>{children}</DashboardContext.Provider>
  );
}

/** The dashboard's figures, and the way to ask for them again. */
export function useDashboard(): DashboardContextValue {
  const value = useContext(DashboardContext);
  if (!value) {
    throw new Error("useDashboard must be used inside a DashboardProvider.");
  }
  return value;
}
