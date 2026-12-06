/**
 * The service-worker registration and the update flow (spec §8, skill
 * step 8).
 *
 * The rule that matters most: **a service-worker update must not
 * interrupt an in-progress sale.** So the app never calls
 * `skipWaiting()` on its own. It waits until the app says no sale is in
 * progress, and then the worker swaps itself in.
 */

"use client";

/** The state the update flow tracks. */
export type UpdateState = {
  /** A new worker is waiting. */
  available: boolean;
  /** The worker is being installed. */
  installing: boolean;
  /** The app asked the worker to take over, and it did. */
  activated: boolean;
};

type Listener = (state: UpdateState) => void;

let registration: ServiceWorkerRegistration | null = null;
let waitingWorker: ServiceWorker | null = null;
let listeners: Listener[] = [];
let state: UpdateState = {
  available: false,
  installing: false,
  activated: false,
};

/**
 * Whether a sale is in progress.
 *
 * The POS screen sets this while a checkout is open. The worker update
 * waits until it is false again.
 */
let saleInProgress = false;

/** Tell the app that a sale has started or finished. */
export function setSaleInProgress(inProgress: boolean): void {
  saleInProgress = inProgress;

  if (!inProgress) {
    // The sale is over — it is now safe to let the new worker take over.
    void applyPendingUpdate();
  }
}

/** Whether a sale is in progress. */
export function isSaleInProgress(): boolean {
  return saleInProgress;
}

/** The current update state. */
export function updateState(): UpdateState {
  return state;
}

/** Subscribe to the update state. */
export function onUpdateChange(listener: Listener): () => void {
  listeners.push(listener);
  listener(state);
  return () => {
    listeners = listeners.filter((candidate) => candidate !== listener);
  };
}

function setState(next: Partial<UpdateState>): void {
  state = { ...state, ...next };
  for (const listener of listeners) listener(state);
}

/**
 * Register the service worker.
 *
 * Registration is **best-effort**: a browser that refuses it (a private
 * window, an insecure origin) still gets a working app, just without
 * the offline shell.
 */
export async function registerServiceWorker(): Promise<void> {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) {
    return;
  }

  try {
    registration = await navigator.serviceWorker.register("/sw.js", {
      scope: "/",
      updateViaCache: "none",
    });
  } catch {
    // The app works without it.
    return;
  }

  if (registration.waiting) {
    waitingWorker = registration.waiting;
    setState({ available: true });
  }

  registration.addEventListener("updatefound", () => {
    const installing = registration?.installing;
    if (!installing) return;

    setState({ installing: true, available: false });

    installing.addEventListener("statechange", () => {
      if (installing.state === "installed") {
        if (navigator.serviceWorker.controller) {
          // There is an old worker in charge and a new one is waiting.
          // It does **not** take over until the app says it may.
          waitingWorker = installing;
          setState({ installing: false, available: true });
        } else {
          // No worker was in charge — this is the first install, and it
          // may take over immediately.
          setState({ installing: false, activated: true });
        }
      }
    });
  });

  navigator.serviceWorker.addEventListener("controllerchange", () => {
    setState({ activated: true, available: false });
    waitingWorker = null;
  });
}

/**
 * Apply the waiting update.
 *
 * It is refused while a sale is in progress — the update waits.
 */
export async function applyUpdate(): Promise<boolean> {
  if (saleInProgress) return false;
  return applyPendingUpdate();
}

/** Tell the waiting worker to take over. */
async function applyPendingUpdate(): Promise<boolean> {
  if (saleInProgress) return false;

  const worker = waitingWorker ?? registration?.waiting;
  if (!worker) return false;

  worker.postMessage({ type: "SKIP_WAITING" });
  return true;
}

/**
 * Purge the service worker's caches.
 *
 * A revoked device must lose its local cache — the caches hold the same
 * data the IndexedDB stores hold.
 */
export async function purgeCaches(): Promise<void> {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) {
    return;
  }

  const registration = await navigator.serviceWorker.getRegistration();
  const worker = registration?.active;
  if (!worker) return;

  worker.postMessage({ type: "PURGE_LOCAL_DATA" });
}

/** Whether the browser believes it is online. */
export function browserOnline(): boolean {
  if (typeof navigator === "undefined") return true;
  return navigator.onLine;
}

/** Subscribe to the browser's connectivity events. */
export function onConnectivityChange(
  handler: (online: boolean) => void,
): () => void {
  if (typeof window === "undefined") return () => {};

  const online = () => handler(true);
  const offline = () => handler(false);

  window.addEventListener("online", online);
  window.addEventListener("offline", offline);

  return () => {
    window.removeEventListener("online", online);
    window.removeEventListener("offline", offline);
  };
}
