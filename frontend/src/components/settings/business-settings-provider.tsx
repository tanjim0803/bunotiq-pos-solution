"use client";

/**
 * The business settings.
 *
 * The shop's name, its currency, its invoice format, its receipt
 * footer and its terms — read **once** and shared. The till, the
 * printer and the dashboard all need them, and they must all be
 * talking about the same shop.
 *
 * The settings are fetched on demand rather than at sign-in: the
 * sign-in screen does not need them, and the endpoint needs
 * `settings.general_settings`, which not every role holds.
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
  fetchBusinessSettings,
  saveBusinessSettings,
  type BusinessSettings,
  type BusinessSettingsUpdate,
} from "@/lib/api/settings";

type BusinessSettingsContextValue = {
  /** The settings, or `null` while they are being read. */
  settings: BusinessSettings | null;

  /** Whether the request is in flight. */
  loading: boolean;

  /** The error, if the request failed. */
  error: { message: string } | null;

  /** Change the settings. */
  save: (changes: BusinessSettingsUpdate) => Promise<void>;

  /** Read the settings again. */
  refresh: () => void;
};

const BusinessSettingsContext = createContext<BusinessSettingsContextValue | null>(
  null,
);

export function BusinessSettingsProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [settings, setSettings] = useState<BusinessSettings | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string } | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      setLoading(true);
      try {
        const result = await fetchBusinessSettings();
        if (cancelled) return;

        setSettings(result);
        setError(null);
      } catch (caught) {
        if (cancelled) return;

        setError({
          message:
            caught instanceof Error
              ? caught.message
              : "The business settings could not be loaded.",
        });
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [nonce]);

  const save = useCallback(async (changes: BusinessSettingsUpdate) => {
    const result = await saveBusinessSettings(changes);
    setSettings(result);
  }, []);

  const refresh = useCallback(() => {
    setNonce((value) => value + 1);
  }, []);

  const value = useMemo<BusinessSettingsContextValue>(
    () => ({ settings, loading, error, save, refresh }),
    [settings, loading, error, save, refresh],
  );

  return (
    <BusinessSettingsContext.Provider value={value}>
      {children}
    </BusinessSettingsContext.Provider>
  );
}

/** The shop's business settings. */
export function useBusinessSettings(): BusinessSettingsContextValue {
  const value = useContext(BusinessSettingsContext);
  if (!value) {
    throw new Error(
      "useBusinessSettings must be used inside a BusinessSettingsProvider.",
    );
  }
  return value;
}
