/*
 * The service worker (spec §8, skill step 8).
 *
 * What it does:
 *
 * 1. Caches the **app shell** and the static assets, so the installed
 *    app opens when the network is unavailable.
 * 2. **Never** caches an authenticated API response indiscriminately, and
 *    never treats a cached response as proof that a write succeeded.
 * 3. Tells the app about connectivity and about an available update.
 * 4. Never replaces itself silently during a sale — the update waits for
 *    the app to say the sale is finished.
 * 5. Precaches the `en` and `bn` message bundles, so an offline device
 *    still renders in the staff member's language.
 *
 * The app shell is deliberately small. A Next.js build produces hashed
 * asset names, so the shell is the set of routes the app needs to boot
 * plus whatever the browser has already cached; the precache list is
 * filled in at build time by `scripts/build-sw.mjs`.
 */

const VERSION = "v1";
const SHELL_CACHE = `bunotiq-shell-${VERSION}`;
const ASSET_CACHE = `bunotiq-assets-${VERSION}`;
const MESSAGE_CACHE = `bunotiq-messages-${VERSION}`;

const SHELL_URLS = [
  "/",
  "/offline",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
];

/** The message bundles, precached so an offline device can render. */
const MESSAGE_URLS = ["/messages/en.json", "/messages/bn.json"];

/** The API paths that must **never** be cached. */
const API_PREFIX = "/api/";

/* --- install ---------------------------------------------------------------- */

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const shell = await caches.open(SHELL_CACHE);
      await shell.addAll(SHELL_URLS).catch(() => {
        // A shell URL that 404s must not fail the whole install — the
        // app still opens, and the missing route is fetched on demand.
      });

      const messages = await caches.open(MESSAGE_CACHE);
      await messages.addAll(MESSAGE_URLS).catch(() => {});

      // `skipWaiting` is **not** called here. The app asks for the
      // update when it is safe — see the "update" message below.
    })(),
  );
});

/* --- activate --------------------------------------------------------------- */

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keep = new Set([SHELL_CACHE, ASSET_CACHE, MESSAGE_CACHE]);
      const names = await caches.keys();
      await Promise.all(
        names.filter((name) => !keep.has(name)).map((name) => caches.delete(name)),
      );
      await self.clients.claim();
    })(),
  );
});

/* --- fetch ------------------------------------------------------------------ */

self.addEventListener("fetch", (event) => {
  const request = event.request;

  if (request.method !== "GET") {
    // A write is **never** served from a cache. A cached response must
    // never be mistaken for proof that a write succeeded.
    return;
  }

  const url = new URL(request.url);

  if (url.origin !== self.location.origin) {
    return;
  }

  if (url.pathname.startsWith(API_PREFIX)) {
    // Authenticated API responses are **not** cached. A cached sale list
    // would show stale totals, and a cached prescription would put
    // clinical data on the device (F-110).
    return;
  }

  if (url.pathname.startsWith("/messages/")) {
    event.respondWith(cacheFirst(request, MESSAGE_CACHE));
    return;
  }

  if (url.pathname.startsWith("/_next/static/") || url.pathname.startsWith("/icons/")) {
    event.respondWith(staleWhileRevalidate(request, ASSET_CACHE));
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(navigationHandler(request));
    return;
  }

  event.respondWith(staleWhileRevalidate(request, ASSET_CACHE));
});

/**
 * A navigation: the shell from the cache, the network when it answers.
 *
 * A navigation to an API path is never answered from the cache.
 */
async function navigationHandler(request) {
  try {
    const response = await fetch(request);
    const cache = await caches.open(SHELL_CACHE);
    cache.put("/offline", response.clone()).catch(() => {});
    return response;
  } catch {
    const cached = await caches.match(request, { cacheName: SHELL_CACHE });
    if (cached) return cached;

    const offline = await caches.match("/offline", { cacheName: SHELL_CACHE });
    if (offline) return offline;

    return new Response("Offline", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  }
}

/** The cache first, the network in the background. */
async function cacheFirst(request, cacheName) {
  const cached = await caches.match(request);
  if (cached) return cached;

  const response = await fetch(request);
  const cache = await caches.open(cacheName);
  cache.put(request, response.clone()).catch(() => {});
  return response;
}

/** The cache first, but refreshed in the background. */
async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);

  const network = fetch(request)
    .then((response) => {
      if (response.ok) cache.put(request, response.clone()).catch(() => {});
      return response;
    })
    .catch(() => cached);

  return cached || network;
}

/* --- messages --------------------------------------------------------------- */

self.addEventListener("message", (event) => {
  const data = event.data || {};

  switch (data.type) {
    case "SKIP_WAITING":
      // The app has said the sale is finished. It is now safe to swap
      // the worker in.
      self.skipWaiting();
      return;

    case "PURGE_LOCAL_DATA":
      // The device was revoked. Its local cache holds data the server no
      // longer trusts it with, so every cache goes.
      event.waitUntil(purge());
      return;

    case "GET_VERSION":
      event.source?.postMessage({ type: "VERSION", version: VERSION });
      return;

    default:
      return;
  }
});

/** Every cache, emptied. */
async function purge() {
  const names = await caches.keys();
  await Promise.all(names.map((name) => caches.delete(name)));
}

/* --- connectivity ----------------------------------------------------------- */

self.addEventListener("online", () => {
  broadcast({ type: "ONLINE" });
});

self.addEventListener("offline", () => {
  broadcast({ type: "OFFLINE" });
});

/** Tell every client something. */
function broadcast(message) {
  self.clients.matchAll({ type: "window" }).then((clients) => {
    for (const client of clients) client.postMessage(message);
  });
}

/* --- the update ------------------------------------------------------------- */

self.addEventListener("updatefound", () => {
  broadcast({ type: "UPDATE_AVAILABLE" });
});
