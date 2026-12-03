# PLAN.md — BunotiQ Pharmacy POS

**Sprint plan.** Derived from [`TODO.md`](./TODO.md), which holds the full task
list. This file answers a different question: **what order, in what
sequence, with what dependencies, and what proves a sprint is done.**

Read both. `TODO.md` = *what* to build. `PLAN.md` = *when* and *why that
order*. `AGENTS.md` = *how* to build it (conventions and hard rules).

---

## How to use this plan

- Each sprint lists its **goal** (one sentence), the **tasks** (referencing
  `TODO.md` sections), the **exit criteria** (binary — pass/fail, not
  "looks good"), and the **skills** that apply.
- A sprint is **not** done because the code compiles. It is done when its exit
  criteria pass.
- Sprints are **sequenced by dependency**, not by convenience. Several can run
  in parallel — those are marked.
- **Sprint 0 is a hard gate.** Nothing in Sprint 1+ should begin until Sprint 0
  closes, because the schema decisions it produces are baked into every
  migration afterwards.
- Sprint lengths are indicative, not commitments. They assume one developer
  working full-time. Adjust the calendar, never the order.

### Status legend

`[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked

---

## Dependency map

```
                        SPRINT 0 (gate)
                    decisions + HTML deliverables
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
   SPRINT 1              SPRINT 2              SPRINT 3
   Backend foundation   Frontend foundation   i18n foundation
   (FastAPI, CI)        (API client, types)   (next-intl, en/bn)
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              ▼
                        SPRINT 4
                     Auth & RBAC
                       (both halves)
                              │
                              ▼
                        SPRINT 5
                    Catalogue & inventory reads
                              │
                              ▼
                        SPRINT 6
                    ★ Online POS vertical slice ★
                     (critical path)
                              │
              ┌───────────────┴───────────────┐
              ▼                               ▼
        SPRINT 7                         SPRINT 8
     Offline POS & sync              Customers, purchases,
     (parallel with 8)                prescriptions
              │                               │
              └───────────────┬───────────────┘
                              ▼
                        SPRINT 9
                     Finance & reporting
                              │
                              ▼
                       SPRINT 10
                    Production hardening
                              │
                              ▼
                       SPRINT 11
                    Pilot deployment
```

**Parallelisable:** Sprint 2 (frontend foundation) and Sprint 3 (i18n) can run
alongside Sprint 1. Sprint 7 (offline) and Sprint 8 (purchasing/prescriptions)
can run alongside each other. Sprint 3 should finish **before** Sprint 6 so
the POS page is not built with hardcoded strings that must be extracted
afterwards.

**Critical path:** 0 → 1 → 4 → 5 → 6 → 7 → 9 → 10 → 11. Any slip here slips
the pilot.

---

## SPRINT 0 — Decisions & design deliverables (GATE)

> **Status:** `[ ]` · **Skill:** none (this is a thinking sprint)
> **Blocks:** everything. Do not start implementation before this closes.

### Goal
Turn the open product questions into decisions, and turn the decisions into
three reviewable HTML documents that the schema and the implementation are
built from.

### Tasks

**Phase 0 decisions** (`TODO.md` → Phase 0, all subsections)

- [ ] Architecture & infrastructure decisions — deployment model, branch
      model, device count, offline stock policy, remote access, uptime story,
      business-date boundary, data retention.
- [ ] Money, tax & discount decisions — BDT confirmation, customer credit,
      discount rules, printing approach.
- [ ] Catalogue & dispensing decisions — data source, prescription access
      roles, v1 scope, **barcode reality** (many Bangladesh medicines have no
      EAN-13 — how does the pharmacy label its own stock?), catalogue import
      volume.
- [ ] Language decisions — locale codes, Bangla display name, font choice,
      translation scope, **whether printed receipts are translated**,
      user-entered data stays verbatim.
- [ ] **Prototype cleanup** — Settings → General currently defaults to `et`
      timezone, `usd` currency, and a New York address; the language dropdown
      lists 5 fake languages. Fix all three.

**The three HTML deliverables** (`TODO.md` → Planning Deliverables)

- [ ] **`Todo/user-stories.html`** — personas, epics, stories with acceptance
      criteria, mapped to roles and permissions.
- [ ] **`Todo/database-erd.html`** — the full PostgreSQL ERD with the
      integrity constraints encoded.
- [ ] **`Todo/data-flow-diagram.html`** — online path, offline path, atomic
      checkout, sync protocol.
- [ ] Cross-check all three against each other and against `AGENTS.md`.

**Supporting prose** (`TODO.md` → Phase 0 → `docs/` architecture set)

- [ ] `docs/architecture.md`, `docs/database-design.md`,
      `docs/api-contracts.md`, `docs/offline-sync.md`, `docs/product-spec.md`.

### Exit criteria

- [ ] Every Phase 0 question has a **written decision** with a named
      decision-maker and the date it was made.
- [ ] The three HTML files exist, are readable in a browser, and agree with
      each other (every story's permission exists in the ERD; every ERD table
      appears in a flow write path).
- [ ] The ERD resolves the schema-affecting decisions **in the schema**
      (branch model, offline stock policy, customer credit, discount rules) —
      not as prose that the schema contradicts.
- [ ] The permission set is decided: keep, remove, or add. The current 41
      permissions have **no `prescriptions.*` or `dispensing.*` group**, and
      `inventory.deleteMedicine` / `sales.editSales` are granted to no role.
- [ ] `docs/product-spec.md` contains the 10 acceptance scenarios.
- [ ] Prototype cleanup merged — no USD, no US timezone, no New York address,
      and the language dropdown lists exactly `en` + `bn`.

### Definition of done
A reviewer who has never seen the project can read the three HTML files and
understand what is being built, for whom, on what data model, and how it
behaves at runtime — without reading any code.

---

## SPRINT 1 — Backend foundation

> **Status:** `[ ]` · **Skill:** none yet (no domain logic to review)
> **Depends on:** Sprint 0 · **Parallel with:** Sprint 2, Sprint 3

### Goal
A running FastAPI service with PostgreSQL, migrations, CI, and a health
check — and nothing domain-specific in it.

### Tasks

- [ ] Create `backend/` — FastAPI + SQLAlchemy 2.x + Alembic project structure
      (`TODO.md` → Backend Technology Stack, Product Engineering Phase 1).
- [ ] `app/core/config.py` — env-driven settings via `pydantic-settings`.
- [ ] `.env.example` at repo root — documented shape, no real secrets.
      **Does not exist today.**
- [ ] `app/db/session.py` — engine, session factory, `get_db` dependency,
      explicit transaction boundaries.
- [ ] `app/db/base.py` — `DeclarativeBase`, constraint naming convention.
- [ ] Alembic initialised, first migration, `env.py` wired to app settings.
- [ ] Structured JSON logging + request correlation IDs (no PHI, no
      credentials, no session tokens).
- [ ] `/health` and `/ready` — must not leak version or dependency detail to
      unauthenticated callers.
- [ ] Global exception handler → **stable machine-readable error codes**, no
      stack traces leaked.
- [ ] `infra/compose.yaml` — `backend` + `db` + named volume.
- [ ] `backend/Dockerfile` — slim image, **non-root user**, healthcheck.
- [ ] `pytest` + `ruff` + `mypy --strict` wired up.
- [ ] `.github/workflows/ci.yml` — ruff, mypy, pytest, frontend lint/build.
      **`.github/` does not exist today.**
- [ ] `app/services/`, `app/repositories/`, `app/api/v1/`, `app/models/`,
      `app/schemas/` package skeletons with docstring-level scope only.

### Exit criteria

- [ ] `docker compose up` gives a healthy API + Postgres on one command.
- [ ] `ruff check .` and `mypy app` pass clean.
- [ ] `pytest` runs (even if few tests) against **real PostgreSQL**, not
      SQLite.
- [ ] CI is green on a push.
- [ ] Every error response is a **code**, never prose — this is the contract
      the i18n layer depends on.
- [ ] The container runs as a non-root user; Postgres is not exposed to the LAN.

### Watch for
Getting the transaction boundary wrong now is expensive later — the atomic
checkout in Sprint 6 depends on it.

---

## SPRINT 2 — Frontend foundation

> **Status:** `[ ]` · **Skill:** none yet
> **Depends on:** Sprint 0 · **Parallel with:** Sprint 1, Sprint 3

### Goal
The frontend stops being a static prototype: a typed API client, a server
state layer, shared domain types, and a shared state vocabulary.

### Tasks

- [ ] `src/lib/api/` — typed HTTP client: base URL, error normalisation,
      auth header, **`Idempotency-Key` support**, CSRF handling.
- [ ] `src/types/` — shared domain types replacing the **254 page-local type
      aliases across 138 files**. Tracked against the Pydantic schemas, not
      hand-written twice.
      **Prerequisite for the frontend↔backend contract — do it now, not as a
      later cleanup.**
- [ ] `src/lib/query/` — TanStack Query client + defaults + error boundary.
- [ ] `src/store/` — cart store + UI store. **No server entities here.**
- [ ] `src/lib/db/` — Dexie schema + versioned migrations (even if the
      offline features land in Sprint 7 — the schema must be versioned from
      day one).
- [ ] `src/components/states/` — `LoadingState`, `EmptyState`, `ErrorState`,
      `PermissionDeniedState`, `OfflineState`, `StaleDataBanner`,
      `PendingSyncBadge`.
- [ ] `ErrorBoundary` at route-group level.
- [ ] `src/app/manifest.ts`, `robots.ts`, `sitemap.ts`.
- [ ] `loading.tsx` / `error.tsx` / `not-found.tsx` where useful.
- [ ] Decide the UI-kit story — `components.json` + the `shadcn` dependency
      exist but **zero shadcn components were added**; `src/components/ui/`
      holds 4 hand-rolled files. Either commit to adding shadcn primitives or
      remove the misleading dependency and config.

### Exit criteria

- [ ] One page (e.g. inventory categories) reads real data from the API
      through TanStack Query, with loading / empty / error states rendering
      from `src/components/states/`.
- [ ] No page declares its own domain type — the shared `src/types/` covers
      the modules wired so far.
- [ ] `npm run lint && npm run build` pass.
- [ ] The ownership rule is documented: **TanStack Query = online server
      state · Dexie = durable offline copy + outbox · Redux/Zustand =
      transient UI state only.**

---

## SPRINT 3 — i18n foundation (English + Bangla)

> **Status:** `[ ]` · **Skill:** `i18n-bangla` (steps 1–6, 11)
> **Depends on:** Sprint 0 · **Parallel with:** Sprint 1, Sprint 2
> **Should finish before:** Sprint 6

### Goal
The app can render in English or Bangla, with locale-aware formatting and a
switcher — so no later sprint builds a screen with hardcoded strings.

### Tasks

- [ ] Install `next-intl`. Add `src/i18n/`: `routing.ts` (`['en','bn']`,
      default `'en'`), `request.ts`, `navigation.ts`, `messages/en.json`,
      `messages/bn.json`.
- [ ] `src/middleware.ts` — detect locale, redirect `/` → `/en` or `/bn` from
      cookie / `Accept-Language`.
- [ ] `src/app/[locale]/` route segment (or agreed alternative — decide and
      record it).
- [ ] Dynamic `<html lang>` (currently hardcoded `lang="en"` at
      `src/app/layout.tsx:51`). Both locales are **LTR** — `dir="ltr"`.
- [ ] `src/lib/locale.ts` — locale resolution (cookie → user preference →
      session → default) + `formatCurrency` / `formatNumber` / `formatDate`.
- [ ] Replace the hardcoded `"en-US"`/`USD` in `src/lib/format.ts`.
      **114 call sites across 28 files** — one mechanical pass, then a review.
      Currency becomes **BDT**. Verify Bangla digit/grouping output.
- [ ] `src/components/i18n/language-switcher.tsx` in the header, cookie
      persistence, works offline.
- [ ] Bangla webfont (self-hosted, subset) wired into Tailwind 4 `@theme`.
      **All three current fonts are `subsets: ["latin"]` — there is no
      Bangla-capable font in the project.**
- [ ] Extract strings from the modules wired so far into `en.json`.
- [ ] `en`/`bn` key-parity CI check + hardcoded-string lint.

### Exit criteria

- [ ] Switching to Bangla updates the UI without a full page reload.
- [ ] The choice survives a reload, and survives a reload **with no network**.
- [ ] No tofu glyphs anywhere; no clipped or overlapping Bangla text.
- [ ] Currency renders as BDT in both locales; numbers use the agreed
      grouping; dates show Bengali month names in `bn`.
- [ ] CI **fails** when a key is removed from `bn.json` — the check is proven
      to work by deliberately breaking it once.
- [ ] No hardcoded user-facing string in any file touched by this sprint.

### Watch for
Bangla text is taller than English. Every table row, button, and badge will
need height and line-height adjustment later — budget for a **layout pass per
module**, not a text swap.

---

## SPRINT 4 — Authentication & RBAC

> **Status:** `[ ]` · **Skill:** `security-review` (§2 auth, §3 RBAC) — **full review required**
> **Depends on:** Sprint 1, Sprint 2, Sprint 3

### Goal
Real authentication with server-side session enforcement, and a permission
model that matches the user stories from Sprint 0.

### Backend

- [ ] `staff_members`, `roles`, `permissions`, `staff_roles`,
      `role_permissions` models + migrations.
- [ ] `staff_members.language` (`VARCHAR(5)`, default `'en'`, CHECK
      `('en','bn')`).
- [ ] Argon2id password hashing. Login / logout / session rotation.
- [ ] Opaque server-side sessions in PostgreSQL; **hashed token storage**;
      HttpOnly + Secure + SameSite cookies.
- [ ] Inactivity timeout + absolute session expiry.
- [ ] CSRF protection for cookie-authenticated state-changing requests.
- [ ] Origin/Referer validation on state-changing requests.
- [ ] CORS allowlist — explicit origins only; never `*`; never reflect an
      arbitrary `Origin` with credentials enabled.
- [ ] Login rate limiting + `login_attempts` audit.
- [ ] Owner/admin bootstrap flow — **no hardcoded password in source
      control**.
- [ ] `app/core/permissions.py` — `require_permission("sales.create")`
      dependency, enforced on every protected route.
- [ ] Permission set reconciled with Sprint 0 — add `prescriptions.*` and
      `dispensing.*`, remove unused, resolve the two orphaned permissions.
- [ ] Audit events for auth + permission changes.
- [ ] TOTP 2FA (`staff_2fa`) if the threat model requires it.

### Frontend

- [ ] Login / register / forgot-password pages → real API.
- [ ] Session cookie handling, protected route guard, logout, session-expiry
      redirect (cart preserved).
- [ ] Permission-aware nav — `nav-data.ts` currently carries **no permission
      keys**, so nav cannot be role-filtered. Add the linkage.
- [ ] `src/components/staff/permission-data.ts` reconciled with the backend
      permission codes.

### Exit criteria

- [ ] **RBAC is enforced server-side.** Verified by a test that a request
      without the permission gets **403** — not by the button being hidden.
- [ ] Denied access returns 403, not a 404 used to hide existence (except
      where deliberately hiding PHI existence — then say so explicitly).
- [ ] A cashier **cannot** read a prescription's clinical notes, even with a
      valid session.
- [ ] No password, hash, or token appears in any response schema.
- [ ] `security-review` run — **no open Critical/High findings**, verdict
      stated as PASS.
- [ ] `npm run lint && npm run build` and `ruff check . && mypy app && pytest`
      pass.

---

## SPRINT 5 — Catalogue & inventory reads

> **Status:** `[ ]` · **Skill:** `security-review` (if attachments/import are added)
> **Depends on:** Sprint 4

### Goal
The medicine catalogue and stock levels exist, are queryable, and the ledger
that tracks stock movement is append-only and correct.

### Tasks

- [ ] Core models: `pharmacy_profile`, `business_settings`, `tax_rules`,
      `payment_methods`, `number_sequences`, `locations`.
- [ ] Catalogue models: `categories`, `brands`, `units`, `medicine_forms`,
      `manufacturers`, `medicines`, `medicine_barcodes`,
      `medicine_unit_conversions`.
- [ ] `medicine_batches` — **batch number is not globally unique**; composite
      uniqueness rule.
- [ ] `stock_levels` — unique on `(batch_id, location_id)`, no-negative
      enforcement.
- [ ] `stock_movements` — **append-only ledger**. Correct with a reversing
      movement; never edit or delete a posted row.
- [ ] `number_sequences` — server-side sequential business codes via a
      transactional counter.
- [ ] Inventory list / detail / filter APIs — barcode lookup, expiry windows.
- [ ] Idempotent, versioned seed scripts for reference data.
- [ ] Catalogue import (CSV/Excel) with validation + **dry-run preview**.
- [ ] Frontend: wire the inventory modules (categories, brands, units,
      medicines, stock, batches, expiry, barcodes) to real data.
- [ ] Extract those modules' strings into `en.json` / `bn.json`.

### Exit criteria

- [ ] A medicine's stock can be traced to a sequence of `stock_movements`.
- [ ] `stock_levels` cannot go negative — proven by a test.
- [ ] Editing a posted stock movement is **impossible at the DB level**, not
      just by convention.
- [ ] Barcode lookup returns the correct batch.
- [ ] Import with a bad row fails validation and writes nothing.
- [ ] All wired inventory screens render in Bangla without clipping.

---

## SPRINT 6 — Online POS vertical slice ★ CRITICAL PATH ★

> **Status:** `[ ]` · **Skill:** `pos-checkout` (all 9 steps) + `security-review`
> **Depends on:** Sprint 5
> **Highest-risk work in the project.**

### Goal
A sale can be completed end to end, correctly, atomically, and provably
under concurrency — with a receipt.

### Backend

- [ ] `sales`, `sale_items`, `sale_payments` models.
- [ ] Server-side price / tax / discount recalculation.
      **Never trust a client-sent total, price, or discount.**
- [ ] `app/services/pricing.py` — tax, discount (line + invoice), rounding,
      totals.
- [ ] `app/services/fefo.py` — batch suggestion, expiry rules, authorised
      override.
- [ ] `app/services/stock.py` — ledger writes, balance projection, no-negative
      enforcement.
- [ ] `app/services/checkout.py` — the atomic transaction.
- [ ] Cart validation API (`POST /api/v1/sales/validate`) — medicine, batch,
      expiry, unit conversion, quantity. Expired batch → distinct error code.
- [ ] **Transactional checkout:** sale + items + payments + stock movements +
      stock levels + customer ledger + cash movement + audit event — all
      commit or all roll back.
- [ ] Row-level locking / atomic conditional update on stock — **no
      oversell**.
- [ ] `Idempotency-Key` support on checkout and payments. Retry with the same
      key returns the original sale.
- [ ] `app/services/numbering.py` — server-allocated business numbers
      (`SAL-2026-000001`).

### Frontend

- [ ] `src/store/` cart store — lines, batch selection, quantity, discount.
- [ ] Barcode scanner input + instant lookup.
- [ ] Batch picker with FEFO default ordering + expiry visibility.
- [ ] Server-authoritative checkout with an idempotency key; retry-safe.
- [ ] Payment dialog — multiple methods, change calculation (server-verified).
- [ ] Receipt + invoice rendering — A4 and thermal print layouts.
- [ ] Extract POS strings into `en.json` / `bn.json`; translate the receipt
      template.

### Tests (required, not optional)

- [ ] **Rollback test** — failure in the last step leaves zero rows.
- [ ] **Concurrency test** — two simultaneous checkouts for the last unit
      result in exactly one success.
- [ ] **Idempotency test** — one sale per key.
- [ ] **Tamper test** — a client-sent price does not change the returned
      total.
- [ ] **Expiry test** — an expired batch is rejected with a distinct code.
- [ ] **Receipt test** — receipt total == server total == ledger total.

### Exit criteria

- [ ] All six tests above exist and pass.
- [ ] The receipt total equals the server total equals the ledger total.
- [ ] A provisional receipt is **visibly distinct** from a final one.
- [ ] The sale works in Bangla, and the printed receipt fits the paper width
      in both locales.
- [ ] `pos-checkout` Success criteria pass end to end.
- [ ] `security-review` — no open Critical/High findings.

### Watch for
This is the sprint where the three failure modes that matter live. Do not
accept "unlikely" — they must be **provably impossible**. If a test cannot be
written for a rule, the rule is not implemented.

---

## SPRINT 7 — Offline POS & synchronization

> **Status:** `[ ]` · **Skill:** `offline-sync` (all 10 steps) + `security-review` (§7)
> **Depends on:** Sprint 6 · **Parallel with:** Sprint 8

### Goal
The pharmacy keeps selling when the network drops — without overselling,
without duplicate sales, and without losing a sale.

### Backend

- [ ] `devices` table + registration / approval / revocation endpoints.
- [ ] Device credential — **not** a browser fingerprint. `device_key_hash`.
- [ ] `sync_operations`, `sync_cursors` + endpoints (`POST /sync/push`,
      `GET /sync/pull`, `GET /sync/status`).
- [ ] Idempotent operation processing — store processed operation IDs, return
      the previous result on retry.
- [ ] `payload_hash` check — a duplicated hash with a different payload is a
      conflict, not a silent overwrite.
- [ ] Revocation → sync denied immediately, local purge instructed, revocation
      audited.
- [ ] Bounded per-device offline stock allowance (per the Sprint 0 decision).

### Frontend

- [ ] Service worker — app-shell caching, **explicit** update flow, no silent
      swap during a sale, never treat a cached response as proof of a write.
- [ ] IndexedDB stores — `app_meta`, `medicines`, `batches`,
      `stock_snapshots`, `customers`, `user_permissions`,
      `pending_operations`, `sync_conflicts`, `local_sales`.
- [ ] **Precache the `en` + `bn` message bundles** — an offline device must
      still render Bangla. Store the active locale in `app_meta`; invalidate
      the bundle on language switch.
- [ ] Outbox — client-generated UUIDs before the first network request,
      immutable payload, **same idempotency key on every retry**.
- [ ] Offline checkout on registered devices; provisional receipts.
- [ ] Server invoice-number assignment after sync.
- [ ] Conflict / retry review UI; per-operation pending / synced / failed /
      conflict status.
- [ ] Sync on app open / foreground — not only Background Sync.
- [ ] `manifest.json`, icons, install prompt.
- [ ] Pending / failed / conflicted counts visible; a stuck operation becomes
      visible rather than retrying forever.

### Tests (required)

- [ ] Unregistered device cannot push.
- [ ] Revoked device is rejected on its next sync attempt.
- [ ] Same operation pushed twice → one server-side effect, two identical
      acks.
- [ ] Partial batch failure does not lose successfully applied operations.
- [ ] A pending sale survives a schema upgrade.
- [ ] The stock-conflict policy is enforced **with a test**.
- [ ] The offline shell loads with the network down.
- [ ] An update during a sale does not break the sale.

### Exit criteria

- [ ] All eight tests pass.
- [ ] **No offline path produces something that looks like a final invoice.**
- [ ] Post-sync, the sale shows the server's final number.
- [ ] Conflicts are routed to review — **never auto-resolved**.
- [ ] `offline-sync` Success criteria pass.
- [ ] `security-review` §7 — idempotency verified **end to end** (client key →
      server check → stored result), not just the header being sent.

---

## SPRINT 8 — Customers, purchasing, prescriptions

> **Status:** `[ ]` · **Skill:** `security-review` (§4 PHI, §3 RBAC) — required for prescriptions
> **Depends on:** Sprint 6 · **Parallel with:** Sprint 7

### Goal
The pharmacy can receive stock from suppliers, serve customers, and handle
prescriptions — with clinical data protected by role.

### Customers

- [ ] `customer_groups`, `customers` (walk-in customer config),
      `customer_transactions`.
- [ ] Customer credit handling (if enabled in Sprint 0).
- [ ] Frontend: customer modules wired + strings extracted.

### Purchasing

- [ ] `suppliers`, `purchase_orders` (+items).
- [ ] `purchases` (+items), `goods_receipts` (+items → **creates batches**).
- [ ] `purchase_returns` (+items).
- [ ] `stock_adjustments` (+items), `stock_transfers` (+items), stock counts.
- [ ] Frontend: purchasing modules wired + strings extracted.

### Prescriptions

- [ ] `prescriptions` (+items), `dispensings` (+items).
- [ ] Clinical notes **role-restricted** — a separate permission from general
      prescription access.
- [ ] Attachments stored **outside the public web root**; access logged.
- [ ] Dispensing linked to sale where applicable.
- [ ] Frontend: prescription modules wired + strings extracted.

### Exit criteria

- [ ] A cashier with a valid session **cannot** read clinical notes.
- [ ] Prescription attachments are unreachable without an authorization
      check — verified by a test, not by inspection.
- [ ] A goods receipt creates the right batches and the right stock movements.
- [ ] A purchase return restocks only when approved.
- [ ] `security-review` §4 — no PHI in logs, URLs, or client storage beyond
      the documented minimum.

---

## SPRINT 9 — Finance & reporting

> **Status:** `[ ]` · **Skill:** `security-review` (§5 money integrity)
> **Depends on:** Sprint 7, Sprint 8

### Goal
The pharmacy can see its cash, its ledgers, and its profit — and the numbers
are provably right.

### Tasks

- [ ] `cash_registers`, `cash_register_sessions`, `cash_movements`.
- [ ] `expenses`, `income_entries`, `financial_transactions`.
- [ ] Supplier / customer balances reconciled with their ledgers.
- [ ] Report APIs — sales, purchases, inventory, expiry, tax, customers,
      profit & loss.
- [ ] PostgreSQL views for the first report set.
- [ ] **COGS from `unit_cost_snapshot`** — never from current purchase price.
- [ ] `notifications` + `notification_recipients` + notification triggers.
- [ ] Frontend: finance and all 7 report modules wired + strings extracted.

### Exit criteria

- [ ] Every report is verified against **hand-prepared example numbers** —
      not just "it returns rows".
- [ ] COGS matches the cost snapshot taken at sale time, even after the
      purchase price changes.
- [ ] Cash register open/close reconciles.
- [ ] Every report is correct in **both locales**, including Bangla numerals
      and date formats.

---

## SPRINT 10 — Production hardening

> **Status:** `[ ]` · **Skill:** `security-review` (full)
> **Depends on:** Sprint 9

### Goal
The system is safe to run in a real pharmacy for a real week.

### Tasks

- [ ] Automated encrypted `pg_dump` backups + rotation + off-device copy.
- [ ] **Restore drill** — a backup never restored is not a backup.
- [ ] Backup encryption key management — where the key lives, who holds it,
      how it is rotated.
- [ ] Dependency + container image update policy.
- [ ] Audit-log integrity — append-only at **both** app and DB permission
      level.
- [ ] Performance testing on invoice and report queries.
- [ ] Printer compatibility testing (A4 + thermal widths).
- [ ] Migration / upgrade runbook — backup → migrate → health check →
      rollback path. **Never auto-apply breaking updates while a terminal has
      unsynced sales.**
- [ ] **CSP review** — `next.config.ts` sets `script-src 'self'
      'unsafe-inline'` in **production** and `connect-src 'self'` in
      production, which breaks once the API is on another origin. Re-check
      every phase that touched `next.config.ts`.
- [ ] Installation guide + staff user guide.
- [ ] Full security checklist — **no open Critical/High**.
- [ ] Bangla translation sign-off by a native reviewer.
- [ ] Bangla font + layout verified on the pharmacy's **actual** Windows and
      Android devices.

### Exit criteria

- [ ] A backup was restored successfully on a clean machine.
- [ ] The upgrade runbook was rehearsed on staging, including a rollback.
- [ ] `security-review` returns **PASS** with no open Critical or High.
- [ ] The CSP has no wildcard and no production `unsafe-eval`; the API origin
      is explicitly allowed.
- [ ] The staff guide is written in Bangla and English.

---

## SPRINT 11 — Pilot deployment

> **Status:** `[ ]` · **Skill:** `security-review` (regression)
> **Depends on:** Sprint 10

### Goal
The pharmacy runs on it for real, and the feedback loop closes.

### Tasks

- [ ] Deploy to the pilot pharmacy's server.
- [ ] Seed the real medicine catalogue (import path from Sprint 5).
- [ ] Register and approve the offline-capable devices.
- [ ] Train staff — in the language they will actually use.
- [ ] Pilot run with daily reconciliation of cash and stock.
- [ ] Feedback triage → backlog.
- [ ] Regression `security-review` after any pilot-driven code change.

### Exit criteria

- [ ] A full day of trading with no unexplained stock discrepancy.
- [ ] Every sale reconciles between receipt, ledger, and cash register.
- [ ] Staff complete a sale without help, in Bangla.
- [ ] Zero unsynced operations left pending at end of day.
- [ ] Feedback captured and triaged, not just collected.

---

## Risk register

| Risk | Sprint | Mitigation | Blocked if unmitigated |
| --- | --- | --- | --- |
| Overselling stock offline | 0, 7 | Decide the allowance policy; enforce with a test | Sprint 7 exit |
| Duplicate sale / payment from retry | 1, 6 | Idempotency keys on the server from day one | Sprint 6 exit |
| Partial transaction | 6 | One transaction; rollback test | Sprint 6 exit |
| Money float errors | 1, 6 | Server is always the authority; `NUMERIC` money | Sprint 6 exit |
| Client-trusted totals | 6 | Recalculate server-side; tamper test | Sprint 6 exit |
| Offline invoice numbering | 7 | Provisional locally; final from server | Sprint 7 exit |
| Sensitive data in browser storage | 4, 7 | Minimal caching; purge on revocation | Sprint 10 exit |
| CSRF on cookie auth | 4 | Not yet planned anywhere — add before Sprint 4 ships | Sprint 4 exit |
| PHI leakage via response schemas | 4, 8 | Explicit field lists only | Sprint 8 exit |
| CSP weakened | 2, 3, 7, 10 | Re-check `next.config.ts` each phase | Sprint 10 exit |
| Unreviewed machine translation | 3, 10 | Native review before the pilot | Sprint 11 exit |
| Backup never restored | 10 | Restore drill on a clean machine | Sprint 11 exit |
| No prescription permissions exist | 0, 4 | Extend the permission set before RBAC is built | Sprint 4 exit |
| Bangla text breaks layouts | 3 | Layout pass per module, not a text swap | Sprint 9 exit |
| Catalogue entry volume is impractical | 0, 5 | CSV/Excel import with dry-run | Sprint 5 exit |
| No Bangla-capable font exists | 0, 3 | Self-host a Bangla webfont | Sprint 3 exit |

---

## Sprint-to-skill map

| Sprint | Skills that must pass |
| --- | --- |
| 0 | — (decisions) |
| 1 | — (no domain logic yet) |
| 2 | — (no domain logic yet) |
| 3 | `i18n-bangla` |
| 4 | `security-review` (§2, §3) |
| 5 | `security-review` (if import/attachments added) |
| 6 | `pos-checkout` + `security-review` (§5) |
| 7 | `offline-sync` + `security-review` (§7) |
| 8 | `security-review` (§3, §4) |
| 9 | `security-review` (§5) |
| 10 | `security-review` (full) |
| 11 | `security-review` (regression) |

---

## Global rules that apply to every sprint

- [ ] The relevant **skill's Success criteria** pass.
- [ ] The relevant **user story's acceptance criteria** pass
      (`Todo/user-stories.html`).
- [ ] `security-review` run if the change touches auth, RBAC, prescriptions,
      payments, stock, sync, uploads, or settings.
- [ ] Lint, type-check, and tests pass (`npm run lint && npm run build`,
      `ruff check . && mypy app && pytest`).
- [ ] New user-facing strings exist in **both** `en.json` and `bn.json`, and
      render correctly in Bangla — layout, not just text.
- [ ] New API responses return **codes**, not display strings.
- [ ] Money and stock paths are **atomic**, with the relevant concurrency /
      idempotency / rollback test.
- [ ] No PHI, secret, or credential in logs, client storage, or the repo.
- [ ] Schema changes are reflected in `Todo/database-erd.html`; role and
      permission changes in `Todo/user-stories.html`; flow changes in
      `Todo/data-flow-diagram.html`.
- [ ] `TODO.md` updated — items checked off, new work discovered.
- [ ] The verification commands actually run are reported, **including
      failures**. Don't claim a green build you didn't run.
