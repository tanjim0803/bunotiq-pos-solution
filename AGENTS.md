# AGENTS.md

Guidance for AI agents working in the **BunotiQ Pharmacy POS** repository.

This file describes how to work in this repo. It is not a product spec. For
work items, read [`Todo/TODO.md`](./Todo/TODO.md). For product scope, schema,
and architecture, see [`docs/`](./docs/) — the architecture set is being
written from scratch in Phase 1 (see below).

---

## 1. What this project is

A pharmacy point-of-sale, inventory, purchasing, dispensing, customer, finance,
and reporting system for a **single independent pharmacy** (initial target
market: Bangladesh).

**This is not a generic retail POS.** Medicine batches, expiry dates, stock
movements, prescriptions, dispensing history, and traceable financial
transactions are core domain concepts. Treat them as such.

The counter workflow is the primary one: search or scan a medicine → select a
batch → add to cart → validate → take payment → deduct stock → print receipt.

### Repository layout

```
bunotiq-pos-solution/
├── frontend/          # Next.js 16 App Router app (the UI) — EXISTS
├── .agents/skills/    # Project skills — enforceable checklists per area
├── Todo/              # Task list, sprint plan, planning deliverables (HTML)
├── docs/              # Architecture set — DOES NOT EXIST YET (Phase 1)
└── AGENTS.md          # this file
```

### The three planning documents

| File | Answers | Read it when |
| --- | --- | --- |
| `Todo/TODO.md` | **What** to build — the full task list | Scoping a piece of work |
| `Todo/PLAN.md` | **When** — 12 sprints, dependencies, exit criteria, risk register | Deciding what to work on next |
| `AGENTS.md` (this file) | **How** to build it — conventions, hard rules | Writing any code |

`PLAN.md` is the execution order. Sprint 0 (decisions + the three HTML
deliverables) is a **hard gate** — nothing else should start until it closes,
because its decisions get baked into every migration afterwards.

`backend/`, `infra/`, and `docs/` are **planned but do not exist yet**. The
backend will be FastAPI + PostgreSQL.

### Planning deliverables (HTML)

Three self-contained HTML documents in `Todo/` carry the product and schema
design. **They do not exist yet** — they are Phase 0 work, and they are
written **before** the schema, because the workflow drives the data model, not
the other way round.

| File | Contents | Status |
| --- | --- | --- |
| `Todo/user-stories.html` | Personas, epics, user stories with acceptance criteria, mapped to the 5 roles and 41 permissions | **To be written** |
| `Todo/database-erd.html` | The PostgreSQL ERD — PKs, FKs, cardinality, append-only tables, integrity constraints | **To be written** |
| `Todo/data-flow-diagram.html` | Online request path, offline sync path, atomic checkout transaction, sync protocol | **To be written** |

**How they relate to this file:**

- The **user stories** are the acceptance source of truth. A feature is done
  when its story's criteria pass — not when the code looks right. Their
  acceptance criteria are the concrete form of the "Definition of Done" at
  the end of `Todo/TODO.md`.
- The **ERD** is the authority on schema. Where this file's §4 states a
  schema rule (`NUMERIC` money, append-only stock movements, UUID PKs for
  syncable records, immutability snapshots on transaction lines), the ERD
  shows it as a constraint. If the two disagree, **fix the ERD first** —
  then the migration.
- The **data-flow diagram** is the authority on runtime behaviour: which
  component owns which state, and exactly where the transaction boundary
  sits. The offline rules in §6 and the money rules in §4 are consequences
  of the flow shown there.

**Cross-check requirement:** every user story's permission must exist in the
ERD's access-control tables, and every table in the ERD must appear in the
data-flow diagram's write paths. A story with no table, or a table with no
flow, is a gap in one of the three.

> **⚠️ Missing source document.** Earlier revisions of this file and of
> `Todo/TODO.md` cited `bunotiq-pharmacy-pos-technical-draft.md` (and its
> §3.2, §3.4, §5.6, §9.2, §10.1, §13.3, §16, §20, §22). **That file does not
> exist in this repository** — it was never committed and is not in git
> history. Every rule below has been re-derived from the actual code and the
> project skills, and the draft's section references have been removed. If you
> need the product spec, it must be **written from scratch** — into
> `docs/` for the prose and into the three HTML deliverables for the visual
> material. Do not go looking for it.

---

## 2. Current state — read this before writing code

The frontend is a **design prototype with static data**. Concretely, as of
commit `13976eb`:

- **60 route files** exist under `frontend/src/app/`:
  - **55** under the `(dashboard)` route group
  - **3** under `(auth)` — login, register, forgot-password
  - **2** legal pages — privacy, terms
  - One of the 55 is a catch-all `(dashboard)/[...slug]/page.tsx` "Coming soon"
    stub, so **59 are real domain pages**.
- Every page renders **hardcoded arrays declared inline** in the page file
  (e.g. `inventory/categories/page.tsx:33`, `sales/pos/page.tsx:25`).
- There is **no backend, no database, no API layer, no real authentication,
  no test runner, no CI**.
- There is **no HTTP client at all** — zero occurrences of `fetch(`, `axios`,
  `useQuery`, or `useSWR` anywhere in `src/`.
- There is **no TanStack Query, no Redux/Zustand, no Dexie/IndexedDB, no
  service worker, no i18n layer, no manifest**.
- **254 `type` aliases across 138 files** (116 of them in 43 files under
  `src/app/`) — all page-local. There is no shared `src/types/` module.
- The login form accepts any credentials. It is not authentication.
- There are **no** `loading.tsx`, `error.tsx`, `not-found.tsx`, `manifest.ts`,
  `robots.ts`, or `sitemap.ts` files.

**Consequence:** if a task says "wire up the medicines page to the API" and
there is no API, the correct move is to build the missing layer first (see
TODO Phase 1–4), not to fake it with more mock data. Do not add another
hardcoded array.

---

## 3. Frontend conventions

### Stack (as installed)

| Concern | Technology |
| --- | --- |
| Framework | Next.js 16.4.6 (App Router), React 19.3.0 |
| Styling | Tailwind CSS 4.3.3 (CSS-first, **no `tailwind.config`**) |
| Components | **Hand-rolled** — see below (not shadcn/ui, despite `components.json`) |
| Icons | `lucide-react` ^1.84.0 |
| Types | TypeScript ^5, strict |
| Path alias | `@/*` → `./src/*` |
| Class merging | `cn` package (re-exported from `src/lib/utils.ts`) — **not** clsx + tailwind-merge |
| Compiler | React Compiler enabled (`next.config.ts:51`) |

`package.json` has **no runtime dependency** other than `next`, `react`,
`react-dom`, `lucide-react`, `cn`, `shadcn`, `tw-animate-css`. Every library
named in the TODO's "Frontend Technology Stack" section — `next-intl`,
`@tanstack/react-query`, `redux-toolkit`, `zod`, `dexie`, `axios`, `date-fns`,
`sonner`, `react-hook-form`, `@serwist/next`, `decimal.js`, `vitest`,
`playwright`, `msw` — is **absent and must be installed**.

> **Note on shadcn/ui:** `components.json` exists and `shadcn` is a
> dependency, but **no shadcn component was ever added**. `src/components/ui/`
> contains exactly **four** hand-rolled files: `action-button.tsx`,
> `avatar.tsx`, `filter-chip.tsx`, `toggle-switch.tsx`. There is no `button`,
> `input`, `card`, `dialog`, `select`, `table`, `badge`, `tabs`, `toast`, or
> `form` primitive. Do not assume shadcn components are importable — add them
> via the CLI or hand-roll them consistently.

### Conventions to follow

- **Tailwind 4 is configured in `src/app/globals.css`** via `@theme inline`
  and `@custom-variant dark (&:is(.dark *))`. Add new tokens there — do not
  create a `tailwind.config.js`.
- **Design tokens live in `globals.css`** (`@theme inline`, lines 7–83):
  - Surfaces: `--color-panel`, `--color-panel-raised`, `--color-line`,
    `--color-line-soft`, `--color-line-strong`, `--color-surface-soft`,
    `--color-surface-hover`, `--color-surface-input`
  - Text ramp: `--color-strong`, `--color-body`, `--color-subtle`,
    `--color-faint`
  - Brand: `--color-brand`, `--color-brand-strong`, `--color-brand-soft`,
    `--color-brand-ink`, `--color-signal`
  - Semantic: `--color-positive`, `--color-negative`, `--color-warning`,
    `--color-danger`, `--color-info`
  - Chart: `--color-chart-1`…`--color-chart-6`, plus `--color-sales`,
    `--color-purchases`
  - Radius scale: `--radius-sm` … `--radius-4xl` (base `--radius: 0.4375rem`)
  - Shadows: `--shadow-popover`, `--shadow-modal`
- **Type**: Instrument Sans (interface), Newsreader (page titles / display),
  IBM Plex Mono (codes, references). Exposed as `--font-sans`,
  `--font-display`, `--font-heading`, `--font-mono`. All three are loaded via
  `next/font/google` with `subsets: ["latin"]` — **no Bangla-capable font
  exists yet** (see §5).
- **Shape**: 4–5px control corners, hairline rules, flat panels. Do not add
  new radius values or decorative shadows.
- **Motion**: only the chart draw, period cross-fade, and user-triggered
  surfaces animate. Entrance animation is limited to one page-level fade.
- **Interaction**: every interactive element shows a pointer; disabled shows
  `not-allowed`; visible keyboard focus ring everywhere.
- **Security headers** (CSP, `frame-ancestors`, `nosniff`, referrer and
  permissions policy) are configured in `next.config.ts` — keep them, but see
  the CSP caveat below.
- **No `dangerouslySetInnerHTML`.** The only inline script is the theme
  bootstrap at `public/theme-init.js` (a separate file, loaded with
  `strategy="beforeInteractive"`).
- Prefer the existing primitives: `src/components/ui/`,
  `src/components/layout/`, `src/components/inventory/data-table.tsx`
  (`TableColumn<T>`, `Align`, `DataTable<T>`),
  `src/components/settings/form-controls.tsx` (`TextField`, `TextAreaField`,
  `SelectField`, `ColorField`), `src/lib/format.ts`, `src/lib/utils.ts`
  (`cn`), `src/lib/validators.ts` (email only), `src/lib/chart.ts`
  (`smoothPath`, `ChartPoint`), `src/hooks/use-dismiss.ts`.

### Known CSP caveat

`next.config.ts` sets `script-src 'self' 'unsafe-inline'` **in production
too** (the dev/prod split at `:12–14` only removes `'unsafe-eval'`). The theme
bootstrap works because it is an external file, but the production policy is
still permissive. Tightening this is a Phase 8 hardening item, and it must be
re-checked in every phase that adds inline locale config, a service worker, or
API origins — `connect-src` is currently `'self'` in production, which will
break once the API lives on another origin.

### Adding a new page

1. Create it under `src/app/(dashboard)/<module>/<page>/page.tsx`.
2. Wire it into `src/components/layout/nav-data.ts` if it needs a nav entry.
3. Use `TableColumn<T>` from `components/inventory/data-table.tsx` for tables
   rather than hand-rolling table markup.
4. Strings must be **translatable** — put them in the message catalogue, not
   inline (see §5). Do not introduce new hardcoded user-facing strings.

### Adding a new domain type

Put shared types in `src/types/`, not in the page file. Page-local types are
acceptable only for genuinely page-scoped view models. When the backend lands,
these types should track the Pydantic schemas.

---

## 4. Backend conventions (when `backend/` exists)

These are the rules — follow them from the first migration, not as a retrofit.

- **FastAPI** + **SQLAlchemy 2.x** typed mappings (`Mapped[...]` /
  `mapped_column`) + **Alembic** + **PostgreSQL 16+** + **psycopg` 3**.
- **Pydantic v2** for request/response schemas; `pydantic-settings` for config.
- **Business rules live in `app/services/`** — not in route handlers, and not
  in SQLAlchemy event hooks. A route should authenticate, validate, call a
  service, and return.
- **Repositories** hold query helpers only, no business logic.
- Money is `NUMERIC` end-to-end. **Never use float for money.** The server
  always recalculates totals — never trust client totals.
- **UUID primary keys** for anything that can be created offline or synced.
- Timestamps are `timestamptz`, stored in UTC. Business dates (expiry) are
  `date`. Use the pharmacy timezone (`Asia/Dhaka`) for business-date maths.
- Stock and financial events are **append-only**. Correct with a reversing
  movement or a refund — never edit or delete posted rows.
- **Immutability snapshots** on transaction lines: medicine name, batch
  number, expiry, unit cost, tax rate, discount. Historical reports must not
  change when master data changes later.
- **Idempotency keys** on checkout, payments, returns, and sync.
- Business codes (`SAL-2026-000001`) are generated **server-side** via a
  transactional counter. Never generate final invoice numbers on an offline
  client.
- `ruff` for lint/format, `mypy --strict` for `app/`, `pytest` + `httpx` for
  tests. Integration tests run against **real PostgreSQL**, not SQLite.
- Start as a **modular monolith**. Do not introduce Redis, Celery, Kafka, or
  microservices without a demonstrated need.
- **Every response model uses an explicit field list.** Never serialise an ORM
  object directly — it leaks `password_hash` and every future column.

---

## 5. Language / i18n (English + Bangla)

Two locales only: **`en` (default)** and **`bn` (Bangla)**.

- Stack: **`next-intl`** (App Router-native). Locale routing via a `[locale]`
  segment + `src/middleware.ts` for detection/redirect.
- Message catalogues: `src/i18n/messages/en.json` and `bn.json`. `en.json` is
  the source of truth; `bn.json` must have an **identical key set**. A CI
  check enforces this.
- **Backend returns stable codes, never display strings.** Statuses and
  errors are codes; the client resolves them to a label. This keeps the
  backend translatable-free and the frontend in control of display text.
- **Locale-aware formatting** — currency (**BDT**, not USD), numbers, dates.
  The current `src/lib/format.ts` hardcodes `"en-US"`/`USD` and must become
  locale-aware. **It has 114 call sites across 28 files** — plan the change
  as a single mechanical pass plus a review, not as three line edits.
- `<html lang>` is dynamic (currently hardcoded `lang="en"` in
  `src/app/layout.tsx:51`).
- Bangla is **LTR** — `dir` stays `"ltr"` for both locales.
- Bangla needs a **self-hosted webfont** (Noto Sans Bengali / Hind Siliguri).
  The current three Google fonts are `subsets: ["latin"]`, so there is
  **no Bangla-capable font at all** — this is a hard blocker, not a
  preference.
- **Medicine names stay in English/Latin even in Bangla mode** — matches
  Bangladeshi pharmacy practice and avoids inventing drug names.
- Bangla text is taller than English. Expect a layout pass on tables,
  buttons, badges and inputs. Do not treat this as optional polish.
- **Offline devices must still render Bangla** — the message bundles are
  precached by the service worker and the active locale is stored in
  IndexedDB `app_meta`.

When adding any user-facing string, add the key to **both** catalogues.

---

## 6. Offline & sync rules

Offline support is not "cache the pages." A sale made offline must be
recorded safely, get a stable client-generated UUID, be protected from
duplicate submission, and reconcile with the server **without silently
overselling**.

- Client generates UUIDs **before** the first network request. Never use a
  sequential server ID as the only identifier for an offline-created record.
- The operation payload is **immutable** after submission. Retry the same
  operation with the same idempotency key.
- The server records processed operation IDs and returns the previous result
  when the same operation arrives again.
- Never mark an operation synchronized until the server confirms it.
- Offline receipts use a **local provisional reference**; the final invoice
  number is assigned by the server after sync.
- Never show a plain "success" state for a sale that only exists locally.
  Use an explicit "Pending sync — provisional receipt" label.
- Only **registered, approved** devices are offline-eligible. Device identity
  is a registration credential, not a browser fingerprint.
- Stock conflicts are a business problem, not a UI problem. The bounded
  allowance policy is still an open Phase 0 decision.

---

## 7. Testing expectations

Testing is mandatory — failures here affect money, inventory, and dispensing.

- **Backend**: unit tests for pricing, discounts, tax, FEFO, unit conversion;
  API tests for auth, RBAC (allowed **and** denied), validation, pagination;
  integration tests against real PostgreSQL; transaction rollback tests;
  concurrent checkout tests (no overselling); idempotency tests; return/refund
  tests; migration tests; backup/restore tests.
- **Frontend**: POS cart and checkout interaction tests, barcode search,
  offline/online state, outbox persistence across refresh, service-worker
  updates, sync ack/conflict UI, print layout widths, accessibility and
  keyboard/touch.
- **i18n**: en/bn key parity, no leaked English keys in `bn`, full POS sale in
  Bangla, offline Bangla render.

Currently **no test runner is installed** — `package.json` has only
`dev`/`build`/`start`/`lint`. Setting one up is itself a TODO item; do not
write tests against a runner that doesn't exist yet.

---

## 8. Security & privacy

This system holds patient records and financial data. Non-negotiables:

- Argon2id password hashing; opaque server-side sessions; HttpOnly + Secure +
  SameSite cookies; CSRF protection for cookie auth.
- **Server-side RBAC on every protected endpoint.** The frontend permission
  matrix is a UI aid only — it is not enforcement.
- Least privilege: a cashier must **not** automatically see full patient
  details or clinical notes. `prescriptions.clinical_notes.view` is a
  separate permission.
  > **Gap:** `src/components/staff/permission-data.ts` has **41 permissions in
  > 7 groups** (Inventory 9, Sales 7, Purchases 5, Customers 5, Finance 5,
  > Reports 5, Settings 5) and **no `prescriptions` or `dispensing` group at
  > all**. `inventory.deleteMedicine` and `sales.editSales` exist but are
  > granted to no role. The permission set must be reconciled against real
  > backend use cases before RBAC is built.
- Prescription attachments go **outside the public web root**. Do not put
  them in `public/`.
- Log access to sensitive prescription data.
- Do **not** collect patient age, gender, address, or clinical notes without a
  defined business or legal need.
- Cache only the minimum sensitive data in browser storage; purge on device
  revocation.
- Never commit secrets, API keys, or production credentials. `.env.example`
  documents the shape — **it does not exist yet; create it with the backend
  phase.** Real values stay out of Git and out of logs.
- Audit events for financial, stock, prescription, and permission actions.
  Audit rows are append-only.
- **Do not put real patient or payment data into the demo build.**
- **No PHI, credentials, or session tokens in logs.** No secrets or PHI in
  `localStorage` / `sessionStorage` — only the theme key (`bunotiq-theme`)
  and the locale cookie.

---

## 9. Working practices

- **Read `Todo/TODO.md` first.** It records the agreed order of work. The
  sequence is Foundation → Auth/RBAC → Catalogue → Stock ledger → Online POS
  → Offline sync → Purchases → Prescriptions → Finance → Reports → Hardening.
- **Check `Todo/PLAN.md` before starting.** It gives the sprint order, the
  dependencies between sprints, and the exit criteria for each. Work the
  current sprint; do not jump ahead — a later sprint's exit criteria assume
  the earlier one passed.
- **Read the skill for your area.** `.agents/skills/` holds enforceable
  checklists (see §10). A task is not complete until its skill's Success
  criteria pass — not "the code looks right".
- **Run `security-review` before committing** anything touching auth, RBAC,
  prescriptions, payments, stock, sync, uploads, or settings. Critical and
  High findings block completion.
- **Phase 0 decisions block implementation.** Open product questions
  (branch model, offline stock policy, customer credit, discount rules,
  prescription access, tax treatment) are listed in `Todo/TODO.md`. If your
  task depends on one of them, surface it rather than guessing.
- **The three HTML deliverables come first.** `Todo/user-stories.html`,
  `Todo/database-erd.html`, and `Todo/data-flow-diagram.html` must exist
  before the schema and backend work. Write the user stories before the ERD
  — the workflow drives the data model. Don't design tables for features
  nobody asked for.
- **Don't fake a working system.** The prototype is static on purpose. Wire it
  to a real backend, or leave it visibly static — don't add a mock layer that
  looks like persistence.
- **Follow the established patterns** in each area rather than introducing a
  new style. Three similar lines beat a premature abstraction.
- **Don't refactor beyond the task.** Fixing a bug does not require cleaning up
  the surrounding code, and a feature does not require new configurability.
- **Verify before claiming done.** Run the lint/build/tests that exist; if none
  exist, say so. Don't claim a green build you didn't run.
- **Comment the non-obvious.** Explain *why* when the reasoning isn't visible
  from the code. Skip comments that restate the code.
- **Update `Todo/TODO.md`** when you complete items or discover new work.
- **Keep the three HTML deliverables in sync** with the code as it evolves —
  they are living documents, not one-time artifacts. A schema change means
  the ERD changes; a role or permission change means the user stories change.
- **Keep `docs/` and the skills in sync** with the code as it evolves.

### Commit style

Follow the existing history — short, lowercase, imperative summaries
(`refactor entire website design`, `added reports menu all pages design`).
Don't amend or force-push without being asked.

---

## 10. Skills

Read the relevant skill **before** starting work in its area. These are
enforceable checklists with pass/fail criteria, not advice.

| Skill | Path | Use when |
| --- | --- | --- |
| `security-review` | `.agents/skills/security-review/SKILL.md` | Before committing anything that touches auth, RBAC, prescriptions, payments, stock, sync, uploads, or settings. Also on "review for security", "is this safe to ship". |
| `pos-checkout` | `.agents/skills/pos-checkout/SKILL.md` | Building or changing the POS path: cart, batch/FEFO, pricing, payment, stock deduction, receipts. |
| `offline-sync` | `.agents/skills/offline-sync/SKILL.md` | Offline mode: service worker, IndexedDB, outbox, sync push/pull, device trust, conflicts. |
| `i18n-bangla` | `.agents/skills/i18n-bangla/SKILL.md` | Any user-facing string, currency/number/date formatting, translation, or the language switcher. |
| `frontend-design` | `frontend/.agents/skills/frontend-design/SKILL.md` | Visual work — building or reshaping UI. Complements (does not replace) §3. |

Each skill ends with a **Success criteria** checklist per step. A task is
not complete until its checklist passes. Critical and High security
findings block completion.

**Severity scale used by `security-review`:** Critical (exploitable breach,
money/stock corruption, auth bypass) · High (realistic privilege escalation,
PHI leakage to an unauthorized role, missing control on a money path) ·
Medium (hardening gap) · Low (style nit).

---

## 11. Quick reference

| Task | Where to look |
| --- | --- |
| Full task list | `Todo/TODO.md` |
| Sprint order, dependencies, exit criteria | `Todo/PLAN.md` |
| User stories & acceptance criteria | `Todo/user-stories.html` (to be written) |
| Database schema | `Todo/database-erd.html` (to be written) |
| Runtime data flow | `Todo/data-flow-diagram.html` (to be written) |
| Architecture, API contracts, business rules (prose) | `docs/` (to be written — Phase 1) |
| Project skills | `.agents/skills/` |
| Design tokens | `frontend/src/app/globals.css` |
| Nav structure | `frontend/src/components/layout/nav-data.ts` |
| Permissions list | `frontend/src/components/staff/permission-data.ts` |
| Shared table primitives | `frontend/src/components/inventory/data-table.tsx` |
| Number/currency formatting | `frontend/src/lib/format.ts` |
| Security headers | `frontend/next.config.ts` |
| Route tree | `frontend/src/app/` |
