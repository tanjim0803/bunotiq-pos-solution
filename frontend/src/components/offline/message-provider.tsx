"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  DEFAULT_LOCALE,
  translate,
  type Locale,
} from "@/lib/i18n";
import { getLocale, setLocale as persistLocale } from "@/lib/db/meta";

/**
 * The message catalogue, in React.
 *
 * The locale lives in `app_meta`, so an offline device renders in the
 * staff member's language with no network and no server round-trip.
 */

type MessageContextValue = {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  /** The message for `key`, with `values` substituted into `{name}` slots. */
  t: (key: string, values?: Record<string, string | number>) => string;
};

const MessageContext = createContext<MessageContextValue | null>(null);

export function MessageProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(DEFAULT_LOCALE);

  // The locale is read from the local store on mount. It is read
  // **after** the first paint, because IndexedDB does not exist during
  // server rendering.
  useEffect(() => {
    let cancelled = false;

    void (async () => {
      try {
        const stored = await getLocale();
        if (!cancelled) setLocaleState(stored);
      } catch {
        // The local store is unavailable — the default locale stands.
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    void persistLocale(next).catch(() => {});
  }, []);

  const t = useCallback(
    (key: string, values?: Record<string, string | number>) =>
      translate(locale, key, values),
    [locale],
  );

  const value = useMemo(
    () => ({ locale, setLocale, t }),
    [locale, setLocale, t],
  );

  return (
    <MessageContext.Provider value={value}>{children}</MessageContext.Provider>
  );
}

/** The message catalogue. */
export function useMessages(): MessageContextValue {
  const context = useContext(MessageContext);
  if (!context) {
    throw new Error("useMessages must be used inside a MessageProvider.");
  }
  return context;
}
