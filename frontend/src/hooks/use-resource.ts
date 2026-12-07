"use client";

/**
 * The data-fetching hook.
 *
 * A small `useEffect` + `useState` pair — **not** TanStack Query, which
 * is not a dependency and would be a large surface for what the pages
 * need. A page fetches a list, renders it, and shows an error when the
 * request fails.
 *
 * The hook keeps the three states a screen needs, and nothing more:
 * the data, whether it is loading, and the error. It deliberately does
 * **not** cache, retry or deduplicate: the server is the authority, and
 * a pharmacy till wants what is true now.
 */

import { useCallback, useEffect, useEffectEvent, useState } from "react";
import { ApiError } from "@/lib/offline/api";

/** The state a fetched resource is in. */
export type Resource<T> = {
  data: T | null;
  loading: boolean;
  error: ApiError | null;
  /** Re-run the fetch. */
  reload: () => void;
};

/**
 * Fetch `loader` when the component mounts and whenever `deps` change.
 *
 * A request that resolves after the component unmounted is discarded —
 * setting state on an unmounted component is a React warning and, in
 * StrictMode's double-invoke, a way to show a stale result.
 */
export function useResource<T>(
  loader: () => Promise<T>,
  deps: unknown[] = [],
): Resource<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);

  /**
   * The loader, as an **effect event**.
   *
   * The loader is usually an inline arrow, so it changes identity on
   * every render. An effect event reads the latest one without making
   * it a dependency — so the effect below re-runs when `deps` change
   * and not on every render.
   */
  const load = useEffectEvent(loader);

  const [tick, setTick] = useState(0);

  /**
   * Re-run the fetch.
   *
   * The loading flag is set here, in an **event handler**, not in the
   * effect — the effect only settles the outcome. A reload therefore
   * shows the spinner immediately, and the previous data stays on
   * screen until the new data arrives.
   */
  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    setTick((value) => value + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;

    // The request is already in flight by the time this effect runs,
    // so the fetch happens **outside** the effect body: the effect
    // subscribes to it, it does not start it. Setting the loading flag
    // here would be a cascading render for nothing.
    const request = load().then(
      (result) => ({ ok: true as const, result }),
      (caught: unknown) => ({ ok: false as const, caught }),
    );

    void request.then((outcome) => {
      if (cancelled) return;
      if (outcome.ok) {
        setData(outcome.result);
        setError(null);
      } else {
        setError(
          outcome.caught instanceof ApiError
            ? outcome.caught
            : new ApiError(0, "unknown", "The request failed."),
        );
      }
      setLoading(false);
    });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  return { data, loading, error, reload };
}

/**
 * Fetch a list, with a **stale-while-revalidate** shape.
 *
 * The list a page shows while the next fetch is in flight is the list
 * that is already on screen, so a search or a page change does not blank
 * the table. This is why the hook keeps the previous `data` until the new
 * one arrives.
 */
export function useList<T>(
  loader: () => Promise<T>,
  deps: unknown[] = [],
): Resource<T> {
  return useResource(loader, deps);
}

/**
 * Fetch **one** resource.
 *
 * The single-resource endpoints answer with a `DataResponse` wrapper —
 * `{ "data": … }` — and a page wants the thing inside it. This hook
 * unwraps the wrapper so a page does not have to remember to.
 */
export function useDetail<T>(
  loader: () => Promise<{ data: T }>,
  deps: unknown[] = [],
): Resource<T> {
  return useResource(
    async () => (await loader()).data,
    deps,
  );
}

/**
 * Run an action — a save, a post, an approve — and surface its failure.
 *
 * The action returns `null` on success and the error on failure, so a
 * caller writes `const error = await run(() => api.save(...))` and then
 * either closes its modal or shows the message.
 */
export function useAction(): {
  busy: boolean;
  error: ApiError | null;
  clearError: () => void;
  run: <T>(action: () => Promise<T>) => Promise<ApiError | null>;
  /**
   * Run an action and **return its result**.
   *
   * The sibling of `run`, for the actions whose response carries
   * something the caller needs — the registration response carries the
   * device key, and it is the only time that key is available.
   *
   * On failure the result is `null` and the error is set, exactly as
   * `run` does.
   */
  runForResult: <T>(action: () => Promise<T>) => Promise<T | null>;
} {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const clearError = useCallback(() => setError(null), []);

  const run = useCallback(async <T,>(action: () => Promise<T>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      return null;
    } catch (caught) {
      const failure =
        caught instanceof ApiError
          ? caught
          : new ApiError(0, "unknown", "The request failed.");
      setError(failure);
      return failure;
    } finally {
      setBusy(false);
    }
  }, []);

  const runForResult = useCallback(async <T,>(action: () => Promise<T>) => {
    setBusy(true);
    setError(null);
    try {
      return await action();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught
          : new ApiError(0, "unknown", "The request failed."),
      );
      return null;
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, error, clearError, run, runForResult };
}
