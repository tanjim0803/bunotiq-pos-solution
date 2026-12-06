# BunotiQ frontend

Pharmacy point-of-sale and dispensary workspace built with Next.js 16, React 19
and Tailwind CSS 4.

## Running locally

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The sign-in screen is a
demo: any valid email and password opens the workspace. No account backend,
payment provider or patient record store is connected.

Other scripts:

```bash
npm run lint
npm run build
npm run start
npm run test            # vitest — the offline and i18n suites
npm run check:messages  # the two catalogues must carry identical keys
```

## Offline support

The app is a **PWA** with a real offline path, not a cached page.

- `public/sw.js` — the service worker. It caches the shell and the static
  assets and **never** the API: the `/api/` prefix is excluded by an explicit
  rule, so an authenticated response is never served from a cache. It does
  **not** call `skipWaiting()` on its own — the app posts a `SKIP_WAITING`
  message only when no sale is in progress, so an update cannot interrupt a
  transaction mid-flight.
- `src/lib/db/` — the Dexie database with **17 stores**. The four offline
  stores are `pending_operations` (the outbox), `sync_conflicts`,
  `local_sales` and `app_meta`. No PHI beyond the documented minimum is
  cached offline, and no store exists that could hold it.
- `src/lib/offline/` — the outbox, the sync engine, the local sale and the
  payload hash. The invariants live here: the operation is written to
  IndexedDB **before** any network attempt, the `idempotency_key` is
  generated once and reused on every retry, the payload is **immutable**, and
  an operation is never marked synced until the server confirms it.
- `src/components/offline/` — the sync indicator, the provisional receipt,
  the conflict review screen, the update prompt and the sync provider.
- `src/lib/i18n/` — the message catalogue. Two locales, `en` and `bn`, with
  **identical key sets**; `npm run check:messages` fails the build when they
  diverge. The active locale lives in `app_meta`, so an offline device renders
  in the staff member's language with no network.

A locally created sale shows *"Pending sync — provisional receipt"* and a
**local** reference — never a server invoice number. After the sync the final
invoice number is added and **both** references are kept.

## Tests

`npm run test` runs vitest against jsdom with a faked IndexedDB. What is
faked is the **network**, never the client logic: the outbox, the
idempotency key, the payload hash and the receipt run exactly as they do in
a browser.

- `tests/offline-sync.test.ts` — the outbox invariants and the sync engine.
- `tests/offline-ui.test.tsx` — the provisional receipt and the locale.
- `tests/i18n.test.ts` — the catalogue's key sets and placeholders.

## Design notes

The interface is intentionally quiet and clinical rather than card-heavy. A few
rules keep it consistent:

- **Type** — Instrument Sans for the interface, Newsreader for page titles,
  IBM Plex Mono for codes and references.
- **Colour** — warm paper surfaces, evergreen for primary actions, and a single
  lime signal reserved for the active order panel and selected states. Semantic
  tones (`positive`, `warning`, `negative`, `info`) are used only for meaning.
- **Shape** — 4–5px control corners, hairline rules, and flat panels. Avoid
  adding new radius values or decorative shadows.
- **Motion** — only the chart draw, the period cross-fade and user-triggered
  surfaces animate. Entrance animation is limited to one page-level fade.
- **Interaction** — every link, button, select, checkbox and switch shows a
  pointer; disabled controls show `not-allowed`. All controls keep a visible
  keyboard focus ring.

The design tokens live in `src/app/globals.css`. Shared primitives are in
`src/components/ui`, `src/components/layout` and `src/components/inventory`.

## Security notes

This is a front-end demo. It deliberately does **not** implement authentication
or route protection yet. What it does include:

- No credentials, API keys or secrets in client source.
- No `dangerouslySetInnerHTML`; the small theme bootstrap lives in
  `public/theme-init.js`.
- Only the colour theme is stored in `localStorage`. The offline stores live
  in IndexedDB and hold only the documented minimum.
- The service worker never caches an `/api/` response.
- Form fields have length limits, correct `autocomplete` hints and per-field
  password visibility toggles.
- Security headers (`CSP`, `frame-ancestors`, `nosniff`, referrer and
  permissions policy) are configured in `next.config.ts`.

Before this becomes a production product, add a real server-side session,
authorisation for every dashboard route, CSRF protection, audit logging and
server-side validation. Do not put real patient or payment data into this build.