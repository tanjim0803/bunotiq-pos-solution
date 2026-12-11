# BunotiQ frontend

Pharmacy point-of-sale and dispensary workspace built with Next.js 16, React 19
and Tailwind CSS 4.

## Running locally

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The frontend calls the API
on `/api/v1`. In development `next.config.ts` rewrites `/api/*` to the API on
`http://127.0.0.1:8000`, so **the backend only needs to be running** — the
browser still sees a single origin, so the session cookie stays first-party
and no CORS is involved. In production the reverse proxy owns `/api/*`
(`infra/Caddyfile`) and this rewrite is not part of the deployed path. See
`docs/installation-guide.md` §4 for the whole stack.

Other scripts:

```bash
npm run lint
npm run build
npm run start
npm run test            # vitest
npm run check:messages  # the two catalogues must carry identical keys
```

## Signing in

The sign-in screen talks to the **real** API. It posts
`POST /api/v1/auth/login` and the server answers with an opaque session token
in an `HttpOnly` cookie.

- `src/lib/api/auth.ts` — the auth client: sign in, sign out, who am I, the
  password flows.
- `src/components/auth/session-provider.tsx` — holds the signed-in staff
  member for the tree below it, and exposes `can(permission)`.
- `src/components/auth/login-form.tsx` — the sign-in form. A failure shows
  the reason and **stays** on the screen; it never opens the workspace.
- `src/components/auth/forgot-password-form.tsx` — the password reset. There
  is **no email** in this system, so the reset token is minted by a manager on
  the shop computer (`python -m app.cli issue-reset-token`) and typed in here.

**There is no self-registration.** The owner account is created by a command,
on the machine, by the person who owns it (`python -m app.cli create-owner`);
every other account is created by a manager on the **Staff** screen. An account
that anybody can create is an account that anybody can create.

> The permissions the frontend holds are a **UI aid** — they decide whether to
> draw a button. The server re-checks every request regardless, and the
> server's decision is the one that counts. Hiding a button is not access
> control.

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
- `tests/api-client.test.ts` — the API client, including the CSRF cookie name.
- `tests/login-form.test.tsx` — the sign-in screen.
- `tests/phase6-pages.test.tsx` — the goods-received and purchase pages.
- `tests/devices-page.test.tsx` — the devices screen and the one-time key.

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
- The session token is an `HttpOnly` cookie. The client never sees it, so
  there is nothing in JavaScript's reach to steal. The CSRF token **is**
  readable — it has to be, because it is echoed back in a header — and the
  server checks it against the cookie it set.
