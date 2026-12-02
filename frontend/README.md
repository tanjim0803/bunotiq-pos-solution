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
```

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
- Only the colour theme is stored in `localStorage`.
- Form fields have length limits, correct `autocomplete` hints and per-field
  password visibility toggles.
- Security headers (`CSP`, `frame-ancestors`, `nosniff`, referrer and
  permissions policy) are configured in `next.config.ts`.

Before this becomes a production product, add a real server-side session,
authorisation for every dashboard route, CSRF protection, audit logging and
server-side validation. Do not put real patient or payment data into this build.