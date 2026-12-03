# TODO

BunotiQ Pharmacy POS — engineering task list. Derived from the actual
repository state as of commit `13976eb` ("refactor entire website design").

**Legend:** `[ ]` pending · `[x]` done · `[~]` in progress

**Current repo state (verified by inspection, not assumption):**

- `frontend/` — Next.js 16.4.6 App Router + React 19.3.0 + Tailwind 4.3.3.
- **60 route files** under `frontend/src/app/` — 55 under `(dashboard)` (one of
  which is a `[...slug]` "Coming soon" stub, so 59 real pages), 3 under
  `(auth)`, 2 legal pages.
- All data is **hardcoded inline** in each page file. **Zero** occurrences of
  `fetch(` / `axios` / `useQuery` / `useSWR` anywhere in `src/`.
- No backend, no database, no auth, no API layer, no test runner, no CI, no
  `.github/`.
- No TanStack Query, no Redux, no Dexie/IndexedDB, no service worker,
  no manifest, no `loading.tsx`/`error.tsx`/`not-found.tsx`.
- **254 page-local `type` aliases across 138 files** (116 of them in 43 files
  under `src/app/`) — no shared `src/types/` module.
- **No i18n.** `app/layout.tsx:51` hardcodes `lang="en"`; `lib/format.ts`
  hardcodes `"en-US"`/`USD`; Settings → General lists 5 languages
  (English, Bengali, Spanish, French, Arabic) with no behaviour behind it. The
  requirement is **exactly two languages: English (default) and Bangla**.
- The three Google fonts (Instrument Sans, Newsreader, IBM Plex Mono) are all
  `subsets: ["latin"]` — there is **no Bangla-capable font** in the project.
- `.agents/skills/` holds four **enforceable** project skills (see
  `## Project Skills` below) plus `frontend-design` in `frontend/.agents/`.

> **⚠️ The source document is missing.** Previous revisions of this file cited
> `bunotiq-pharmacy-pos-technical-draft.md` and its §3.2, §3.4, §5.6, §9.2,
> §10.1, §13.3, §16, §20, §22. **That file does not exist in this repository**
> — not in the working tree, not in git history. All section references have
> been removed and the underlying content re-derived from the code and the
> project skills. The product spec still has to be written from scratch —
> see the Phase 0 item **"Write `docs/` architecture set"**.

**How to use this file:** each section maps to a phase of work. Before
starting a task, check `AGENTS.md` §10 for the relevant skill — the skills
contain the hard rules and pass/fail criteria that the items below summarise.

> **📋 Work in sprint order.** This file lists *what* to build.
> [`PLAN.md`](./PLAN.md) lists *when* — the 12 sprints, their dependencies,
> their exit criteria, and the risk register. Start there, not here.

---

## Planning Deliverables (HTML)

> Three self-contained HTML documents that must exist before the schema and
> backend work starts. They are the shared reference for scoping, and they
> make the hard parts reviewable by people who do not read code. No build
> step — plain HTML + inline CSS, openable directly in a browser.
>
> **Order matters:** user stories → ERD → data flow. The workflow drives the
> schema; the schema drives the runtime flow. Writing the ERD first would
> mean designing tables for features nobody asked for.

- [ ] **`Todo/user-stories.html`** — personas, epics, and user stories with
      acceptance criteria, mapped to the 5 roles and 41 permissions that
      already exist in `src/components/staff/permission-data.ts`.
      - [ ] Personas for the 5 roles in `permission-data.ts`:
            Administrator, Pharmacist, Cashier, Inventory Clerk, Manager —
            plus the pharmacy **Owner** (the human behind "Administrator").
      - [ ] Epics: POS sale (online), POS sale (offline), sales returns,
            prescription intake, dispensing, goods receiving, expiry
            management, stock adjustment/transfer, cash register, customer
            credit, catalogue management, reporting, staff & roles,
            settings, language (EN/BN).
      - [ ] Each story: **As a ⟨role⟩, I want ⟨capability⟩, so that
            ⟨outcome⟩** + priority (Must/Should/Could) + the **permission
            code it requires** + acceptance criteria (happy path, edge
            cases, error states).
      - [ ] Cover the edge cases explicitly, because these are where the
            money and stock bugs live: expired batch sold by mistake, price
            tampered in the browser, retry after a dropped connection,
            partial payment, sale that needs reversing, prescription for a
            patient the cashier must not be able to read.
      - [ ] Flag the **missing permission groups** — there is currently no
            `prescriptions.*` or `dispensing.*` group in
            `permission-data.ts`, so the stories for those epics cannot be
            permission-mapped until the permission set is extended.
      - [ ] **Purpose:** the acceptance criteria here become the source of
            truth for "is this feature done" — and they are written
            *before* the schema, so the schema serves the workflow rather
            than the other way round.
- [ ] **`Todo/database-erd.html`** — the full relational ERD for the
      PostgreSQL schema.
      - [ ] Cover all 10 schema groups: core, access control, catalogue,
            inventory, purchasing, sales, customers, prescriptions, finance,
            platform (devices/sync/audit).
      - [ ] Show PK/FK, cardinality, unique constraints, and mark
            **append-only** tables.
      - [ ] Encode the integrity rules the code depends on: `NUMERIC` money,
            no-negative-stock enforcement, `stock_movements` as an
            append-only ledger, `stock_levels` unique on
            `(batch_id, location_id)`, UUID PKs for offline-syncable
            records, `timestamptz` + UTC storage, business dates in
            `Asia/Dhaka`, and immutability snapshot columns on transaction
            lines (medicine name, batch, expiry, unit cost, tax rate,
            discount).
      - [ ] Resolve the Phase 0 decisions **in the schema** — branch model,
            offline stock policy, customer credit, discount rules — rather
            than leaving them as prose.
      - [ ] Reconcile against the model list in the Backend Todo List; the
            two must not drift.
- [ ] **`Todo/data-flow-diagram.html`** — the runtime data flow.
      - [ ] **Online path:** UI → TanStack Query → HTTP client → API route →
            service layer → PostgreSQL.
      - [ ] **Offline path:** UI → IndexedDB outbox → sync engine → push/pull
            API → server dedup → ack or conflict.
      - [ ] **Atomic checkout transaction:** sale + items + payments + stock
            movements + stock levels + customer ledger + cash movement +
            audit event — one commit, or none.
      - [ ] **Sync protocol:** client UUID, idempotency key, payload hash,
            the ack/conflict states, and provisional → final invoice
            numbering.
      - [ ] Make the three failure modes that matter visible on one page:
            **overselling**, **duplicate sale/payment**, **partial
            transaction** — they are the reason the offline rules are
            strict.
      - [ ] Show where the **server is the authority on money** and where the
            client is explicitly not trusted.
      - [ ] **Purpose:** make the runtime behaviour reviewable without
            reading the implementation.
- [ ] **Cross-check all three against each other and against `AGENTS.md`** —
      every user story's permission must exist in the ERD's access-control
      tables, and every table in the ERD must appear in the data-flow
      diagram's write paths.
- [ ] Commit all three to git and keep them updated as the schema, roles, or
      sync protocol change.

---

## Project Skills

Skills live in `.agents/skills/`. Each is a **checklist with success
criteria**, not advice. A task is not done until its skill's criteria pass.

- [x] `security-review` — `.agents/skills/security-review/SKILL.md`
      9 step-groups: scope → auth/session → RBAC → PHI exposure →
      money & stock integrity → injection/XSS/CSRF → offline idempotency →
      deps & secrets → verify & report. Severity-rated
      (Critical/High/Medium/Low). **Critical and High findings block
      completion.** Verdict must be stated explicitly as PASS or FAIL.
- [x] `pos-checkout` — `.agents/skills/pos-checkout/SKILL.md`
      9 steps: read impl → model sale domain → cart state → cart validation
      API → payment capture → **atomic checkout transaction** → receipt →
      client states → verify. Covers FEFO, batch expiry, per-medicine unit
      conversion, cost snapshots, server-authoritative pricing, idempotency
      keys, rollback/concurrency/idempotency tests.
- [x] `offline-sync` — `.agents/skills/offline-sync/SKILL.md`
      10 steps: read impl → **device trust first** → IndexedDB schema →
      outbox format → push/pull protocol → stock-conflict policy →
      provisional receipts → service worker → sync triggers → verify.
      Invariants: exactly-once, immutable intent, no silent loss.
- [x] `i18n-bangla` — `.agents/skills/i18n-bangla/SKILL.md`
      12 steps: read setup → catalogue structure → switcher & persistence →
      string extraction → locale formatting → **Bangla typography/layout** →
      API code-not-prose → plurals/ICU → translation workflow → offline →
      automated checks → verify.

### Skill upkeep

- [ ] Run `security-review` on the backend once it exists, and re-run it
      after every phase that touches money, stock, auth, or PHI.
- [ ] Add a skill for **purchasing & stock receiving** when Phase 6 starts
      (goods receipts → batch creation is a distinct high-risk flow).
- [ ] Add a skill for **reports & data accuracy** when Phase 7 starts
      (report definitions must be stable before implementation).
- [ ] Keep skills and `AGENTS.md` in sync when conventions change.
- [ ] Consider a `prescription-dispensing` skill when Phase 6 starts —
      clinical notes, attachments, and dispensing permissions are a distinct
      risk surface.

---

## Phase 0 — Product & schema decisions (BLOCKS implementation)

> These are the open questions the codebase cannot answer for us. Each one
> that stays open becomes a guess somewhere downstream — surface it, don't
> invent it.
>
> **This is Sprint 0** in [`PLAN.md`](./PLAN.md) — a hard gate. Nothing in
> Sprint 1+ should begin until it closes, because these decisions get baked
> into every migration afterwards.

### Architecture & infrastructure

- [ ] **Write the `docs/` architecture set from scratch** — the source draft
      does not exist:
  - [ ] `docs/architecture.md` — module layout, request lifecycle, boundaries
  - [ ] `docs/database-design.md` — ERD, data dictionary, enum/constraint
        conventions, index rationale
  - [ ] `docs/api-contracts.md` — endpoint contracts, error-code registry,
        pagination/filter/sort conventions
  - [ ] `docs/offline-sync.md` — device trust, outbox format, sync protocol,
        conflict policy
  - [ ] `docs/product-spec.md` — product scope, roles, business rules, the
        10 acceptance scenarios that §13.3 of the old draft used to hold
- [ ] **Write the three visual deliverables as HTML files** — see
      **Planning Deliverables (HTML)** above for the full breakdown, the
      required contents of each file, and why the user stories must be
      written before the ERD.
- [ ] After all three exist, cross-check them against each other and against
      `AGENTS.md`: every user story's permission must exist in the ERD's
      access-control tables, and every table in the ERD must appear in the
      data-flow diagram's write paths.
- [ ] Keep the three HTML files under version control and update them when
      the schema, roles, or sync protocol change — they are living
      documents, not one-time artifacts.
- [ ] Confirm deployment model: local shop server, no cloud dependency for
      daily use?
- [ ] Confirm single location vs. multiple branches.
- [ ] Confirm number of offline-capable devices (one POS computer vs. several
      registered desktops/tablets/phones).
- [ ] Confirm offline stock policy: per-device reserved allowance vs.
      pending-sale-with-manager-resolution.
- [ ] Confirm remote-access requirement (owner from outside pharmacy → VPN).
- [ ] Confirm uptime/availability story: what happens if the shop server dies
      mid-sale? Document the failure mode and the manual procedure.
- [ ] Define the timezone/business-date boundary — a sale at 00:30 belongs to
      which business day?
- [ ] Confirm data retention policy — how long prescriptions, attachments,
      and audit logs are kept. Required before production.

### Money, tax & discounts

- [ ] Confirm currency `BDT` and tax rules with the pilot
      pharmacy/accountant.
- [ ] Confirm customer credit (buy-now-pay-later) — yes/no.
- [ ] Confirm discount rules: automatic group discount, manual, or
      manager-approved?
- [ ] Confirm printing approach: browser print acceptable for v1, or silent
      thermal printing mandatory?

### Catalogue & dispensing

- [ ] Confirm medicine catalogue data source: manual entry, spreadsheet import,
      or external supplier.
- [ ] Confirm prescription access roles (who sees patient details, clinical
      notes, attachments).
- [ ] Confirm scope: services (delivery/health check), refills, controlled
      medicines.
- [ ] Confirm barcode reality — the plan assumes barcodes exist on products;
      many Bangladesh medicines may not have EAN-13. How does the pharmacy
      label its own stock (stickers? printed labels?).
- [ ] Confirm medicine catalogue data-entry volume — manual entry for a
      realistic catalogue is a huge operational burden. Needs a CSV/Excel
      import path with validation and a dry-run preview.

### Language (i18n) decisions

- [ ] Confirm locale codes: `en` and `bn` (BCP-47) — not `en-US`/`bn-BD`.
- [ ] Confirm Bangla display name in the language switcher:
      **"বাংলা"** (native) or "Bangla" / "Bengali" (English label)?
      Recommend native script for both: "English" + "বাংলা".
- [ ] Confirm script rendering: Bangla is LTR (like English) — `dir` stays
      `"ltr"` for both; no RTL work needed.
- [ ] Confirm font: ship a Bangla-capable webfont (Noto Sans Bengali /
      Hind Siliguri) — **there is no Bangla-capable font today**; all three
      current fonts are `subsets: ["latin"]`. Self-host it; don't rely on a
      CDN.
- [ ] Confirm scope of translation: UI chrome only, or also **printed
      receipts/invoices**? A Bangla receipt is usually expected at a
      Bangladeshi pharmacy.
- [ ] Confirm whether **user-entered data** (medicine names, customer names,
      prescription clinical notes, addresses) gets translated. Recommend **No**
      — user data is stored and displayed verbatim; only system labels,
      buttons, statuses, and report headers are translated.
- [ ] Confirm medicine names stay in English/Latin even in Bangla mode
      (recommended — matches Bangladeshi pharmacy practice).

### Prototype cleanup (do this before the backend lands)

- [ ] **Settings → General defaults are wrong for the target market** —
      `settings/page.tsx:10–24` defaults to `et` (Eastern Time) timezone,
      `usd` currency, and `:50–58` hardcodes a New York address
      (`+1-555-0100`, `123 Health Street`, `New York, NY 10001`). Replace
      with `Asia/Dhaka`, `BDT`, and a neutral/Bangladesh-shaped placeholder.
- [ ] Reduce the Settings language dropdown from 5 fake options to exactly
      `en` + `bn`.
- [ ] Reconcile the frontend's 41 permissions against real backend use
      cases; remove unused ones; **add the missing `prescriptions.*` and
      `dispensing.*` groups** — there is currently no prescription permission
      at all, so the `prescriptions.clinical_notes.view` rule in `AGENTS.md`
      §8 has nothing to enforce.
- [ ] `inventory.deleteMedicine` and `sales.editSales` are granted to **no
      role** in `rolePermissionDefaults` — decide whether they exist.
- [ ] `nav-data.ts` carries **no permission keys**, so nav cannot be filtered
      by role. Add the linkage once the backend permission codes exist.
- [ ] Audit the frontend for other hardcoded US/Bangladesh mismatches
      (currency, timezone, address, phone format, date formats) once the
      `docs/` spec exists.

---

## Language / i18n feature (English + Bangla)

> **Skill:** `.agents/skills/i18n-bangla/SKILL.md` — follow it step by step.
> Scope: two locales only — `en` (default) and `bn` (Bangla/Bengali).

### Frontend implementation

- [ ] Add `next-intl` — App Router-native i18n (locale routing, message
      loading, `useTranslations`). Chosen over `react-i18next` because the
      project is already Next.js App Router and `next-intl` handles locale
      segments and server/client boundaries cleanly.
- [ ] Create `src/i18n/` directory:
  - `src/i18n/routing.ts` — locale list `['en', 'bn']`, default `'en'`.
  - `src/i18n/request.ts` — server-side message loading for App Router.
  - `src/i18n/messages/en.json` — English source of truth.
  - `src/i18n/messages/bn.json` — Bangla translations.
  - `src/i18n/navigation.ts` — locale-aware `Link`/`useRouter` wrappers.
- [ ] Move the app under a `[locale]` segment (`src/app/[locale]/...`) OR use
      Next.js middleware-based locale detection with a cookie — **decide one**.
      Recommend the `[locale]` segment for explicit, cacheable, SEO-clean URLs
      (`/en/...`, `/bn/...`).
- [ ] Add `src/middleware.ts` — detect preferred locale, redirect `/` → `/en`
      or `/bn` based on cookie/Accept-Language.
- [ ] Set `lang` attribute dynamically on `<html>` from the active locale
      (currently hardcoded `lang="en"` at `src/app/layout.tsx:51`).
- [ ] Add a **language switcher** component in the app header/top bar
      (not only buried in Settings) — persists choice in a cookie so it
      survives reload and works offline.
- [ ] Persist language preference to the **server** (`staff_members.language`
      or a `user_preferences` table) so the choice follows the user across
      devices; cookie is only the offline/device-local fallback.
- [ ] Wire the existing Settings → General "Language" dropdown to the real
      switcher — reduce the current 5 fake options to exactly `en` + `bn`.
- [ ] Extract **all** hardcoded UI strings in the ~59 pages and shared
      components into `en.json` / `bn.json`. This is the bulk of the work —
      every table header, button, badge, empty state, dialog, and toast.
      **Do it module by module as each module is wired**, not as a separate
      sweep, to avoid a second full pass over every page.
- [ ] Replace hardcoded `"en-US"` in `src/lib/format.ts` with the active
      locale — `formatCurrency`, `formatNumber`, `formatSignedCurrency`.
      **These three functions have 114 call sites across 28 files** — treat
      it as one mechanical change plus a review, not three edits.
- [ ] Number/currency formatting must use **`bn-BD`/`en-BD` with `BDT`**,
      not the current `en-US`/`USD` hardcoding. Bangla uses the
      **South Asian digit grouping (lakh/crore)** — verify `Intl.NumberFormat`
      output and confirm the pharmacy wants that grouping on receipts.
- [ ] Date formatting: `en` → `dd MMM yyyy`, `bn` → Bengali month names
      (`Intl.DateTimeFormat('bn-BD')` gives these — verify output). Add a
      `formatDate` helper — `src/lib/format.ts` has no date formatter today.
- [ ] Add a Bangla webfont (self-hosted, subset if large) + `font-family` in
      `globals.css` `@theme`; ensure Tailwind 4 CSS-first config handles it.
      The three existing `next/font/google` fonts are `subsets: ["latin"]` and
      cover no Bengali code points.
- [ ] Pluralization: use ICU message format for count-bearing strings
      ("1 item" vs "3 items" vs "৩টি আইটেম").
- [ ] Translate server-driven enum/status values via key mapping, not raw
      string comparison — e.g. `sale.status === 'posted'` → key
      `sales.status.posted`. Backend should return **stable machine codes**,
      never display text.
- [ ] Ensure `React Hook Form` + Zod validation messages are translated
      (error messages come from a message catalogue, not inline strings).
- [ ] Print layouts (A4 + thermal): translated receipt template, correct
      font at print size, Bangla numerals option.
- [ ] **Offline/PWA:** the chosen locale + `en.json`/`bn.json` messages must
      be **precached by the service worker** so an offline device still renders
      Bangla. Store the active locale in IndexedDB `app_meta`.
- [ ] Service worker must not serve a stale locale bundle after the user
      switches language while offline.

### Translation workflow & quality

- [ ] Decide translation ownership: in-house Bangla translator vs. machine
      translation + human review. **Never ship unreviewed machine translation
      to a live pharmacy.**
- [ ] Add a **missing-key / untranslated-string linter** — CI fails if a key
      exists in `en.json` but not `bn.json`, or if a hardcoded UI string is
      found outside the message files.
- [ ] Add a CI check that `en.json` and `bn.json` have **identical key sets**.
- [ ] Machine-translate `bn.json` as a first pass, then hand-review every
      screen; track review status per key.
- [ ] Terminology glossary for pharmacy terms (e.g. `batch` → "ব্যাচ",
      `prescription` → "প্রেসক্রিপশন", `expiry` → "মেয়াদ") — agree before bulk
      translation so it stays consistent across UI and receipts.
- [ ] Keep **medicine names in English/transliterated Latin** even in Bangla
      mode (Bangladesh pharmacies use English medicine names) — this avoids
      inventing drug names. Confirm with the pilot pharmacy.
- [ ] Translation glossary must match the printed receipt vocabulary.
- [ ] Reviewer sign-off checklist per module before that module is released
      in Bangla.

### Backend support

- [ ] Add `language` column to `staff_members` (VARCHAR(5), default `'en'`,
      CHECK in `('en','bn')`) — or a `user_preferences` table if more
      preferences land later.
- [ ] Expose `language` on the `/api/v1/auth/session` (or `/me`) response.
- [ ] Backend must **never** send display strings — only stable codes. The
      frontend resolves them to Bangla/English.
- [ ] Optional: `Accept-Language` header handling for API responses that
      legitimately return text (notification messages, system notices).
- [ ] Backend-generated **printable documents** (if any are rendered
      server-side) must accept a `locale` parameter.
- [ ] Validation messages from Pydantic → return **codes**, not English
      prose, so the frontend can translate them.
- [ ] Audit logs, emails, and system notifications: decide if these are
      translated or English-only. Recommend **English-only for audit/system
      logs** in v1; translate user-facing notifications only.
- [ ] Backend-generated document numbers and dates: business data, not
      translated.

### Testing

- [ ] Unit: message catalogue completeness (en ↔ bn key parity).
- [ ] Unit: locale-aware formatters — currency, number (incl. Bangla
      digit/grouping), date.
- [ ] Component: render a key screen in `bn` and assert no raw English keys
      leak (no missing-translation markers).
- [ ] Component: language switcher updates the UI without a full reload.
- [ ] E2E: complete a POS sale in Bangla (scan → batch → cart → pay →
      Bangla receipt) — the critical path must work in both locales.
- [ ] E2E: offline device in Bangla mode still renders Bangla (messages
      precached).
- [ ] Visual regression on the receipt template for both locales.
- [ ] Verify Bangla renders without tofu on the target Windows/Android
      devices used by the pharmacy.

### Risks / pitfalls to watch

- [ ] Bangla text is **taller** than English — every table row, button, badge,
      and input will need height/line-height adjustments. Budget for a layout
      pass on all ~59 pages, not just a text swap.
- [ ] Tables with fixed column widths will overflow with Bangla labels —
      audit every table's column widths.
- [ ] Print receipts must fit the paper width in Bangla — re-verify A4 and
      thermal templates.
- [ ] Term inconsistencies between UI and receipts are a common source of
      pharmacy complaints — single glossary, enforced by review.
- [ ] Don't let translation become a blocker for the critical path — if Bangla
      lags, ship the module in English rather than shipping broken Bangla.

---

## Frontend Technology Stack

> **None of these are installed today.** `frontend/package.json` has 7 runtime
> deps (`next`, `react`, `react-dom`, `lucide-react`, `cn`, `shadcn`,
> `tw-animate-css`) and 9 dev deps. Everything below is a fresh install.

- [ ] Add `redux-toolkit`.
      Use only for transient UI state (active cart, open panels, sync banner).
- [ ] Add `next-intl` — **i18n for `en` + `bn`**. App Router-native, handles
      locale segments, server/client message loading, and typed keys.
- [ ] Add a Bangla webfont (Noto Sans Bengali / Hind Siliguri) — self-hosted,
      subset, wired into Tailwind 4 `@theme`.
- [ ] Add `@tanstack/react-query` + `@tanstack/react-query-devtools` — server state
      owner (fetching, caching, invalidation, retries).
- [ ] Add `dexie` + `dexie-react-hooks` — IndexedDB offline store and outbox.
- [ ] Add `@serwist/next` (or maintained alternative) — PWA service worker.
- [ ] Add `zod` — shared client-side + API payload validation.
- [ ] Add `react-hook-form` + `@hookform/resolvers` — complex forms.
- [ ] Add `axios` (or use a native `fetch` wrapper) — HTTP client with
      interceptors for auth/CSRF/error handling.
- [ ] Add `date-fns` + `date-fns-tz` — timezone-aware business dates
      (`Asia/Dhaka`), expiry calculations.
- [ ] Add `@tanstack/react-table` — evaluate against existing hand-rolled
      `components/inventory/data-table.tsx`; keep existing if adequate.
- [ ] Add `decimal.js` — client-side *display* math only. **Never authoritative**
      (server recalculates all totals).
- [ ] Add `@testing-library/react` + `vitest` + `@playwright/test` — no test
      setup exists at all today.
- [ ] Add `msw` — mock API for frontend tests.
- [ ] Add `sonner` — toast/notification feedback (not currently present).
- [ ] Add an i18n lint rule / CI check — fails on missing `bn` keys or on
      hardcoded UI strings outside the message catalogue.
- [ ] Add `next-pwa`-style offline manifest + icons — PWA installability.
      Also add `src/app/manifest.ts`, `robots.ts`, `sitemap.ts` — none exist.
- [ ] Configure `vitest.config.ts` + `vitest.setup.ts` + `playwright.config.ts`.
- [ ] Add `eslint` rules for TanStack Query (`react-hooks/exhaustive-deps`
      already via `eslint-config-next`).
- [ ] Document the ownership rule in `docs/architecture.md`:
      **TanStack Query = online server state · IndexedDB = durable offline copy
      + outbox · Redux = transient UI state only.**
- [ ] **Decide the UI-kit story.** `components.json` + the `shadcn` dependency
      exist but **zero shadcn components were added**; `src/components/ui/`
      holds 4 hand-rolled files. Either commit to adding shadcn primitives or
      remove the misleading `shadcn` dependency and `components.json`.

## Backend Technology Stack

- [ ] Create `backend/` Python project (FastAPI + SQLAlchemy 2.x + Alembic).
- [ ] `pyproject.toml` with dependency groups: `app`, `dev`, `test`.
- [ ] Dependencies: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `alembic`,
      `psycopg[binary]` (v3), `pydantic` v2 + `pydantic-settings`,
      `argon2-cffi`, `python-multipart`, `email-validator`.
- [ ] Dev deps: `pytest`, `pytest-asyncio`, `httpx`, `ruff`, `mypy`,
      `pytest-cov`.
- [ ] Lint/format: `ruff` (line-length, import rules) + `mypy --strict`
      for `app/` — configure in `pyproject.toml`.
- [ ] Structured JSON logging with `correlation_id` — stdlib `logging` +
      custom formatter, no external dependency needed yet.
- [ ] `app/core/config.py` — env-driven settings (DB URL, secret key, timezone,
      currency, session TTL).
- [ ] `app/core/security.py` — Argon2id hashing, session token generation,
      CSRF token helpers.
- [ ] `app/core/permissions.py` — permission code constants + dependency
      factory (`require_permission("sales.create")`).
- [ ] `app/db/session.py` — SQLAlchemy 2.x engine, session factory, `get_db`
      dependency, transaction boundaries.
- [ ] `app/db/base.py` — `DeclarativeBase`, naming convention for constraints.
- [ ] `app/main.py` — app factory, middleware (correlation ID, security
      headers, CORS), router registration, exception handlers.
- [ ] `app/api/v1/` — versioned router package, per-module routers.
- [ ] `app/models/` — one module per domain group.
- [ ] `app/schemas/` — Pydantic request/response models per domain.
- [ ] `app/services/` — business rules (pricing, FEFO, stock, sync).
- [ ] `app/repositories/` — query helpers only; no business logic.
- [ ] `app/workers/` — deferred; BackgroundTasks until a durable queue is needed.
- [ ] `alembic/` — migrations + `env.py` wired to app settings.
- [ ] `tests/` — `unit/`, `api/`, `integration/` (against real PostgreSQL,
      **not** SQLite).
- [ ] `backend/Dockerfile` — slim python image, non-root user, healthcheck.
- [ ] `infra/compose.yaml` — `backend`, `db`, `proxy`, `frontend`, optional
      `worker`/`redis`.
- [ ] `infra/Caddyfile` — reverse proxy, LAN HTTPS, security headers.
- [ ] `infra/backup/` — `pg_dump` script + rotation + encryption.
- [ ] `.env.example` at repo root — documented, no real secrets.
      **Does not exist today**; the backend is the first thing that needs one.
- [ ] `.github/workflows/ci.yml` — ruff, mypy, pytest, frontend lint/test/build.
      **`.github/` does not exist today.**

---

## Product Engineering Todo List

### Phase 1 — Backend foundation

- [ ] Create FastAPI project structure.
- [ ] Write the `docs/` architecture set (see Phase 0).
- [ ] Environment-driven settings + `.env.example`.
- [ ] PostgreSQL connection via SQLAlchemy 2.x (`psycopg` 3).
- [ ] Alembic initialised; first migration; naming conventions.
- [ ] Structured logging + request correlation IDs.
- [ ] `/health` and `/ready` endpoints.
- [ ] Docker Compose running API + DB.
- [ ] pytest + GitHub Actions CI green.

### Phase 2 — Authentication & access control

> **Skill:** `.agents/skills/security-review/SKILL.md` §2 (auth) and §3 (RBAC).
> Run the full security review before this phase is called done.

- [ ] `staff_members`, `roles`, `permissions`, `staff_roles`,
      `role_permissions` models + migrations.
- [ ] Argon2id password hashing; login / logout / session rotation.
- [ ] Opaque server-side sessions in PostgreSQL; hashed token storage;
      HttpOnly + Secure + SameSite cookies.
- [ ] Inactivity timeout + absolute session expiry.
- [ ] Login rate limiting + `login_attempts` audit.
- [ ] Owner/admin bootstrap flow (no hardcoded password in source control).
- [ ] RBAC dependency layer enforcing permissions on every protected route.
- [ ] Reconcile the frontend's 41 permissions against real backend use cases;
      remove unused ones; add the missing prescription/dispensing permissions;
      test allowed **and** denied access.
- [ ] Audit events for auth + permission changes.
- [ ] TOTP 2FA (`staff_2fa`) if the threat model requires it.

### Phase 3 — Medicine catalogue & inventory reads

- [ ] `pharmacy_profile`, `business_settings`, `tax_rules`,
      `payment_methods`, `number_sequences`, `locations` models.
- [ ] `categories`, `brands`, `units`, `medicine_forms`, `manufacturers`,
      `medicines`, `medicine_barcodes`, `medicine_unit_conversions`.
- [ ] `medicine_batches` (batch number NOT globally unique — composite rule).
- [ ] `stock_levels` (unique on `(batch_id, location_id)`, no negative stock).
- [ ] `stock_movements` — append-only ledger.
- [ ] Inventory list/detail/filter APIs (barcode lookup, expiry windows).
- [ ] Idempotent, versioned seed scripts for reference data.
- [ ] Catalogue import path (CSV/Excel) with validation + dry-run preview.

### Phase 4 — Online POS vertical slice (CRITICAL PATH)

> **Skill:** `.agents/skills/pos-checkout/SKILL.md` — follow it step by step.
> This phase is the highest-risk work in the project.

- [ ] `sales`, `sale_items`, `sale_payments` models.
- [ ] Server-side price/tax/discount recalculation — **never trust client totals**.
- [ ] FEFO batch suggestion + authorised override.
- [ ] Cart validation API (medicine, batch, expiry, unit conversion, qty).
- [ ] Transactional checkout: sale + items + payments + stock movements +
      stock levels + customer ledger + cash movement + audit event — all
      commit or all roll back.
- [ ] Row-level locking / atomic conditional update on stock (no oversell).
- [ ] `Idempotency-Key` header support on checkout and payments.
- [ ] Receipt + invoice rendering (A4 + thermal print layouts).
- [ ] Concurrency + idempotency + rollback tests.

### Phase 5 — Offline POS & synchronization

> **Skill:** `.agents/skills/offline-sync/SKILL.md` — follow it step by step.

- [ ] `devices` table + registration / approval / revocation endpoints.
- [ ] Device credential (not browser fingerprint) + `device_key_hash`.
- [ ] `sync_operations`, `sync_cursors` models + endpoints
      (`POST /sync/push`, `GET /sync/pull`, `GET /sync/status`).
- [ ] Idempotent operation processing; store processed operation IDs and
      return the previous result on retry.
- [ ] `payload_hash` check to detect altered retried payloads.
- [ ] Service worker: app-shell caching, explicit update flow, no silent
      swap during a sale, never treat a cached response as proof of a write.
- [ ] IndexedDB schema (`app_meta`, `medicines`, `batches`, `stock_snapshots`,
      `customers`, `user_permissions`, `pending_operations`,
      `sync_conflicts`, `local_sales`). Store the active locale in `app_meta`.
- [ ] Service worker precaches the `en` + `bn` message bundles so an offline
      device still renders Bangla; invalidate the bundle on language switch.
- [ ] Offline catalogue snapshot sync.
- [ ] Outbox: client-generated UUIDs, immutable payload, same idempotency
      key on retry.
- [ ] Offline checkout on registered devices; provisional receipts.
- [ ] Server invoice-number assignment after sync.
- [ ] Conflict/retry review UI; per-operation pending/synced/failed status.
- [ ] Bounded per-device offline stock allowance (if chosen in Phase 0).
- [ ] Device revocation → deny sync + instruct local cache purge.
- [ ] Sync on app open / foreground, not only Background Sync.

### Phase 6 — Customers, purchases, prescriptions

- [ ] `customer_groups`, `customers` (walk-in customer config), `customer_transactions`.
- [ ] `suppliers`, `purchase_orders` (+items).
- [ ] `purchases` (+items), `goods_receipts` (+items → creates batches).
- [ ] `purchase_returns` (+items).
- [ ] `stock_adjustments` (+items), `stock_transfers` (+items), stock counts.
- [ ] `prescriptions` (+items), `dispensings` (+items) with role-restricted
      clinical notes.
- [ ] Prescription attachments stored outside the public web root; access
      logged.
- [ ] Dispensing linked to sale where applicable.

### Phase 7 — Finance & reporting

- [ ] `cash_registers`, `cash_register_sessions`, `cash_movements`.
- [ ] `expenses`, `income_entries`, `financial_transactions`.
- [ ] Supplier / customer balances reconciled with their ledgers.
- [ ] Report APIs: sales, purchases, inventory, expiry, tax, customers,
      profit & loss.
- [ ] PostgreSQL views for the first report set.
- [ ] COGS from `unit_cost_snapshot` — never from current purchase price.
- [ ] Report definitions verified against hand-prepared example numbers.
- [ ] `notifications` + `notification_recipients` and notification triggers.

### Phase 8 — Production hardening

- [ ] Automated encrypted `pg_dump` backups + rotation + off-device copy.
- [ ] Restore drill (a backup never restored is not a backup).
- [ ] Dependency + container image update policy.
- [ ] Audit-log integrity (append-only at app and DB permission level).
- [ ] Performance testing on the invoice/report queries.
- [ ] Printer compatibility testing (A4 + thermal widths).
- [ ] Migration/upgrade runbook: backup → migrate → health check → rollback
      path; never auto-apply breaking updates while a terminal has unsynced sales.
- [ ] Installation guide + staff user guide.
- [ ] Work the full security checklist — no open Critical/High.
- [ ] Pilot deployment and feedback loop.
- [ ] Bangla translation sign-off by a native reviewer before the pilot
      pharmacy uses Bangla mode.
- [ ] Bangla font + layout verified on the pharmacy's actual Windows/Android
      devices.

---

## Frontend Todo List

> **Skills:** `pos-checkout` (POS path), `offline-sync` (offline/PWA),
> `i18n-bangla` (any user-facing string), `security-review` (before commit).

### Foundation

- [ ] Create `src/lib/api/` — typed HTTP client, base URL, error
      normalisation, auth header, `Idempotency-Key` support, CSRF handling.
- [ ] Create `src/types/` — shared domain types replacing the 254 page-local
      type aliases (Medicine, Batch, Sale, Customer, Prescription, …),
      generated/kept in sync with backend Pydantic schemas.
      **Prerequisite for the frontend↔backend contract — treat as a Phase 1
      deliverable, not a later cleanup.**
- [ ] Create `src/lib/query/` — TanStack Query client, defaults (retry,
      staleTime, refetchOnWindowFocus), error boundary.
- [ ] Create `src/store/` — cart store + UI store (drawers, dialogs, sync
      banner). No server entities here.
- [ ] Create `src/lib/db/` — Dexie schema + versioned migrations.
- [ ] Create `src/lib/offline/` — outbox queue, sync engine, connectivity
      detection, conflict types.
- [ ] Create `src/i18n/` — routing, request config, `en.json`, `bn.json`,
      locale-aware navigation wrappers.
- [ ] Add `src/middleware.ts` — locale detection + redirect to `/en` or `/bn`.
- [ ] Add `src/components/i18n/language-switcher.tsx` — header switcher with
      cookie persistence.
- [ ] Create `src/lib/locale.ts` — active locale resolution (cookie → user
      preference → server session → default `en`), plus locale-aware
      `formatCurrency` / `formatNumber` / `formatDate` helpers. Replaces the
      hardcoded `"en-US"` in `src/lib/format.ts`.
- [ ] Add `src/app/manifest.ts`, `robots.ts`, `sitemap.ts` — none exist.
- [ ] Add `loading.tsx` / `error.tsx` / `not-found.tsx` where useful — none
      exist today.

### Backend support for language preference

- [ ] Add `language` to `staff_members` (VARCHAR(5) default `'en'`, CHECK
      `('en','bn')`) or a `user_preferences` table.
- [ ] Return `language` from the session/me endpoint; frontend persists it
      per device via cookie.
- [ ] Backend returns **stable codes**, never display strings — all status
      and error values must be translatable by the client.
- [ ] Pydantic validation errors → machine codes, not English prose.
- [ ] Decision: are backend-generated emails/system notices translated?
      (Recommend English-only for audit/system logs in v1.)
- [ ] `Accept-Language` handling for API responses that must return text.

### Shared state components

- [ ] Create `src/components/states/` — shared `LoadingState`, `EmptyState`,
      `ErrorState`, `PermissionDeniedState`, `OfflineState`, `StaleDataBanner`,
      `PendingSyncBadge`.
- [ ] Add `ErrorBoundary` at route-group level.
- [ ] Auth flow: login page → real API, session cookie handling, protected
      route guard, logout, session expiry redirect.

### Replace hardcoded data (module by module)

- [ ] Inventory: categories, brands, units, medicines, stock, batches, expiry,
      barcodes, adjustments, transfers.
- [ ] Sales: sales list, invoices, quotations, returns, POS.
- [ ] Purchases: purchases, orders, goods-received, returns, suppliers.
- [ ] Customers: customers, groups, transactions.
- [ ] Prescriptions: list, details, history.
- [ ] Finance: cash-register, expenses, income, payments, transactions.
- [ ] Reports: all 7 report pages.
- [ ] Staff: staff, roles, permissions.
- [ ] Dashboard: remove hardcoded metrics → dashboard API.
- [ ] Notifications, profile, settings (8 sub-pages), support.
- [ ] `src/components/layout/nav-data.ts` — keep static, but derive
      permission visibility from the live session (currently there are **no**
      permission keys on nav entries).
- [ ] `src/components/staff/permission-data.ts` — reconcile with the 41
      backend permissions; add the missing prescription/dispensing groups.

### i18n (English + Bangla)

- [ ] Extract all hardcoded strings from the ~59 pages + shared components
      into `src/i18n/messages/en.json` — do this **as each module is wired**,
      not as a separate sweep, to avoid a second full pass over every page.
- [ ] Translate `en.json` → `bn.json` module by module, with human review.
- [ ] Dynamic `<html lang>` + `dir="ltr"` (both locales are LTR).
- [ ] Locale-aware formatting in `src/lib/format.ts`: BDT currency, Bangla
      digit/grouping, Bengali date month names. **114 call sites across 28
      files.**
- [ ] Language switcher in the header; Settings → General Language dropdown
      wired to the same store and reduced to `en` + `bn`.
- [ ] Bangla font loaded and applied globally; verify no tofu glyphs.
- [ ] **Layout pass for Bangla text height** — tables, buttons, badges,
      inputs, dialogs across all modules.
- [ ] Translate print/receipt templates (A4 + thermal).
- [ ] Translate validation/error messages surfaced from the API (error codes
      → messages).
- [ ] Offline: precache both message bundles + active locale in IndexedDB so
      Bangla works with no network.
- [ ] Add `en`/`bn` key-parity CI check + hardcoded-string lint.

### POS flow

- [ ] Cart store: line items, batch selection, quantity, discount.
- [ ] Barcode scanner input + instant lookup.
- [ ] Batch picker with FEFO default ordering + expiry visibility.
- [ ] Server-authoritative checkout with idempotency key; retry-safe.
- [ ] Payment dialog: multiple methods, change calculation (server-verified).
- [ ] Receipt print (A4 + thermal CSS layouts).
- [ ] Offline POS mode: local queue, provisional receipt, "Pending sync" label.

### Offline / PWA

> **Skill:** `.agents/skills/offline-sync/SKILL.md` §3 (IndexedDB) and §8
> (service worker).

- [ ] `manifest.json`, icons, install prompt, standalone display.
- [ ] Service worker via Serwist; offline fallback page.
- [ ] Sync status indicator in the header.
- [ ] Manual "Sync now" action + conflict review screen.
- [ ] Offline data purge on device revocation — clears **both** IndexedDB and
      the service-worker caches.
- [ ] Service worker update flow must be **explicit** (prompt, user accepts)
      and must not interrupt an in-progress sale.

### Quality

- [ ] Vitest + Testing Library setup.
- [ ] Tests: POS cart & checkout interaction, barcode search, offline/online
      states, outbox persistence across refresh, service-worker update,
      sync ack/conflict UI, print layout widths, a11y & keyboard/touch.
- [ ] Playwright E2E for the critical path: scan → batch → cart → pay →
      receipt → stock deducted.
- [ ] i18n tests: en/bn key parity, no raw English keys leaking in `bn`,
      Bangla locale formatting, full POS sale in Bangla, offline Bangla render.
- [ ] Replace `localStorage` theme hack with a proper solution if needed.
- [ ] Verify `tsconfig.json` path alias resolves without `baseUrl` (TS 5 fine,
      but confirm the build).
- [ ] Accessibility pass: labels, focus order, keyboard-only POS operation.

### Frontend security & hardening

- [ ] **CSP review** — `next.config.ts` sets security headers today, but
      `script-src 'self' 'unsafe-inline'` is present **in production** and
      `connect-src` is `'self'`, which will break when the API is on another
      origin. No wildcards; plan the service-worker and locale-config impact.
- [ ] **No `dangerouslySetInnerHTML`** with user-controlled data anywhere.
- [ ] Client-side input validation with **length limits** (defence in depth —
      the server still validates).
- [ ] Protected-route guard reads the live session, not a client flag.
- [ ] Session expiry → redirect to login with the cart preserved.
- [ ] No secrets or PHI in `localStorage` / `sessionStorage`; only the theme
      key (`bunotiq-theme`) and the locale cookie.
- [ ] Error display never shows a raw server stack trace.

---

## Backend Todo List

### Cross-cutting

> **Skill:** `.agents/skills/security-review/SKILL.md` — run the full review
> before this phase is called done.

- [ ] Request/response middleware: correlation ID, timing, access log.
- [ ] Global exception handler → stable machine-readable error codes; no
      stack traces leaked. **Error codes must be translatable** — the client
      resolves them to Bangla/English.
- [ ] Every API response that carries a status/type returns a **stable code**,
      never a display label — the frontend owns all display text.
- [ ] **Shared error-code registry** — one catalogue of codes used by both
      backend and frontend, so they cannot drift apart.
- [ ] **Every response model uses an explicit field list.** Never serialise
      an ORM object directly (leaks `password_hash` and future columns).
- [ ] Pagination + filtering + sorting conventions on all list endpoints.
- [ ] OpenAPI schema published and kept current.
- [ ] Health / readiness endpoints + Docker healthcheck. Health endpoints
      must not leak version/dependency detail to unauthenticated callers.
- [ ] Rate limiting on auth endpoints **and** sync push.
- [ ] Idempotency-Key middleware/dependency for checkout, payments, returns,
      sync.
- [ ] **CSRF protection** for cookie-authenticated state-changing requests
      (double-submit token, or `SameSite=Strict` + token).
- [ ] **Origin/Referer validation** on state-changing requests.
- [ ] **CORS allowlist** — explicit origins only; never `*`; never reflect an
      arbitrary `Origin` with credentials enabled.
- [ ] Structured JSON logging with **no PHI, no credentials, no session
      tokens** in the log stream.
- [ ] Request correlation ID threaded through the whole request → audit
      event → sync operation chain.

### Models & migrations (in dependency order)

- [ ] Core: `pharmacy_profile`, `business_settings`, `tax_rules`,
      `payment_methods`, `number_sequences`, `locations`.
- [ ] Access: `staff_members`, `roles`, `permissions`, `staff_roles`,
      `role_permissions`, `staff_sessions`, `login_attempts`, `staff_2fa`.
      Include `staff_members.language` (`'en'` | `'bn'`).
- [ ] Catalogue: `categories`, `brands`, `units`, `medicine_forms`,
      `manufacturers`, `medicines`, `medicine_barcodes`,
      `medicine_unit_conversions`.
- [ ] Inventory: `medicine_batches`, `stock_levels`, `stock_movements`,
      `stock_adjustments` (+items), `stock_transfers` (+items),
      `stock_counts` (+items).
- [ ] Purchasing: `suppliers`, `purchase_orders` (+items), `purchases`
      (+items), `goods_receipts` (+items), `purchase_returns` (+items).
- [ ] Sales: `sales`, `sale_items`, `sale_payments`, `sale_returns`
      (+items), `quotations` (+items).
- [ ] Customers: `customer_groups`, `customers`, `customer_transactions`.
- [ ] Prescriptions: `prescriptions` (+items), `dispensings` (+items).
- [ ] Finance: `cash_registers`, `cash_register_sessions`, `cash_movements`,
      `expenses`, `income_entries`, `financial_transactions`.
- [ ] Notifications: `notifications`, `notification_recipients`.
- [ ] Platform: `devices`, `sync_operations`, `sync_cursors`,
      `device_data_scopes`, `audit_logs`, `security_events`.
- [ ] Enum/constraint conventions documented in `docs/database-design.md`.
- [ ] Index review: filters, joins, unique business codes, barcode, dates, FKs.
- [ ] `ON DELETE RESTRICT` applied to historical/financial references.
- [ ] Soft delete only for master data.

### Services

- [ ] `pricing.py` — tax, discount (line + invoice), rounding, totals.
- [ ] `fefo.py` — batch suggestion + expiry rules + overrides.
- [ ] `stock.py` — ledger writes, balance projection, reservation, transfer
      in-transit handling, no-negative enforcement.
- [ ] `checkout.py` — the atomic sale transaction (Phase 4).
- [ ] `returns.py` — refund + restock decision.
- [ ] `sync.py` — push/pull, idempotency, conflict detection.
- [ ] `auth.py` — session lifecycle.
- [ ] `rbac.py` — permission evaluation.
- [ ] `numbering.py` — server-side sequential business codes via
      `number_sequences` (never generated offline).
- [ ] `audit.py` — append-only audit writer; redact sensitive fields.

### API routes

- [ ] `/api/v1/auth` — login, logout, session, password reset, 2FA.
- [ ] `/api/v1/dashboard`
- [ ] `/api/v1/medicines`, `/categories`, `/brands`, `/units`, `/batches`,
      `/stock`, `/stock-adjustments`, `/stock-transfers`, `/barcodes`
- [ ] `/api/v1/sales`, `/sales/{id}/payments`, `/sales/{id}/returns`,
      `/quotations`
- [ ] `/api/v1/suppliers`, `/purchase-orders`, `/purchases`, `/goods-receipts`,
      `/purchase-returns`
- [ ] `/api/v1/customers`, `/customer-groups`, `/customer-transactions`
- [ ] `/api/v1/prescriptions`, `/prescriptions/{id}/dispensings`
- [ ] `/api/v1/expenses`, `/income`, `/cash-registers`,
      `/cash-register-sessions`
- [ ] `/api/v1/reports`
- [ ] `/api/v1/staff`, `/roles`, `/permissions`
- [ ] `/api/v1/notifications`, `/settings`, `/devices`, `/sync`, `/audit-logs`

### Tests

- [ ] Unit: pricing, discounts, tax, FEFO, unit conversion, expiry.
- [ ] API: auth, RBAC (allowed + denied), validation, pagination.
- [ ] Integration against **real PostgreSQL** (not SQLite).
- [ ] Transaction rollback tests (any step fails → nothing persists).
- [ ] Concurrent checkout tests — no overselling.
- [ ] Idempotency tests — repeated sale/payment/sync requests.
- [ ] Return/refund tests — restock only when approved.
- [ ] Migration tests from clean DB and from previous schema version.
- [ ] Backup/restore test.
- [ ] Acceptance scenarios from `docs/product-spec.md`.
- [ ] i18n: session endpoint returns the user's `language`; API responses
      contain no display strings.

### Infra & ops

- [ ] `infra/compose.yaml` — frontend, backend, db, proxy, optional
      worker/redis. Named volume for Postgres.
- [ ] `infra/Caddyfile` — LAN HTTPS, routing, headers.
- [ ] `infra/backup/` — scheduled encrypted `pg_dump`, retention, off-device copy.
- [ ] Secrets via env / protected file; never committed.
- [ ] Migration as a controlled deployment step, not on boot.
- [ ] GitHub Actions: ruff, mypy, pytest, frontend lint/test/build, image build.
- [ ] **Docker images run as a non-root user** (backend and frontend).
- [ ] **Postgres not exposed** to the LAN — only the API reaches it. Use a
      non-superuser app role; `audit_logs` is insert-only for that role.
- [ ] **Backup encryption key management** — where the key lives, who holds
      it, how it is rotated.
- [ ] Staging environment mirroring the shop server, for upgrade rehearsal
      before production.

---

## Deferred / out of scope for v1

- [ ] Multi-tenant SaaS
- [ ] Cross-pharmacy analytics
- [ ] Multi-branch chain management
- [ ] Native iOS/Android apps
- [ ] Direct ESC/POS printer bridge + cash-drawer integration
- [ ] Advanced accounting / general ledger
- [ ] Automated medicine interaction or clinical decision support
- [ ] AI medicine recommendations
- [ ] Automatic prescription OCR
- [ ] SMS/WhatsApp integrations
- [ ] Refill automation
- [ ] Vaccination / health-service billing
- [ ] Controlled-medicine compliance workflows (until requirements validated)

---

## Critical risks to keep visible

- [ ] **Overselling stock** during offline periods — decide the allowance
      policy before shipping offline mode.
- [ ] **Duplicate sale/payment** from browser retries — idempotency keys
      must be on the server from day one.
- [ ] **Partial transactions** — sale + payment + stock must be atomic.
- [ ] **Money float errors** — server is always the authority.
- [ ] **Client-trusted totals** — never accept totals from the browser.
- [ ] **Offline invoice numbering** — provisional locally, final from server.
- [ ] **Sensitive data in browser storage** — minimal caching, purge on
      revocation.
- [ ] **CSRF on cookie auth** — not yet planned anywhere; add before Phase 2
      ships.
- [ ] **PHI leakage via response schemas** — explicit field lists only.
- [ ] **CSP weakened** while adding the API + service worker — re-check in
      every phase that touches `next.config.ts`. `connect-src 'self'` will
      break when the API is on another origin.
- [ ] **Unreviewed machine translation** reaching a live pharmacy.
- [ ] **Backup never restored** — a backup that has not been restore-tested
      is not a backup.
- [ ] **No prescription permissions exist** in the frontend permission set —
      the clinical-notes access rule has nothing to enforce.

---

## Definition of Done (per task)

A task is not complete until all of these hold:

- [ ] The relevant **skill's Success criteria** pass (see `.agents/skills/`).
- [ ] The relevant **user story's acceptance criteria** pass
      (`Todo/user-stories.html`) — and the story exists. If the work has no
      story, write one; an unstated requirement is not a finished feature.
- [ ] `security-review` run if the change touches auth, RBAC, prescriptions,
      payments, stock, sync, uploads, or settings — **no open Critical/High**.
- [ ] Lint, type-check, and tests pass (`npm run lint && npm run build`,
      `ruff check . && mypy app && pytest`).
- [ ] New user-facing strings exist in **both** `en.json` and `bn.json`, and
      render correctly in Bangla (layout, not just text).
- [ ] New API responses return **codes**, not display strings.
- [ ] Money and stock paths are **atomic**, and the relevant concurrency /
      idempotency / rollback test exists and passes.
- [ ] No PHI, secret, or credential added to logs, client storage, or the repo.
- [ ] Any schema change is reflected in `Todo/database-erd.html`; any
      role/permission change in `Todo/user-stories.html`; any flow change in
      `Todo/data-flow-diagram.html`.
- [ ] `Todo/TODO.md` updated — items checked off, new work discovered.
- [ ] The verification commands you actually ran are reported, including
      failures. Don't claim a green build you didn't run.
