# TODO

## Frontend Technology Stack
- Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn/ui
- TanStack Query, Redux Toolkit, Dexie, Zod, next-intl (to be added)

## Backend Technology Stack
- FastAPI, SQLAlchemy 2.x (async), Alembic, PostgreSQL 16
- Docker, Redis/Celery only if a real need appears

## Product Engineering To-Do List
- [x] 1. Project Feature Planning
- [x] 2. Database Planning
- [x] 3. Create the Frontend Design System
- [x] 4. Resolve open decisions (spec §12, DEC-1..DEC-18) — recorded in `docs/decisions.md`; DEC-2 and DEC-7's rate remain provisional pending the pilot pharmacy
- [x] 5. Finalise ERD, data dictionary and API contracts — `docs/database-erd.html` (interactive ERD, 69 tables), `docs/data-dictionary.md` (every column typed and constrained), `docs/api-contracts.md` (every endpoint plus the error-code registry)

## Backend To-Do List
- [x] 1. Set Up the Backend Project Structure
- [x] 2. Populate `backend/requirements.txt` — runtime pins in `requirements.txt`, dev/test pins in `requirements-dev.txt`; installed and verified on Python 3.14
- [x] 3. Configure Docker for the Backend — `backend/docker/` holds the `Dockerfile` (`python:3.14-slim`, non-root uid 10001), `compose.yaml` (`db` = `postgres:16-alpine` with no published port; `api` published on loopback only), `.env.example` (placeholders only) and `backup/{backup,restore}.sh`. Stack built and booted: both containers healthy, Alembic connects to PostgreSQL, dump/restore round-trip verified. Reverse proxy and frontend compose arrive with the frontend Docker step
- [x] 4. Phase 1 — Backend foundation: settings from env, PostgreSQL + first Alembic migration, structured logging, health/readiness, pytest and CI
  - **Settings from env** — `backend/app/config.py` rewritten as composable `pydantic-settings` sections (`AppSettings`, `DatabaseSettings`, `SecuritySettings`, `CorsSettings`, `LoggingSettings`). The JWT configuration is gone: sessions are opaque server-side tokens, so `SECRET` guards the session store instead of signing one. No setting has a default secret; a missing `SECRET` or `DATABASE_PASSWORD` is a startup error. `SESSION_COOKIE_SECURE` is forced on when `APP_ENV=production`.
  - **PostgreSQL + first Alembic migration** — `backend/alembic/versions/0001_initial_schema.py` creates the four self-contained Config tables (`pharmacy_profile`, `business_settings`, `locations`, `number_sequences`) with the naming convention, `CHECK` constraints and partial unique indexes the data dictionary specifies, and seeds them per database-planning §6 (1 pharmacy profile, 1 business settings, 1 default location, 18 number sequences). `alembic/env.py` imports every model, so `alembic check` is clean and stays clean. `audit_logs` is deferred to Phase 2 because it foreign-keys `staff_members` and `devices`.
  - **Structured logging** — `backend/app/core/logging.py` (structlog, one JSON object per line, `ContextVar`-bound correlation ID and actor ID) plus `backend/app/core/middleware.py` (`X-Correlation-ID` in and out, security headers on every response). A redaction layer strips sensitive keys from every log payload, so no PHI reaches the log store.
  - **Health/readiness** — `GET /api/v1/health` (liveness) and `GET /api/v1/readiness` (dependency check, `503` naming the failing dependency with no credentials). Both public. Verified live against PostgreSQL.
  - **Errors** — `backend/app/core/errors.py` holds the error-code registry; every non-2xx response uses the one envelope `{error:{code,message,params,details}}`. No stack traces, no echoed user input.
  - **pytest** — 55 tests across `tests/test_config.py`, `test_logging.py`, `test_errors.py`, `test_health.py`, all passing. Integration tests run against real PostgreSQL (never SQLite) on a separate `bunotiq_pos_test` database, each inside a rolled-back transaction.
  - **CI** — `.github/workflows/backend.yml`: a lint job (ruff check, ruff format --check, mypy strict), a test job against a `postgres:16` service container, and a migrations job that upgrades from a clean database, runs `alembic check`, downgrades to base, upgrades again and asserts the seed counts.
  - **Tooling** — `backend/pyproject.toml` pins the ruff and mypy configuration so CI and a local run agree. `backend/docker/` no longer references the removed JWT variables; the Dockerfile healthcheck probes `/api/v1/health`.
  - Verified: ruff clean, ruff format clean, mypy strict clean, 55/55 tests passing, migration round-trip clean against PostgreSQL 18, API probed live (health, readiness, 404, 405, CORS allowlist, correlation-ID echo).
- [x] 5. Phase 2 — Auth & access: staff model, Argon2id, server-side sessions (replace the JWT config), roles and permissions, server-enforced RBAC, device registration and approval
  - **Permission catalogue** — `backend/app/core/permissions.py` is the single source of truth: 61 permissions in 14 dotted snake_case groups (`inventory.*`, `sales.*`, `purchases.*`, `customers.*`, `finance.*`, `reports.*`, `settings.*`, `prescriptions.*`, `dashboard.*`, `stock.*`, `devices.*`, `audit_logs.*`, `notifications.*`, `help.*`), plus the five system roles and their permission sets. The Administrator holds all 61, so the "All Access" tag on the Roles page is finally true. `backend/app/core/permission_aliases.py` maps the ~80 camelCase names in the old contract onto the canonical keys, so `api-contracts.md` and the code cannot disagree.
  - **Staff model** — `backend/app/models/` gains twelve tables transcribed column-for-column from the data dictionary: `staff_members`, `roles`, `permissions`, `staff_roles`, `role_permissions`, `staff_sessions`, `login_attempts`, `staff_2fa`, `devices`, `audit_logs`, `security_events` and `staff_password_resets`. Soft delete (`deleted_at`), a unique partial index on live e-mail, and a `CHECK`-constrained status (`active`/`inactive`/`disabled`) per §4 and §13.
  - **Migration `0002_auth_and_access`** — creates the twelve tables in dependency order, seeds 61 permissions, 5 roles and 155 role-permission grants idempotently, and installs the `bunotiq_append_only()` trigger that raises on `UPDATE`/`DELETE` against `audit_logs` and `security_events` (F-127). No staff row is seeded: the owner is created by the CLI, so no hardcoded password ever reaches source control (F-84). `alembic check` is clean and the downgrade/upgrade round-trip works.
  - **Passwords and tokens** — `backend/app/core/passwords.py` hashes with Argon2id (argon2-cffi, 64 MiB, 3 passes) and enforces the configured length/uppercase/digit/special policy. `backend/app/core/crypto.py` mints opaque tokens with `secrets`, stores only their SHA-256 hash, compares in constant time, and seals the TOTP secret with Fernet (key derived from `SECRET` via PBKDF2-HMAC-SHA256). No password hash, TOTP secret, recovery code or device key is ever returned by an endpoint.
  - **Sessions** — opaque server-side sessions in PostgreSQL: the raw token lives only in an `HttpOnly` cookie, the database holds the hash. A 30-minute idle timeout and a 720-minute absolute timeout are enforced server-side; `last_seen_at` is refreshed at most once a minute so a request does not write a row. Logout deletes the row — clearing a cookie is not logout. Sessions are revoked on role change, disable, password change and 2FA enrolment.
  - **Server-enforced RBAC** — `backend/app/dependencies/auth.py` resolves the session, the staff member and the effective permission set **on every request** (never cached in the session), so a role-permission toggle takes effect on the next request (F-83). `RequirePermission(key)` is a dependency factory that raises at import time on a key that is not in the catalogue, so a typo becomes a startup failure rather than a silent hole. Denials are `403 permission.denied`; clinical notes are `403 permission.phi_denied` (DEC-9 — Pharmacist and Administrator only). Mutations on cookie-authenticated routes require a double-submit `X-CSRF-Token`.
  - **Endpoints** — `backend/app/api/routers/` adds `auth.py` (login, logout, session, password forgot/reset, 2FA enrol/verify/disable), `staff.py` (administration plus self-service profile and password), `roles.py` (roles, permissions, full-set permission PUT), `devices.py` (register, list, approve, revoke) and `audit.py` (the audit trail). `GET /staff/me` lets a member read their own profile but never their own roles.
  - **Owner bootstrap** — `python -m app.cli create-owner` prompts for a password (or reads `BUNOTIQ_OWNER_PASSWORD`), validates the policy, and creates the owner with the Administrator role. It is idempotent and refuses a second owner. `python -m app.cli issue-reset-token <identifier>` mints a reset token, because v1 has no SMTP. `POST /auth/password/forgot` always answers `200` and never reveals whether an account exists.
  - **Rate limiting** — `backend/app/services/rate_limit_service.py` counts `login_attempts` per identifier; at 5 attempts the account backs off for 15 minutes and further attempts return `429 auth.rate_limited`. The attempt row is committed before the error is raised, or the lockout would never engage. It is a backoff, not a permanent lockout — the owner can never be locked out of a local install.
  - **Audit trail** — `backend/app/services/audit_service.py` records every permission grant, revoke, staff change, device event and session revocation, with the correlation ID and actor bound from the logging context. Payloads pass through the redaction layer, so clinical notes never reach a row.
  - **pytest** — 310 tests across password strength, crypto, the catalogue and its frontend parity, the auth API, session service, RBAC, CSRF, 2FA, devices, the audit trail, rate limiting, the CLI and the models. Integration tests run against real PostgreSQL, each in a rolled-back transaction, and every test uses unique identifiers because API writes are committed for real.
  - **Docs and CI** — `product-specifications.md` §6 now says 61 permissions in 14 groups, `data-dictionary.md` and `database-erd.html` gain `staff_password_resets` (70 tables, 964 columns, 179 FKs), and `api-contracts.md` §2 carries the canonical catalogue plus the key-mapping table. CI asserts the seed counts (61 permissions, 14 groups, 5 roles, 155 grants, 0 staff, 17 sensitive), that every catalogue key is present in the database, and that the Administrator holds all 61.
  - Verified: ruff clean, ruff format clean, mypy strict clean (61 source files), 310/310 tests passing, `alembic check` clean and the migration round-trip works against PostgreSQL, the seed assertions re-run against a freshly migrated database, and the login → session → logout cycle probed live.
- [x] 6. Phase 3 — Catalogue & inventory reads: categories, brands, units, forms, manufacturers, medicines, barcodes, batches, expiry, stock levels, ledger, seed reference data
  - **Models** — `backend/app/models/` gains twelve tables transcribed column-for-column from the data dictionary: the reference vocabulary (`categories`, `brands`, `units`, `medicine_forms`, `manufacturers`), `tax_rules`, the master (`medicines`, `medicine_barcodes`, `medicine_unit_conversions`), and the stock group (`medicine_batches`, `stock_levels`, `stock_movements`). Money is `NUMERIC(14,2)`, quantities `NUMERIC(14,3)`, rates `NUMERIC(7,4)` — never floats. Uniqueness on a soft-deletable column is a **partial** unique index (`WHERE deleted_at IS NULL`), so a deleted row releases its code. `CHECK` constraints make negative stock and a non-positive conversion factor impossible at the database level (F-34).
  - **Migration `0003_catalogue_and_stock`** — creates the twelve tables in dependency order and seeds the reference data idempotently: 10 categories, 6 brands, 8 units, 8 dosage forms and 7 manufacturers — the **full** sets, not the truncated subsets the frontend ships (api-contracts §3.7). `tax_rules` is created **empty**: DEC-7's rate is provisional pending the pilot pharmacy, and an empty table resolves to zero tax, a valid tested configuration. A plpgsql trigger maintains `medicines.search_text`, a weighted `TSVECTOR` (name A, generic name and code B, strength C) with a GIN index, so the catalogue search is a real full-text index rather than four `ILIKE`s.
  - **`medicine_batches` and the Phase 6 boundary** — `supplier_id`, `purchase_id` and `goods_receipt_item_id` point at the Purchasing group, which arrives in Phase 6. They are plain UUID columns here and the constraints are added there, rather than created now with half-finished references. `stock_movements.reference_id` is likewise a soft reference: the source document lives in another module and the column is the reference that ties them together.
  - **Expiry is computed, never stored** — `status` carries only the manually-set states (`recalled`, `quarantined`) plus `expired` as a cached marker a nightly job writes; `is_expired` is derived from `expiry_date` against the **Asia/Dhaka** business date (spec §4), and `is_sellable` follows from it. A batch is sellable only when it is `active` and unexpired.
  - **Search covers every field the contract names** (F-10) — the name, the generic name, the SKU, the brand and the category. The **barcode** is matched **exactly**, separately from the text search: a scanner sends a code, not a word, so a partial match could sell the wrong thing (F-10).
  - **The generic name and the dosage form never share a field** (F-29) — `generic_name` is the INN name, `form` is the dosage form, and `medicine_forms` is the table that makes the collision impossible to get wrong. The POS today binds the generic name to the dosage form and the inventory page binds it to the INN name.
  - **Three distinct stock figures** — on-hand, reserved and available are served apart, and available is on-hand minus reserved. The reserved column the POS ignores today (F-32) is now served, so the frontend can show it and the POS can honour it.
  - **The ledger is append-only** — `stock_movements` carries `quantity_before` and `quantity_after` on every row, with `CHECK (quantity_after = quantity_before + quantity_delta)`, so the history reconstructs without reference to the projection and cannot contradict itself. A mistake is a correcting movement, not an edit.
  - **Endpoints** — `backend/app/api/routers/catalogue.py` (26 endpoints: the five reference lists with their CRUD, the medicine list and detail, the barcode list, the exact barcode lookup, the batch list and the unit conversions) and `backend/app/api/routers/stock.py` (4 endpoints: the levels projection, the locations, the expiry report and the movement ledger). `GET /api/v1/barcodes/lookup?barcode=` answers the scanner's question in the shape it needs, guarded by `inventory.view_medicines`; the management list stays behind `inventory.barcode_management`.
  - **Server-enforced permissions** — every route resolves its permission set on the request, so a role-permission toggle takes effect on the next request (F-83). `GET /medicines` and `GET /stock` were guarded only by authentication and are now guarded by `inventory.view_medicines` and `stock.view` respectively, as api-contracts §3.1 and §4.1 require.
  - **Money and quantities travel as strings, at the column's own scale** — `12.50` is not `12.5`, and a float would round what the customer pays; a quantity is `20.000` because the shelf holds fractions of a unit. The two are formatted by separate helpers so a `NUMERIC(14,2)` and a `NUMERIC(14,3)` can never be confused.
  - **Append-only trails reference their actors softly** — migration `0004_soft_reference_audit_actors` drops the `ON DELETE SET NULL` foreign keys from `audit_logs` and `security_events` to `staff_members` and `devices`. PostgreSQL implements that referential action as an **UPDATE** on the referencing table, which the append-only trigger forbids, so deleting a staff member was refused outright. The columns are now plain UUIDs — the same treatment `stock_movements.reference_id` already had. An audit row must survive its actor exactly as it was written; nulling the actor would rewrite evidence.
  - **pytest** — 63 new tests across four files: the seeded reference data (the full 10/6/8/8/7 sets, duplicate codes, soft deletes, code release, permission and CSRF enforcement), the medicine master (server-minted codes, the generic name and the form kept apart, the string money, the search over every field including the exact barcode match, pagination and filters), the barcodes and unit conversions (server-wide uniqueness, the primary barcode demotion, value release, per-medicine scoping), and the stock reads (FEFO ordering, computed expiry, the three stock figures, the ledger's balance before and after, and the expiry report). Integration tests run against real PostgreSQL; every test uses unique identifiers, because API writes are committed for real.
  - **Docs** — `api-contracts.md` §3.6 gains the barcode lookup endpoint and §3.7 the missing `PATCH`/`DELETE` rows; `data-dictionary.md` §13.5 and §13.6 record the soft-reference decision and why the append-only guard outranks the foreign key.
  - Verified: ruff clean, ruff format clean, mypy strict clean (82 source files), 387/387 tests passing, `alembic check` clean and the migration round-trip works against PostgreSQL, and the seed counts re-run against a freshly migrated database. The endpoints were then probed **live** against a running uvicorn server: an owner session returning the full 10/6/8/8/7 reference sets and 61 permissions; a cashier session holding only `stock.view` and being refused `permission.denied` on every catalogue route and on the batch list; a medicine created with a server-minted `MED-0001` and a `12.50`/`20.000` string money pair; a barcode attached and matched **exactly**, with a partial match refused `barcode.not_found`; FEFO batches in expiry order with `is_expired` and `is_sellable` derived; on-hand, reserved and available returned as three figures; the ledger carrying its balance before and after; and the expiry report excluding recalled and already-expired batches. The error contract was exercised live too — `unit_conversion.missing` at 422, `reference.duplicate`, `barcode.duplicate` and `conflict.duplicate` at 409, `medicine.not_found` and `batch.not_found` at 404, `auth.csrf_failed` at 403, and a soft delete that keeps the row while releasing its code. The probe data was removed afterwards and the database returned to its seeded state.
- [x] 7. Phase 4 — Online POS slice: search and barcode lookup, FEFO batch selection, cart validation, transactional checkout, payments, stock movements, receipt, idempotency and concurrency tests
  - **Models** — `backend/app/models/` gains the Sales group: `sales`, `sale_items`, `sale_payments`, `sale_returns`, `sale_return_items`, `payment_methods`, `customers`, `customer_groups`, `customer_transactions`, `cash_registers`, `cash_register_sessions` and `cash_movements`. Every money column is `NUMERIC(14,2)` and every quantity `NUMERIC(14,3)` — never floats. The **snapshots** on a sale line (`unit_price`, `unit_cost_snapshot`, `discount_percent`, `tax_rate_snapshot`, `tax_amount`, the medicine name, the batch number and the expiry) are what the receipt renders from, so a later price change cannot rewrite what the customer was told.
  - **Migrations `0005_sales_and_payments` and `0006_batch_override_permission`** — 0005 creates the twelve tables in dependency order and seeds the reference data idempotently: the five tenders (cash, card, mobile wallet, store credit and credit card), two customer groups and one cash register for the default location. `tax_rules` stays **empty** — DEC-7's rate is provisional pending the pilot pharmacy, and an empty table resolves to zero tax, a valid tested configuration. 0006 adds the `sales.batch.override` permission and its three grants: the catalogue grows from 61 keys to 62, and the grants from 155 to 158.
  - **The server is the sole authority on price, discount, tax and totals** (spec §16) — a client-sent price is **ignored and recomputed**, never compared and never accepted, so a tampered client total cannot change the recorded sale (ACC-16). `pricing_service` owns the whole calculation, and the order is fixed: unit price → line discount → tax base → tax → line total → invoice discount → rounding → grand total. Rounding is applied **once**, at the defined point, and the adjustment is recorded in `rounding_amount` so the receipt can show it.
  - **A discount and a tax rate are two different scales** — a discount is a **percentage number** (`10.0000` is 10%, CHECK-constrained to `<= 100`) while a tax rate is a **ratio** (`0.1500` is 15%, CHECK-constrained to `<= 1`). The two meet in exactly one place, `pricing_service.percent_to_ratio`. Reading a discount as a ratio applies a 10% discount as 1000%, which drove the subtotal negative and tripped the `CHECK` on `grand_total` — a real bug, found by the pricing tests and fixed at the single conversion point rather than at each call site.
  - **FEFO, and a line that spans batches** — the batch picker sorts by expiry ascending and offers only batches that are sellable (`status = 'active'` and `expiry_date > today` in **Asia/Dhaka**), stocked at the location and not over-reserved. A line larger than the first batch is **split across batches**, and the receipt shows one line per batch with its own expiry, because the customer is receiving two batches. Naming a batch the FEFO rule would have passed over needs the `sales.batch.override` permission **and** a reason, and it is audited; expired, quarantined and recalled batches are **never** overridable (DEC-5).
  - **The whole checkout is one transaction** — on any failure it rolls back and **zero rows remain** (spec §5.7). The `stock_levels` rows are locked `FOR UPDATE` in a deterministic order, so two terminals cannot both sell the last unit, and the available quantity is checked against the **locked** rows, so the check and the write cannot disagree.
  - **A posted sale is immutable** — the corrections are **new documents against the sale**, never edits of it. An additional tender (`POST /sales/{id}/payments`) settles the balance a cash tender left and **recomputes** `payment_status` from the sum of the tenders on every write. A void (`POST /sales/{id}/void`) marks the sale `voided` and puts the stock back as **reversing** `stock_movements` rows — the reversals are read from the ledger rather than recomputed from the sale lines, because the ledger holds what was actually taken, split across batches. A return (`POST /sales/{id}/returns`) refunds **from the original sale lines' snapshots**, never from today's price (ACC-7), and restock is approved **per item**: an item that is not restocked changes the money but not the stock.
  - **The receipt renders from the server's figures** (spec §5.9) — `GET /sales/{id}` returns the sale with its lines and its tenders, and `GET /sales` is the ledger with the filter set the sales page needs: status, payment status, customer, cashier, location, source and the sale number, plus `from`/`to` as **business dates** in `Asia/Dhaka` rather than UTC days.
  - **Endpoints** — `backend/app/api/routers/sales.py` (7 endpoints: the dry run, the checkout, the ledger, one sale, the tenders, the additional tender, the void and the return) and `backend/app/api/routers/stock.py`'s existing reads. `GET /api/v1/payment-methods` answers the till's question and **"Mixed" and "Online" are not methods** — "Mixed" is a derived display value for a sale with more than one tender; it has no row and is never seeded (DEC-10).
  - **Idempotency** — every mutation carries an `Idempotency-Key`, and a repeat returns the **original** resource with `200`, not a second one with `201`. The checkout, the tender and the return each keep their key in their **own** namespace, because they are different operations (api-contracts §1.6).
  - **pytest** — 125 new tests across six files: the pricing rules (the scale distinction, the discount, the tax resolution, the rounding), the FEFO selection (26 tests: the expiry ordering, the never-sellable states, the reserved stock, the split across batches, the override rules and the `FOR UPDATE` lock), the checkout, the ledger and the tenders (17), the three adjustments (25: the recomputed status, the reversing movements, the refund from the snapshots, the per-item restock and the cash-refund approval), and the concurrency (5: two real sessions in two real transactions racing for the last unit).
  - **Two real bugs found and fixed** — the percentage/ratio scale mismatch above, and a conflation in the batch picker between "this batch is not stocked here" and "this batch's stock is gone". The second one surfaced only under real concurrency: two terminals selling the last unit race there, and the loser found the batch it had named had just been emptied. A sale refused because the shelf is empty is a **shortage**, not a mismatch, and the cashier must be told which.
  - **Docs** — `api-contracts.md` §2.0.1 gains the new permission key, §1.7 the `sale.cash_refund_requires_approval` code, and §5.3-§5.6 the request and response shapes of the three adjustments; `product-specifications.md` §6 gains a "Corrections shipped in Phase 4" section; the permission counts across `data-dictionary.md`, `database-planning.md` and `database-erd.html` go from 61 to 62.
  - Verified: ruff clean, ruff format clean, mypy strict clean (100 source files), 508/508 tests passing, `alembic check` clean and the migration round-trip works against PostgreSQL, and the seed counts re-run against a freshly migrated database (69 permissions, 15 groups, 5 roles, 178 grants, 18 sensitive).
- [x] 8. Phase 5 — Offline POS & sync: PWA shell and service worker, IndexedDB, outbox, push/pull, conflict and retry UI, provisional receipts
  - **Models** — `backend/app/models/sync_operations.py` and `backend/app/models/devices.py` gain the sync group: `sync_operations`, `sync_operation_scopes`, `sync_cursors` and `sync_conflicts`, plus `devices`, `device_users` and `stock_reservations`. A `sync_operation` is **append-only**: it records what the device sent, what the server decided, and the server's own reference — the row is never edited.
  - **Migration `0007_sync_operations_and_scopes`** — creates the tables in dependency order and seeds the **four sync permissions** — `sync.push`, `sync.pull`, `sync.status` and `sync.conflicts` — with their grants. The catalogue grows from 62 keys to **66**, the groups from 14 to **15** (a new `sync` group), and the grants from 158 to **172**.
  - **Partial unique indexes, and why** — the append-only rule and the "exactly one operation per `operation_id`" rule collide: a conflict has to be *recorded*, so the same operation may need several rows. The unique indexes are therefore **partial** — `postgresql_where result_status <> 'conflict'` — so an operation may have several conflict rows but exactly one deciding row. `_find_existing_operation` excludes conflict rows for the same reason, so a conflict never masks the operation's real outcome.
  - **`idempotency_key` is generated once and reused on every retry** (spec §8) — the key is stored with the operation, and a repeat push with the same key returns `already_processed` and the **original** server reference rather than creating a second sale. A **second** line of defence is `local_sale_id`: the sale carries the client's own id, and a duplicate is refused with `conflict.duplicate` even if the key differs.
  - **The server is the sole authority on price, discount, tax and totals** — an offline sale's payload carries what the cashier *saw*, and the server **ignores and recomputes** every money figure, exactly as it does online. The client's `local_grand_total` is never trusted; the server's figure comes back in the `server_reference` and the receipt shows it after the sync.
  - **The payload hash is the conflict detector** — the client computes `sha256:<hex>` over the canonical JSON (sorted keys, tight separators, `ensure_ascii=False`) and the server recomputes it over what it received. A mismatch is a **conflict**, never a silent overwrite.
  - **Device trust** — a device is registered by an owner, bound to a user, and approved before it may operate offline. The push carries `X-Device-Key`; a revoked device is refused with `device.revoked`, and the client then **purges** both its IndexedDB stores and the service worker's caches, because its cache holds data the server no longer trusts it with.
  - **Bounded offline stock (DEC-1)** — a registered device may sell a **limited quantity** while disconnected, reserved **server-side** before the disconnect in `stock_levels.quantity_reserved`. The offline allowance is a server decision, not a client one, so a device cannot sell more stock than it was granted.
  - **Push/pull with per-resource cursors** — `POST /sync/push` takes a batch and answers with **one result per operation**; each operation is processed in **its own transaction**, so one failure does not block the batch. `GET /sync/pull` streams the changes since the client's cursor **per resource type**, and the cursor moves **only after** the client has applied the records — a failed apply re-delivers the same changes, which is the safe direction to fail.
  - **Endpoints** — `backend/app/api/routers/sync.py` (4 endpoints: the push, the pull, the status and the conflicts) and `backend/app/api/routers/devices.py` (the registration, the approval and the revocation). Every response is wrapped in the `DataResponse[T]` envelope, so the client reads one shape everywhere.
  - **Frontend — the PWA shell** — `frontend/public/sw.js` precaches the shell and the static assets and **never** the API (`/api/` is excluded by an explicit prefix rule). The service worker never calls `skipWaiting()` on its own: the app posts a `SKIP_WAITING` message **only** when no sale is in progress, so an update cannot interrupt a transaction mid-flight. `frontend/public/manifest.webmanifest` and the three icons make the app installable.
  - **Frontend — IndexedDB** — `frontend/src/lib/db/` holds a Dexie database with **17 stores**: the reference and catalogue caches, the last-synced batch and stock snapshots, the authorised customer cache, and the four offline stores — `pending_operations` (the outbox), `sync_conflicts`, `local_sales` and `app_meta`. **No PHI beyond the documented minimum is cached**: patient clinical notes, attachments and prescription images are never stored offline (F-110), and no store exists that could hold them.
  - **Frontend — the outbox** — `frontend/src/lib/offline/outbox.ts` enforces the invariants: the operation is written to IndexedDB **before** any network attempt, the `idempotency_key` is generated **once** and reused on every retry, the payload is **immutable** (a correction is a new operation, never a mutation), and an operation is **never** marked synced until the server confirms it. The retry backoff is exponential **with jitter** and **bounded** — after eight attempts the operation stops retrying and becomes visible to staff, so a stuck operation surfaces and never loops forever.
  - **Frontend — the sync engine** — `frontend/src/lib/offline/sync-engine.ts` pushes the outbox in **creation order** in batches of 50, then pulls the six resource types it caches. An unrecognised result status is **not** treated as success: the operation stays in the queue, because "no silent loss" outranks tidiness.
  - **Provisional receipts** — a locally created sale shows *"Pending sync — provisional receipt"* and a **local** reference (`LOC-XXXXXX`), never a server invoice number. After the sync the final invoice number is added and **both** references are kept, so the trail from provisional to final stays auditable. `isProvisional()` is what the UI asks, so a sale can never be presented as completed by accident.
  - **Conflict and retry UI** — `frontend/src/components/offline/conflict-list.tsx` shows every conflicted or rejected operation with its reason, the received time and the payload. The two actions are **retry** (the same idempotency key, so it is safe) and **discard** (explicit and deliberate). A conflict is **never auto-resolved**. `frontend/src/app/(dashboard)/settings/sync/page.tsx` holds the "Sync now" action, the pending list and the conflict review.
  - **Sync on open and on foreground, not only on Background Sync** — `frontend/src/components/offline/sync-provider.tsx` runs a sync when the app opens and again when it returns to the foreground. Background Sync's support varies by browser and OS, so it is an optimisation and never the only path.
  - **i18n** — `frontend/src/lib/i18n/` holds two bundles, `en` and `bn`, with **103 identical keys**, and `scripts/check-message-catalogues.mjs` fails the build when the key sets or the placeholders diverge (`npm run check:messages`). The active locale lives in `app_meta`, so an offline device renders in the staff member's language with **no network and no server round-trip**.
  - **Tests** — 24 backend integration tests in `backend/tests/test_sync_api.py` (against real PostgreSQL: the duplicate push → one server-side effect, the altered `payload_hash` → conflict, the revoked device → the push refused, the partial batch failure → the others applied) and 32 frontend tests in `frontend/tests/` (the offline sale → reconnect → **exactly one** sale, the receipt provisional before the sync and final after it, the outbox **surviving a refresh and a restart**, and the offline device **rendering in Bangla**).
  - **Docs** — `api-contracts.md` gains §13 with the four sync endpoints, the `device.revoked` and `sync.payload_hash_mismatch` codes and the device registration endpoints; `data-dictionary.md` gains the six new tables (70 → 73), the four new permissions (62 → 66) and the new group (14 → 15); `database-planning.md` and `database-erd.html` are updated to match; `product-specifications.md` §8 gains a "Phase 5 shipped" section.
  - Verified: ruff clean, ruff format clean, mypy strict clean, the full backend suite passing, `alembic check` clean, and on the frontend `npm run lint`, `npx tsc --noEmit`, `npm run test` (32/32) and `npm run build` all clean.
- [x] 9. Phase 6 — Customers, purchases, prescriptions: customers and groups, customer ledger, suppliers, POs with lines, GRNs creating batches, purchase returns, prescription line editor, dispensing linked to sale
  - **Scope** — the TODO's scope, and only it. Quotations, stock transfers, stock counts and stock adjustments are **deferred to Phase 7**; settling a purchase balance after posting is deferred too, because it needs the Finance ledger. The POS was rewritten against the API rather than patched, because that is what actually fixes defects #1–#6.
  - **Schema** — `backend/alembic/versions/0008_purchasing_prescriptions.py` adds **14 tables**: `suppliers`, `purchase_orders`, `purchase_order_items`, `purchases`, `purchase_items`, `goods_receipts`, `goods_receipt_items`, `purchase_returns`, `purchase_return_items`, `prescriptions`, `prescription_items`, `dispensings`, `dispensing_items` and `prescription_attachments`. It closes the **Phase 3 → Phase 6 boundary** by adding the three foreign keys `medicine_batches` was missing (`supplier_id`, `purchase_id`, `goods_receipt_item_id`), the mutual link `goods_receipt_items.manufactured_batch_id`, and `sales.prescription_id`. The live schema at head `0008` is **57 tables · 785 columns · 137 foreign keys · 69 permissions in 15 groups · 18 number sequences · 6 customer groups**.
  - **The ledgers are append-only** — `customer_transactions` (which had **no** guard at all) now carries the `bunotiq_append_only()` trigger, and so do `dispensings` and `dispensing_items`.
  - **Customers** — `GET/POST /customers`, `GET/PATCH /customers/{id}`, `GET /customers/{id}/transactions`, `GET/POST/PATCH /customer-groups`, `GET /customer-transactions`. `customer_code` is server-minted (`CUS-{NNNN}`). `current_balance` and `total_purchases` are **derived**, never stored: one grouped aggregate over `customer_transactions` joined onto the page, never a query per customer.
  - **Purchasing** — suppliers, purchase orders (draft → pending_approval → approved → in_transit → received), purchases, goods receipts and purchase returns. **Posting a goods receipt is the moment the batches exist**: one transaction writes the batch, the stock level, the stock movement and the GRN line's `manufactured_batch_id`, or none of them. `payment_status` and `goods_receipt_status` are **independent axes**, so "half paid, half received" is representable.
  - **Prescriptions** — a line editor, the PHI gating (DEC-9), the print payload, the expiry job, attachments and the dispensing transaction. **The four protected fields are absent, not null**: the response omits `patient_age`, `patient_gender`, `clinical_notes` and `diagnosed_condition` entirely when the reader lacks `prescriptions.clinical_notes.view`, so a genuine "no note" and a "note you may not read" cannot be confused.
  - **Dispensing is one transaction** — `POST /prescriptions/{id}/dispensings` calls `sale_service.post_sale()` rather than duplicating it, so the sale, the sale items, the payments, the stock movements, the stock levels, the customer ledger row, the cash movement, the dispensing, the dispensing items and the prescription status updates are written together or not at all. A partial dispense is first-class, and a line split across two batches produces two `sale_items` and two `dispensing_items`.
  - **Two real bugs fixed in the POS backend** — the `sale.prescription_required` check fired for **every** line whose medicine requires a prescription, regardless of an attached prescription, so such a medicine could never be sold; and the CSRF cookie was read under the wrong name (`csrf_token` instead of `bunotiq_csrf`), which rejected **every** authenticated write from the frontend with `403 auth.csrf_failed`.
  - **The POS was rewritten against the API** — the cart line is `{ medicine_id, batch_id, unit_id, quantity }`; the catalogue comes from `GET /medicines`; the customer dropdown holds a **`customer_id`**, so the server resolves the customer's group and applies its rate; the totals are the server's, from `POST /sales/validate` on every cart change, and the hardcoded `TAX_RATE = 0.1` is **deleted**; Enter in the search field resolves a scanned barcode through `GET /barcodes/lookup`; one "post sale" action takes the tender and renders the receipt; and the group discount is **displayed** — the visible proof that the server applied it.
  - **Tests** — **138 backend tests** across five files: `test_customers_api.py` (32 — the minted code, the derived figures, the ledger order, the permission matrix, CSRF), `test_purchases_api.py` (37 — the PO lifecycle, the approval audit row, GRN posting → batch → stock level → movement, `batch.duplicate`, `purchase.receipt_exceeds_ordered`, partial receipt, the three distinct GRN numbers, the two independent status axes, idempotency, rollback-leaves-zero-rows), `test_purchase_returns.py` (25 — the five `reason_code`s, credit-not-before-approval, per-item restock with a positive delta, the four dispositions, approve → completed, reject), `test_prescriptions_api.py` (35 — the line editor, `valid_until`, the PHI gating at three levels, the print payload, the expiry job, the dispensing transaction, the partial dispense, the batch split, the rollback) and `test_attachments.py` (9). The **full suite is 670 tests, all passing**. On the frontend, `tests/phase6-pages.test.tsx` adds 4 tests that run the **real** API client, hooks and pages against a **faked network** — the GRN's three distinct numbers, the two returns pages sharing one vocabulary, and the till rendering the server's group discount — bringing the frontend to **80 tests across 6 files**.
  - **Docs** — `data-dictionary.md` gains §1.1 (what is built: 57 of 70 tables), a corrected §14.4 (the immutability tiers now say what is actually enforced, and name the `stock_movements` gap) and a rewritten §15; `database-planning.md` gains `staff_password_resets` as table 70 — it was built in Phase 2 and never documented — plus the measured index and constraint counts; `database-erd.html` gains the built-versus-contracted note and a corrected column stat; `api-contracts.md` gains a corrected status header (**130 endpoints are live**, not "no endpoint is implemented"), the `PATCH /prescriptions/{id}` and `POST /purchase-returns/{id}/reject` endpoints, the derived PO states, the payment-at-post-time rule and the three distinct GRN numbers; `decisions.md` gains **DEC-19 … DEC-24**; `product-specifications.md` gains §13.1 "What shipped in Phase 6" and a corrected §16 defect table.
  - **Verified** — `ruff check` clean, `ruff format --check` clean, `mypy app` clean (137 files), `pytest -q` **670 passed**, `alembic check` clean, and on the frontend `npm run check:messages` (489 keys × 2 locales), `npm run lint` (0 errors), `npx tsc --noEmit` clean, `npm run test` (**80/80**) and `npm run build` all clean.
- [x] 10. Phase 7 — Finance & reporting: cash register sessions and close/variance, expenses, other income, balances, all seven reports verified against manual examples
  - **Schema** — `backend/alembic/versions/0009_finance_and_ledger.py` creates the three missing Finance tables — `expenses`, `income_entries` and `financial_transactions` — and `0010_cash_movement_ref_uuid.py` changes `cash_movements.reference_id` from a loose reference to a `UUID`, so a movement points at exactly one source document. The live schema at head `0010` is **61 tables · 846 columns · 145 foreign keys · 69 permissions in 15 groups · 178 grants · 18 number sequences · 5 roles · 6 customer groups**. The number sequences gain `EXP-` (expense), `INC-` (income) and `TXN-` (financial ledger) — `TXN-` is the **financial** ledger's prefix only, and the customer ledger keeps `CTX-` (DEC-16).
  - **The client never says what the drawer should hold** (DEC-25) — a close sends what the cashier **counted**; the server computes what the drawer *should* hold from the session's own cash movements and reports the difference. `expected_cash` and `variance_amount` are **absent from the close body**, so a client that could assert the expected figure could assert the variance away. A non-zero variance writes a `closing_adjustment` cash movement, so the drawer's running balance ends at exactly what was counted — the variance is visible in the ledger, not only in a column.
  - **Money that has been recorded is not rewritten** (DEC-26) — a posted expense's amount is not editable; a mistake is a **cancellation**, which keeps the row, moves it to `cancelled`, and writes a reversing cash movement and a reversing ledger row. The correction is visible rather than silent.
  - **The category and source vocabularies are closed at the database level**, not only in the API — `category` ∈ `rent`/`utilities`/`salary`/`transport`/`maintenance`/`supplies`/`other` and `source` ∈ `sales`/`services`/`refunds`/`other` are `Literal`s in Pydantic *and* `CHECK` constraints in PostgreSQL, so an unknown value is a `422` at the edge rather than a mystery in the ledger.
  - **A cash expense needs a drawer** — a cash expense with no `cash_register_session_id` is refused, because cash that left the shop but was not recorded against the drawer cannot be reconciled by anyone. A cash expense and a cash income entry each write their cash movement **in the same transaction**, so the drawer and the ledger can never disagree.
  - **The ledger is a register over the source records** — every row points back at the document that carries the money (`source_type` + `source_id`), and the **direction is the server's**: a row carries `direction` alongside a signed `amount`, so the two never have to be reconciled against each other.
  - **A payment has no free-standing document** (DEC-27) — the contract puts the endpoint at `POST /sales/{id}/payments` (api-contracts §5.4), because a payment is money received *against* something. The Payments page and its dialog were **rewritten** around that; the old dialog asked for a customer name and an invoice number as free text, which the server could not accept. The tender settles the balance and may not exceed it.
  - **All seven reports read the server's own figures** — historical COGS is `Σ sale_items.unit_cost_snapshot × quantity`, never today's purchase price, because a batch repriced yesterday does not rewrite yesterday's profit. The tax report reads the **documents' own tax snapshots**, not what the rule says today: a rule changed last week does not rewrite last month's return. **Revenue and outstanding balance are separate figures** (DEC-28), because money received and money owed are not the same thing and a report that added them together would report a number that means nothing.
  - **The report kind is a closed set** — an unknown kind is `404 report.not_found`, not a default report: a typo in the path segment must not silently return the wrong numbers, because the wrong numbers look exactly like the right ones. The CSV is the **same figures** in a different rendering, at the column's own scale — a CSV that re-renders `48250.00` as `48250` has lost the two decimals and a spreadsheet will read it as a different number.
  - **Endpoints** — `backend/app/api/routers/finance.py` (13 endpoints: the cash registers, the register sessions with open/close/review, the cash movements, the expenses with create/update/cancel, the income with create/cancel, and the financial ledger) and `backend/app/api/routers/reports.py` (1 endpoint: the seven reports behind one path, with `format=csv` as the same figures in another rendering). **149 endpoints are live** under `/api/v1`.
  - **The report filters now drive the request** — `ReportFilters` used to call `preventDefault()` and nothing else, so the report on screen was never the report for the dates the user picked. It now applies a window and the pages refetch.
  - **The frontend is 12 pages** — the five Finance pages (`cash-register`, `expenses`, `income`, `payments`, `transactions`) and the seven report pages (`sales`, `purchases`, `inventory`, `expiry`, `profit-loss`, `tax`, `customers`), all `"use client"`, all fetching through the API via `useResource`, all rendering through `ResourceState`, and all using `t()` for every string. `frontend/src/lib/api/finance.ts` and `frontend/src/lib/api/reports.ts` are new; `frontend/src/lib/api/sales.ts` gains `createSalePayment`.
  - **The offline API client grew a `getText`** — `frontend/src/lib/offline/api.ts` was refactored so `request` and the new `getText` share one `fetchResponse`, because the report CSV is not JSON and a client that always parses JSON would destroy it. The text is returned **exactly as the server wrote it**.
  - **i18n** — `frontend/src/lib/i18n/en.json` and `bn.json` gain the `finance.cashRegister.*`, `finance.movements.*`, `finance.expenses.*`, `finance.income.*`, `finance.payments.*`, `finance.transactions.*` and `reports.*` namespaces, written from **one** table of `[key, english, bangla]` triples by `frontend/scripts/add-finance-report-messages.mjs` so the two bundles' key sets cannot drift. The catalogue is **692 keys in each locale**, and `npm run check:messages` enforces it.
  - **Tests** — **45 backend tests** across `backend/tests/test_finance_api.py` (the register open/close/variance, the one-open-session-per-register rule, the cash expense needing a drawer, the closed category vocabulary, the cancellation's reversing rows, the idempotency, the ledger's direction) and `backend/tests/test_reports_api.py` (all seven reports against **manual examples** — the COGS snapshot, the tax snapshot, the revenue separated from the outstanding balance, the three distinct stock figures, and `404 report.not_found` for an unknown kind). The **full suite is 715 tests, all passing**.
  - **Docs** — `api-contracts.md` §9 and §10 are rewritten against the built implementation (the request and response shapes, the query parameters, the closed vocabularies, and the `report.not_found` code), and its header now says **149 endpoints are live**; `data-dictionary.md` §11 and §14.4 record the built Finance tables column-for-column and the immutability tiers as they are actually enforced; `database-planning.md` §3.9 and §9 match the live schema; `product-specifications.md` gains §13.2 "What shipped in Phase 7"; `decisions.md` gains **DEC-25 … DEC-28**.
  - **Verified** — `ruff check` clean, `ruff format --check` clean, `mypy app` clean (146 files), `pytest -q` **715 passed**, `alembic check` clean and the migration round-trip works against PostgreSQL, and on the frontend `npm run check:messages` (692 keys × 2 locales), `npm run lint` (**0 errors, 0 warnings**), `npx tsc --noEmit` clean and `npm run test` (**80/80**) all clean.
- [x] 11. Phase 8 — Hardening: backup and restore drill, device revocation, security review, audit-log integrity, printer compatibility, upgrade and rollback, installation and staff guides, pilot deployment
  - **Backup and restore drill (done)** — the backup is now encrypted, scheduled, retained and proved. `app/services/backup_service.py` seals each generation with a dedicated `BACKUP_ENCRYPTION_KEY` (deliberately **not** the session secret — rotating `SECRET` would otherwise make every archived generation unreadable) and carries a manifest with the schema version, the dump's SHA-256, the attachment digest and the row counts. `app/workers/backup.py` is the cron job: it dumps, collects the attachment bytes, seals, prunes the generations that fall outside the retention policy (bounded by **both** a count and an age), and copies the generation off the shop computer. The drill is `app/services/restore_drill.py`: it restores the newest generation into a **scratch** database and verifies the row counts against the manifest, the schema version, the audit trail's hash chain and the rows a login depends on — **never touching the live database**. Three CLI commands: `backup`, `verify-backup`, `restore-drill`. The cron entries are in `backend/docker/backup/crontab.example`. **DEC-30** records the decision
  - **Audit-log integrity (done)** — migration `0011_audit_integrity_chain` gives `sale_payments` and `stock_movements` the append-only trigger, gives `sales` a restricted `bunotiq_sales_money_immutable()` trigger that refuses money-column changes absolutely while permitting only the documented lifecycle transitions, and adds a **database-computed hash chain** to `audit_logs` (`prev_hash` + `row_hash`, head in `audit_chain_state`). `GET /api/v1/audit-logs/verify` recomputes the chain; `POST /api/v1/audit-logs/verify/rebuild` rewrites it under a recorded reason and the separate `audit_logs.verify` permission. **DEC-29** records the decision
  - **Device revocation (done)** — revoking a device is **no longer just a status change**. It now revokes the **live staff sessions bound to it** (`revoked_reason = device_revoked`, the row kept as evidence) and clears the offline permission, because a terminal that was lost or stolen must lock the person holding it out — not merely be refused at the sync door. To make that sweep reach the right sessions, the sync endpoints now **bind the calling session to the device it talks through**; a session that tries to sync through a second terminal is refused with `sync.device_mismatch`. Three new operations: `POST /api/v1/devices/revoke-bulk` (many terminals at once, with a **mandatory reason**, refusing the whole operation on an unknown id), `POST /api/v1/devices/{id}/rotate-key` (a new credential for a device whose *key* leaked — the wrong operation for a lost terminal, so a revoked device cannot be re-keyed), and `POST /api/v1/devices/{id}/offline` (the offline switch — turning it **off** is always allowed, turning it **on** needs an approved device). **DEC-31** records the decision
  - **Security review (done)** — the Phase 8 review against the project's own hard rules (`docs/security-review.md`) found and fixed three **Critical** findings: the audit-chain rebuild was **never committed** (the response said "intact" while the hashes rolled back — now covered by a regression test that reads from a separate connection), the shell backup script wrote an **unencrypted** dump on the host (now a thin wrapper around the sealed `app.cli backup`), and the restore drill's **scratch database name** was interpolated unchecked into `DROP DATABASE` (now validated, and the live database's own name is refused). Six **High** findings were the same class of mistake — a route that was *authenticated* but not *authorised*: the device list, device registration, the tenders the till accepts, the role and permission catalogue, and the sync status were all reachable by any signed-in staff member. Each is now gated, and the reading of the role catalogue is separated from the changing of it (`settings.view_roles` vs `settings.manage_roles`). The rule the review enforces — *every route has a permission check* — is now **automated**: `backend/scripts/security_check.py` walks the application's own route table and asks four questions of every route (is it protected, does it declare a permission, is a write CSRF-protected, is the permission key real), then scans the tree for committed secrets, for SQL built by string interpolation, and for money held in a float. It exits non-zero on a Critical or High finding and is wired into CI as the `security` job. Each rule was confirmed by injecting the fault it looks for and checking that the check reported it
  - **Permission catalogue seed gap (fixed)** — found by counting, not by a failing test. Phase 8's security review added two rights to the catalogue, `devices.view` and `settings.view_roles`, and both are **enforced** by live routers (`routers/devices.py` and `routers/roles.py`) and both are already in `ROLE_SEEDS`. But no migration ever wrote them into the `permissions` table, so the catalogue held **69 keys** while the seeded table held **67**. The guards resolve a permission by joining the member's grants through `permissions.id`, and a grant for a key that is not in the table cannot exist — so those two screens were reachable only by a member who was granted the key by some other route, and for everyone else the guard had no row to match. **The right was documented and unenforced.** Migration `0013_seed_view_permissions` seeds the two keys and the grants that follow from `ROLE_SEEDS`, idempotently and validated against the catalogue, exactly as `0002`, `0006`, `0007` and `0011` were. The test that used to compare the catalogue to a frontend mirror now compares it to the **seeded table** — the rows the guards actually read — and the frontend's static mirror and its generator have both been removed, because the permissions screen reads `GET /permissions` at runtime and a compiled-in copy would have been a second source of truth that could drift (DEC-34)
  - **Printer compatibility (done)** — the receipt is now **the server's payload, printed as it arrived**. `GET /api/v1/sales/{id}/receipt` (`app/services/receipt_service.py`) builds the document from the sale's own rows, and every money figure travels as a **string** — `"125.00"` is printed as `125.00`, never through `parseFloat` and back, because a float cannot hold every amount of money exactly and a receipt that is a paisa out is a receipt the shop cannot defend. The lines are the sale's **snapshots** (`medicine_name_snapshot`, `batch_number_snapshot`, `unit_name_snapshot`), so a receipt printed a year later still says what was sold. **Four real layouts**, not one layout scaled: `frontend/src/app/print.css` gives each of `thermal-80`, `thermal-58`, `a4` and `letter` its own `@page` rule, its own `--receipt-width`, and its own arrangement — the 58 mm roll has 50 mm of printable width and cannot carry a four-column table, so at 58 mm each line becomes a **stack** and the column headings are hidden, while 80 mm and above keep the table. The thermal rolls zero the `@page` margin (the browser's default half-inch is the clipping the spec complains about); the sheets keep a real 12 mm margin, because an A4 document should not run to the paper's edge. The **preview is the print**: the preview is shown at the width the receipt will print at, sharing the same `--receipt-width`, because a preview at a different shape from the printout cannot show a clipping problem at all. The paper and the receipt's contents are **settings**, not markup — migration `0012_receipt_paper_settings` puts `paper_size` (with a database `CHECK`, so a bad value cannot be written by a migration, a console or a hand-edited row) and the five toggles on the `business_settings` row, the one row everything reads, and the server sends them with the payload so the client is never deciding what the paper looks like. A reprint is **marked as a reprint** on its face. Reading a receipt writes **nothing** — a receipt is a document that already exists, so no audit row is written for it
  - **Upgrade and rollback (done)** — an upgrade is **not a single act**: it is a backup, a preflight, a migration, a verification, and — if anything goes wrong — a rollback. `app/services/upgrade_service.py` runs that sequence and reports each step, so a failed upgrade says **which** step failed rather than "the upgrade failed". The **preflight** refuses to proceed when the database **cannot be reached**, when the database is **ahead of the code** (an interrupted previous upgrade — migrating forward from there is not safe), or when the **newest backup does not verify**, because a generation that does not restore is worse than no generation: the operator believes they have a way back. The **backup is taken automatically** before the migration, unless the operator explicitly skips it. A **rollback** is a separate, deliberate act: it restores the previous application version, requires a **confirmed phrase** (`--confirm "roll back the application"`), and is refused without it, because a rollback given to the wrong command takes money's history with it. The CLI is `python -m app.cli upgrade`, `python -m app.cli rollback --to-version <v> --confirm "<phrase>"`, `check-schema`, and the backup commands above. The runbook is §"Upgrading" in `docs/operations-runbook.md`
  - **Installation and staff guides (done)** — `docs/installation-guide.md` (589 lines) takes a shop from an empty machine to a working till: the hostname and its certificate, the containers, the database, the first owner account, the terminal's browser settings, the printer, the backup target, and the pilot's first test. `docs/staff-guide.md` (521 lines) is the guide the counter staff actually read — signing in, the till, discounts, voids and returns, the network going down, the register, the devices, the printer, and what to do when something is wrong. Both are written for the person who will use them, not for the person who built them: no schema names, no endpoint paths, and every procedure stated as a sequence of things to do. `docs/operations-runbook.md` (747 lines) is the third: the day-to-day and month-to-month operations for whoever runs the shop computer
  - **Pilot deployment (done)** — `docs/pilot-deployment.md` is the pilot's plan, not a launch announcement. It says **what the pilot is testing and what it is not** (§1), the timeline (§2), and what must be true before the day: the installation is green, the business settings are set, the catalogue is loaded, the staff are set up, the terminal is registered, and there has been a **rehearsal** (§3). The day itself has an order — before the shop opens, the first sale, during the day, at close, and after the first week (§4) — followed by the first week's rhythm and the questions to ask the staff (§5). The **sign-off** has a checklist with three possible outcomes and a record of what was decided (§6), and §7 has what to do when it goes wrong, including the escalation path. The remaining Phase 8 gaps are recorded there rather than left implicit

## Frontend To-Do List
- [x] 1. Set Up the Frontend Project Architecture Using Next.js
- [x] 2. Configure Docker for the Frontend
  - **Done in Phase 8** — `frontend/Dockerfile` builds the Next.js app as a non-root user and `infra/` holds the reverse proxy (Caddy) and the compose stack that puts the API, the database and the frontend behind one hostname. The proxy terminates TLS and the **database is not published to the LAN** — only the API talks to it. The installation guide (§3, §5) and the operations runbook carry the steps
- [x] 3. Create the Required Files and Folders Based on the Backend API Documentation
  - **Done across four sprints** — the frontend's structure now mirrors the backend's API groups. `src/lib/api/` holds one client module per group (`auth`, `staff`, `roles`, `catalogue`, `stock`, `sales`, `customers`, `purchases`, `prescriptions`, `finance`, `reports`, `devices`, `sync`, `settings`, `dashboard`, `system`), all over the single typed envelope in `src/lib/offline/api.ts`. `src/hooks/use-resource.ts` holds `useResource` (read) and `useAction` (write); `src/components/ui/resource-state.tsx` holds the loading/empty/error surface every page renders through. **193 endpoints are live** and 62 pages sit on them.
- [x] 4. Plan Frontend Sprints
  - **Five sprints, in dependency order** — Sprint 0 (the structure, the API client, the session and auth layer), Sprint 1 (the inventory and catalogue reads), Sprint 2 (sales, the till, invoices, staff, settings), Sprint 3 (the dashboard, the notifications, the support and the profile), Sprint 4 (the tests, the lint, the typecheck, the build and the docs). The order is the order of dependency: nothing could be wired until the client existed, and nothing could be tested until it was wired.
- [x] 5. Develop the Frontend Sprint by Sprint
  - **Done.** Every screen that has an endpoint reads it; every screen that does **not** has an endpoint says so on the screen, by name, in both locales (**DEC-33**). The catalogue grew from 957 to **1380 keys** per locale with exact key-set and placeholder parity, enforced by `npm run check:messages`. The suite is **202 tests across 17 files**. `npm run lint`, `npx tsc --noEmit`, `npm run test` and `npm run build` are all clean.
  - **Three areas have no backend endpoint** — the bank account details, the appearance palette and changing a tender. Each is recorded in `docs/api-contracts.md` §19 with what exists, what does not, and what the frontend does about it. **Eight of the original eleven have been closed** since: the tax-rule CRUD, the pharmacy profile, the password policy, the **three stock writes** (the adjustments, the transfers and the counts), the **quotations** and the **notifications** — all eight now render the server's own answer.
  - **The `stock_status=low` filter is closed.** It was accepted by `GET /medicines` and `GET /stock` and **not applied** — the service declared the constant and branched only on `in_stock` and `out_of_stock`, so `low` fell through and returned every row. It now filters, and an unrecognised value is a `422` rather than a filter that quietly returns everything.
  - **Verifying the frontend against the API found a backend gap.** The frontend's own checks all passed, and the numbers did not agree with the server: the catalogue held **69** permission keys and the seeded `permissions` table held **67**. Two rights the routers enforce — `devices.view` and `settings.view_roles` — had never been seeded, so they were documented and unenforced. Migration `0013_seed_view_permissions` seeds them, the check now compares the catalogue to the **seeded table** rather than to a frontend mirror, and the frontend's static mirror and its generator are gone, because the permissions screen reads `GET /permissions` at runtime (**DEC-34**).
- [x] 6. Perform Frontend Testing Through Test Automation
  - **Done in Phase 5, extended by the frontend sprints** — `npm run test` runs vitest against jsdom with a faked IndexedDB. What is faked is the network, never the client logic. **202 tests across 17 files**: `tests/offline-sync.test.ts` (the outbox invariants, the exactly-once reconnect, the provisional-to-final receipt, the restart survival), `tests/offline-ui.test.tsx` (the receipt rendering and the offline Bangla rendering), `tests/i18n.test.ts` (the catalogue's key sets and placeholders), `tests/phase6-pages.test.tsx` (the GRN's three distinct numbers, the till's server-computed group discount), `tests/business-settings.test.tsx` (the settings the server holds, only the changed fields sent), `tests/devices-page.test.tsx` (the terminals, the approval and the one-time device key), `tests/sales-pages.test.tsx` (the sales the server returned, the receipt it built, the quotations the server returned), `tests/workspace-pages.test.tsx` (the profile from `GET /staff/me`, the password change, the caller's own notifications, the support answers), `tests/settings-pages.test.tsx` (the settings screens — the tax rules, the pharmacy profile, the real tenders, the working password change beside the policy read, the working theme), `tests/stock-documents-pages.test.tsx` (the adjustments' five types, the transfer's dispatch and receive, the count's post), `tests/quotations-page.test.tsx` (the quotations the server returned, the moves the status allows, the detail's snapshots, and the form carrying no price) and the format, barcode, print-layout and API-client tests.

### Frontend Integration Sequence (spec §13)
- [x] 1. Typed API client and common error handler
  - **Done in Phase 6** — `frontend/src/lib/offline/api.ts` carries `get`/`post`/`put`/`patch`/`del` over a single typed envelope, with an `ApiError` that carries the server's `error.code` and its `details` (the field-level validation messages the forms render). The client reads the CSRF cookie under its **real** name, `bunotiq_csrf` — it was reading `csrf_token`, which rejected every authenticated write with `403 auth.csrf_failed`.
- [x] 2. Authentication and session handling
  - **Done in Phase 5 and the frontend sprints** — the session is an **opaque server-side token** in an `HttpOnly` cookie, not a JWT, so the client never holds a token it could decode. `src/lib/offline/api.ts` sends the cookie, adds the **double-submit CSRF token** from the `bunotiq_csrf` cookie under its real name, and carries the `X-Correlation-ID` the server echoes. The sign-in screen, the logout action and the session probe are wired to `POST /auth/login`, `POST /auth/logout` and `GET /auth/session`. The profile screen reads `GET /staff/me` and posts its changes to `PATCH /staff/me`; the password change posts to `POST /auth/password/change`, and the **confirmation is checked in the browser** because the server never receives it.
- [x] 3. TanStack Query hooks for catalogue and list pages
  - **Done in Phase 6, by a different route** — TanStack Query is not a dependency and AGENTS.md scopes the data layer to the request's own terms, so the hooks are a small `useEffect` + `useState` fetch helper in `frontend/src/hooks/use-resource.ts` rather than a cache library. The behaviour the item asked for — one fetch per resource, refetch on demand, a loading/empty/error surface — is what the Phase 6 pages use.
- [x] 4. Replace static category, brand, unit and medicine arrays with API calls
  - **Done in Phase 6** — the POS catalogue comes from `GET /api/v1/medicines` and the scanner path from `GET /api/v1/barcodes/lookup`; the customer dropdown from `GET /api/v1/customers`; the customer groups from `GET /api/v1/customer-groups`; the tender buttons from `GET /api/v1/payment-methods`; the purchasing pages from the supplier, PO, GRN, purchase and return endpoints. The hardcoded `products` array in the till is gone.
- [x] 5. Loading, empty, error and permission-denied states on every page
  - **Done in Phase 6** — every Phase 6 page renders through the shared `ResourceState` component, which covers loading, empty, error and the permission-denied case; the eight UI states are checked in `frontend/tests/phase6-pages.test.tsx`.
- [x] 6. Wire inventory read pages
  - **Done in Phase 6** — the inventory read pages were wired in Phase 4; Phase 6 adds the purchasing and prescription surfaces to the same pattern and extends the frontend suite to **80 tests across six files**, including `tests/phase6-pages.test.tsx` (4 — the GRN's three distinct numbers, the two returns pages sharing one vocabulary, and the till rendering the server's group discount).
- [x] 7. Wire create and update forms with server validation
  - **Done in Phase 6** — the customer, group, supplier, PO, GRN, purchase, return and prescription forms post to the API and surface the server's own field-level validation through `ApiError.details` rather than validating twice in the browser. The server remains the sole authority on price, discount, tax and totals, so a client-sent `total_amount` is ignored.
- [x] 8. Build the POS flow against the online API (cart → batch → payment → receipt)
  - **Done in Phase 6** — the till was **rewritten against the API**, not patched. The cart line is `{ medicine_id, batch_id, unit_id, quantity }`; the batch is chosen by the server's FEFO; the customer dropdown holds a **`customer_id`** so the server resolves the customer's group and applies its discount; the totals come from `POST /api/v1/sales/validate` on every cart change (the hardcoded `TAX_RATE = 0.1` is deleted); one "post sale" action takes the tender and renders the receipt. This is what closed defects #1–#6.
- [x] 9. Add IndexedDB and offline state (only after online checkout is correct)
  - **Done in Phase 5** — the Dexie database with 17 stores, the outbox, the sync engine, the service worker and the PWA shell. The invariants are enforced in `frontend/src/lib/offline/`: the operation is written to IndexedDB **before** any network attempt, the `idempotency_key` is generated once and reused on every retry, the payload is immutable, and an operation is never marked synced until the server confirms it. Proven by 25 vitest tests.
- [x] 10. Add visible sync status and stale-data indicators
  - **Done in Phase 5** — `frontend/src/components/offline/sync-indicator.tsx` in the top bar shows idle, syncing, pending, failed, offline and conflict; `frontend/src/app/(dashboard)/settings/sync/page.tsx` holds the "Sync now" action, the pending list and the conflict review. The last-synced time is visible on the sync screen and on the cached batch and stock views.
- [x] 11. Add report APIs and remove hardcoded dashboard metrics
  - **Done in Phase 7 for the reports and in the frontend sprints for the dashboard** — `GET /api/v1/reports/{kind}` serves all seven reports (`sales`, `purchases`, `inventory`, `expiry`, `profit-loss`, `tax`, `customers`) behind one path, with `format=csv` as the same figures in another rendering. The seven report pages are wired to it and the hardcoded rows are gone. **The dashboard is now wired too**: `GET /api/v1/dashboard` serves every figure in **one** response, so the tiles, the chart and the tables cannot disagree with each other. The hardcoded numbers, the hardcoded trend and the hardcoded alerts are gone, and the dashboard's own sentence under the title is built from the figures — the business date and what is waiting — so the header cannot say one thing while the tiles say another.
- [x] 12. Extract the message catalogue per module as each module is touched
  - **Done in Phase 5 and completed by the frontend sprints** — the catalogue is centralised in `frontend/src/lib/i18n/` with two bundles, `en.json` and `bn.json`, carrying **1186 identical keys** across `common.*`, `sync.*`, `receipt.*`, `stock.*`, `auth.*`, `network.*`, `dashboard.*`, `profile.*`, `support.*`, `notifications.*`, `settings.*`, `sales.*`, `pos.*`, `customers.*`, `customerGroups.*`, `customerTransactions.*`, `prescriptions.*`, `purchaseOrders.*`, `purchases.*`, `purchaseReturns.*`, `goodsReceipts.*`, `suppliers.*`, `inventory.*`, `finance.*`, `reports.*`, `staff.*` and `quotations.*`. `scripts/check-message-catalogues.mjs` (`npm run check:messages`) fails the build when the key sets or the placeholders diverge.
  - **The plural problem, and the fix.** The check requires both bundles to use the **same placeholders**, and English needs a plural suffix ("1 prescription" versus "3 prescriptions") where Bangla does not — Bangla nouns do not inflect for number. The fix is the standard i18n pattern: a **singular key and a plural key**, `.one` and `.many`, each using only `{count}`, and the caller picks the one it needs. The grammar lives in the catalogue rather than in the component.
- [x] 13. Move the app under `[locale]` and add the language switcher (en + bn)
  - **Done in Phase 5, by a different route** — the locale lives in the `app_meta` store rather than in the URL, because the app must render **offline** with no server round-trip to resolve a locale. `frontend/src/app/messages/[locale]/route.ts` serves a locale change to a service worker, `MessageProvider` reads the stored locale on mount, and `setLocale` persists it. The catalogue carries both `en` and `bn` with identical key sets and a check script that fails the build when they diverge.

## Known Defects to Fix (spec §16)
- [x] 1. POS cart line is `{id, qty}` against aggregate stock — no batch, expiry or FEFO — **fixed in Phase 6**: the cart line is `{ medicine_id, batch_id, unit_id, quantity }` and the server picks the batch by FEFO
- [x] 2. Both POS footer buttons clear the cart; no payment step — **fixed in Phase 6**: one "post sale" action takes the tender, posts the sale and renders the receipt
- [x] 3. `TAX_RATE = 0.1` hardcoded; Tax Settings page ignored — **fixed in Phase 6**: the constant is deleted and the tax comes from the server's dry run
- [x] 4. POS search does not match barcode despite the scanner hint — **fixed in Phase 6**: Enter in the search field resolves the barcode through `GET /barcodes/lookup`
- [x] 5. `generic` means dosage form on POS but INN name on inventory — **fixed in Phase 6**: the POS reads `generic_name` for the INN name and `form.name` for the dosage form, separately
- [x] 6. Customer-group discount defined but never applied at the till — **fixed in Phase 6**: the till sends the `customer_id`, the server resolves the group and applies the rate, and the group discount is **displayed**
- [x] 7. Administrator has 24 of 41 permissions; "All Access" tag is hardcoded — **fixed in Phase 2**: the Administrator holds all 69 and the tag is computed
- [x] 8. No Prescriptions permission group; clinical notes visible to every role — **fixed in Phase 2**: the group exists and `prescriptions.clinical_notes.view` is enforced server-side
- [x] 9. `nav-data.ts` has no `permission` field; every nav item renders for everyone — **fixed**: every item and child carries the **server's** permission key (the same key the route is guarded by), and `useVisibleNav` filters on it. A group whose children are all hidden disappears with them; nothing is shown until the session arrives, so a flash of the full navigation never tells a member what they cannot reach
- [x] 10. `formatCurrency` hardcodes USD — must be BDT — **fixed in Phase 6**: the currency is BDT, with South Asian grouping and Latin digits in both locales
- [x] 11. No date formatter exists — **fixed in Phase 6**: `formatDate` and `formatDateTime` format in `Asia/Dhaka`
- [x] 12. Reference numbers use 20+ inconsistent schemes; `TXN-` used for two concepts — **fixed**: a single server-side allocator (`number_sequences`) mints every business number, and `TXN-` now belongs to the **financial ledger** alone while the customer ledger uses `CTX-`. The two ledgers are different registers over different facts, and the code says so in the model, the router and the API client
- [x] 13. GRN table column "PO #" filled with `PUR-` values — **fixed in Phase 6**: `grn_number`, `po_number` and `purchase_number` are three columns reading three fields
- [x] 14. Stock adjustments missing the `restock` type; `Expiry` has no tile — **fixed**: the adjustment screen carries all **five** types, `restock` among them, and the expiry screen has a tile that is computed from the batch date and never stored
- [x] 15. Sales-return statuses differ from purchase-return statuses — **fixed in Phase 6**: both pages speak `pending`, `approved`, `rejected`, `completed`, from one set of message keys
- [x] 16. "Senior" vs "Senior Citizen" spellings; five language options with no behaviour — **fixed in Phase 6 for the customer surfaces**: the group name comes from the API. The `reports/customers` page still shows mock rows and is wired in Phase 7
- [x] 17. `RowMenu` and `ViewButton` have no handlers — **fixed**: `RowMenu` is a real menu — it opens on click, dismisses on an outside click or Escape, closes when the row's actions change (the panel is keyed on the actions, not closed by an effect), and renders **no button at all** when a row has no action. An absent affordance is honest; a dead one reads as a broken screen
- [x] 18. Barcode SVG is decorative, not scannable — **fixed**: the bars are **real** Code 128, with the data, the check digit and the stop pattern computed, and EAN-13 when the value is 13 digits with a legitimate check digit. The rendering is a fixed-width module per character, so the bar widths are the ratios a scanner reads. The old hash-drawn squiggle scanned as nothing, and a label printed from it would not have scanned at the till
- [x] 19. Catch-all route renders "Coming soon" instead of 404 — **fixed**: the catch-all is gone and `not-found.tsx` says the address is wrong, naming the dashboard as the way back. "Coming soon" was a lie in both directions — it told the operator a mistyped URL was under construction, and it hid a real gap from the developers. A screen that is genuinely being built is the screen's own page that says so (DEC-33)
- [x] 20. Reference-data dropdowns are truncated subsets (6 of 10 categories, 5 of 6 brands, 5 of 8 units) — **fixed**: the dropdowns read the **whole** reference set from the server; the truncation is gone from every call site
- [x] 21. `backend/app/main.py` uses `allow_origins=["*"]` with credentials — now an explicit allowlist from `CORS_ORIGINS`, with `Idempotency-Key`, `X-CSRF-Token` and `X-Correlation-ID` allowed and `X-Correlation-ID` exposed. A disallowed origin receives no `Access-Control-Allow-Origin`
- [x] 22. `backend/app/config.py` is JWT-based; `backend/.env` holds a committed secret — the JWT configuration is replaced by opaque server-side session settings (`SECRET` has no default and is a `SecretStr`), and `backend/.env` is gitignored with `.env.example` as the committed template
- [x] 23. `backend/app/api/routes.py` was empty — `master_router` did not exist, so `app.main` raised `ImportError` and the API could not boot at all
- [x] 24. Interactive API docs (`/docs`, `/redoc`, `/openapi.json`) were exposed in the production container — now disabled when `APP_ENV=production`, re-enabled with `ENABLE_API_DOCS=1`
- [x] 25. `stock_movements` is specified append-only but has **no trigger** — found in Phase 6 while reconciling the docs against the database. `0003` built the table without the `bunotiq_append_only()` guard that `0002` gives the audit tables, so the rows were protected only by the application convention "never update a movement", which is a convention and not a guarantee. **Fixed in Phase 8**: migration `0011_audit_integrity_chain` gives `stock_movements` the `bunotiq_append_only()` trigger, and `docs/data-dictionary.md` §14.4 now lists it in the append-only tier
- [x] 26. `staff_password_resets` was built in Phase 2 but never documented — found in Phase 6. The table is in the database and in the data dictionary, but it was missing from `docs/database-planning.md` §2, which is the source of truth, so the plan's inventory said 69 tables while the dictionary said 70. **Fixed in Phase 6**: the plan now lists it as table 70, with the reason it exists

---

## Phase 9 To-Do List — Closing the 11 specified-but-not-built gaps and the `stock_status=low` filter

This is the plan for the work recorded in `docs/api-contracts.md` §19. Twelve items:
the eleven areas with no backend endpoint, plus the one filter that is accepted and
silently ignored.

**Progress.** All eight waves are done. The `stock_status=low` filter works; the
tax rules, the pharmacy profile and the security policy are served; the three
stock writes (adjustments, transfers and counts), the quotations, the
notifications and their preferences, the bank accounts, the appearance palette
and the tender switch are all served. **Every one of the eleven endpoint gaps
is closed**, and the frontend's list of unbuilt endpoints is gone with the last
of them.

**The rule this plan keeps.** A gap is closed by **building the endpoint**, never by
mocking the response. Every screen that currently reports a missing endpoint must,
at the end of its wave, render the **server's own answer** — and when a screen has
no endpoint even at the end, it must still *say so by name*. The frontend never
carries a second copy of the truth.

**What is already in place** (so these waves do not start from nothing):

- **Every permission key already exists** in `backend/app/core/permissions.py` —
  `sales.manage_quotations`, `notifications.manage`, `stock.adjust`,
  `stock.transfer`, `stock.count`, `inventory.stock_adjustments`,
  `inventory.stock_transfers`, `settings.general_settings`,
  `settings.payment_settings`, `settings.invoice_settings`. **No new permission
  key is needed** by any wave, so the catalogue does not grow and the seeded
  `permissions` table does not need a new migration for grants.
- **The number prefixes are already seeded** in `number_sequences` (migration
  `0001`): `QUO-` (quotation), `ADJ-` (stock_adjustment), `TRF-` (stock_transfer).
  A `stock_count` sequence was **not** seeded and was added by the migration that
  introduced stock counts — as **`CNT-`**, not `STC-`, because the contract fixes
  the format `CNT-{YYYY}-{NNNN}`.
- **`tax_rules` exists as a table and a model** (`backend/app/models/tax_rules.py`),
  created empty by DEC-7, with `CHECK` constraints on `rate` (0–1) and `tax_type`
  (`sales`/`exempt`/`purchase`). Only the **schema and the route** are missing.
- **`pharmacy_profile` exists as a table and a model**, seeded with one row. Its
  only consumer today is `receipt_service.py`. Only the **schema and the route**
  are missing.
- **`staff_members.notification_preferences`** is a JSONB column already carried by
  the staff schemas. Only the **route** is missing.
- **`medicines.reorder_level`** (`NUMERIC(14,3)`, `CHECK >= 0`) is the definition
  of "low stock", and `dashboard_service._low_stock` already computes low stock as
  `available <= reorder_level OR on_hand <= 0`, summed per medicine across
  batches. The `stock_status=low` filter must use **that same definition** — one
  definition, or the filter and the dashboard would disagree.
- **The frontend API client is ready**: `frontend/src/lib/api/` has one module per
  API group, `frontend/src/hooks/use-resource.ts` has `useResource`/`useAction`,
  and `frontend/src/components/ui/resource-state.tsx` is the shared
  loading/empty/error surface. `frontend/src/lib/api/stock.ts` holds the
  `UNAVAILABLE_ENDPOINTS` map that each wave deletes from.

### Wave 1 — The `stock_status=low` filter (the one that is not a missing endpoint)

The endpoint works; the **filter** does not. `catalogue_service.list_medicines`
and `stock_service.list_stock_levels` both declare `STOCK_STATUS_LOW = "low"` and
then branch only on `in_stock` and `out_of_stock`, so `low` falls through and
returns **every row**. A value that is accepted and does nothing looks exactly
like a filter that works.

- [x] 1.1 **Extract the low-stock definition into one shared place** —
  `backend/app/services/stock_status_service.py`, exposing a single
  `low_stock_condition()` that yields the SQL condition
  `available <= medicines.reorder_level OR on_hand <= 0`, aggregated per medicine
  across batches. The dashboard and the filter then read **one** definition.
  **Done**: the module holds `medicine_stock_totals()`,
  `low_stock_condition()` and `low_stock_medicine_ids()`, and
  `dashboard_service._low_stock` was **rewritten to read it** rather than
  carry its own copy of the rule
- [x] 1.2 **Apply it in `catalogue_service.list_medicines`** — branch on
  `STOCK_STATUS_LOW` and add the condition. The medicine list is per-medicine, so
  the condition compares the medicine's summed available against its own
  `reorder_level`.
- [x] 1.3 **Apply it in `stock_service.list_stock_levels`** — the stock list is
  per (batch, location). The same aggregate is needed here, so the condition
  joins the medicine's summed available; a row whose medicine is low **and** whose
  own available is positive is a low-stock row. Document the reading explicitly
  in the service docstring, because the two lists have different grains.
- [x] 1.4 **Make an unknown value a `422`, not a silent no-op** — the filter
  parameter becomes an enum (`in_stock`/`low`/`out_of_stock`) at the router, so an
  unrecognised value is refused at the edge. This is the real fix for the class of
  bug: a filter that cannot silently do nothing. **Done**: the parameter is a
  `StockStatus` `Literal` on both routers, so FastAPI refuses an unknown value
  and the OpenAPI schema carries the enum
- [x] 1.5 **Tests** — `low` returns only the low-stock medicines and excludes a
  medicine with stock above its reorder level; the same for the stock list; an
  unknown value is `422`; the filter's result **agrees with the dashboard's**
  `low_stock_count` for the same catalogue (the two must not drift).
  **Done**: `backend/tests/test_stock_status_filter.py`, 13 tests
- [x] 1.6 **Frontend** — `frontend/src/app/(dashboard)/inventory/medicines/page.tsx`
  and `inventory/stock/page.tsx` add `low` as a real filter option (the API
  client types in `frontend/src/lib/api/catalogue.ts:203` and `stock.ts:110`
  already allow it). `frontend/src/lib/i18n/{en,bn}.json` gain the option label.
  **Done**: the option label key `inventory.medicines.lowStock` **already
  existed** in both bundles ("Low Stock" / "স্টক কম"), so no new key was
  needed. The POS page's "Low" badge also read a hardcoded `10` rather than
  the medicine's `reorder_level` — a second definition of "low stock" in the
  browser — and now reads the server's figure
- [x] 1.7 **Docs** — `docs/api-contracts.md` §4.1 and the table at line 725 lose the
  "**`low` is accepted but not applied**" warnings; §19's paragraph on the
  `low` gap is rewritten to record that it is **closed** and to say what the
  definition is. `docs/data-dictionary.md` records the new service.
  **Done**: `docs/decisions.md` (DEC-33's awkward case) and
  `docs/product-specifications.md` §1 also carried the stale claim and were
  corrected in the same change

### Wave 2 — Tax rules (read and write the tax configuration)

The table exists and is empty; `pricing_service` resolves the active rule
internally. DEC-7's **rate** stays provisional pending the pilot pharmacy, so this
wave **builds the CRUD and does not invent a rate**. An empty table resolves to
zero tax, which is a valid, tested configuration.

- [x] 2.1 **Schema** — `backend/app/schemas/tax_rules.py`: `TaxRuleResponse`,
  `TaxRuleCreate`, `TaxRuleUpdate` (all-optional), `TaxRuleListResponse`. The
  `rate` is a **ratio** (`0.1500` is 15%) and travels as a **string** at the
  column's own scale (`NUMERIC(7,4)`), like every other money and rate figure.
  `tax_type` is a closed `Literal` matching the table's `CHECK`.
  **Done**: `TaxRuleResponse`, `TaxRuleCreate` and `TaxRuleUpdate` were created
  in `backend/app/schemas/tax_rules.py`. `TaxRuleListResponse` was **not** —
  the list route returns a bare `list[TaxRuleResponse]`, so the envelope would
  have been a shape nothing used. `rate` is a `str` on every one of the three,
  and `tax_type` is a `Literal["sales", "exempt", "purchase"]`
- [x] 2.2 **Service** — `backend/app/services/tax_rule_service.py`: list (with
  `is_active`/`tax_type` filters and pagination), get, create, update, deactivate.
  The **code is unique among active rules** (the table's partial unique index) and
  a deactivated rule releases its code.
  **Done**: `backend/app/services/tax_rule_service.py` — the only writer to
  `tax_rules`. `_code_is_taken` counts **active** rules only, so it mirrors the
  partial unique index rather than the column's nominal uniqueness; a
  deactivated rule therefore releases its code, and reactivating one whose code
  another active rule has since taken is refused
- [x] 2.3 **Router** — `backend/app/api/routers/tax_rules.py`:
  `GET /api/v1/tax-rules`, `POST /api/v1/tax-rules`, `GET /api/v1/tax-rules/{id}`,
  `PATCH /api/v1/tax-rules/{id}`. Read needs `settings.general_settings`; write
  needs `settings.general_settings` **and** CSRF. Registered in
  `backend/app/api/routes.py`.
  **Done**: five routes, not four — the plan's list has no `DELETE`, but
  2.5 requires a rule to be deletable when it has **never** been used, so
  `DELETE /tax-rules/{id}` was added and refuses a referenced rule with
  `409 tax_rule.in_use`. The **list route was missing its permission guard**
  when first written and a test caught it: `GET /tax-rules` returned `200` to a
  user with no permissions. Every route now declares
  `Depends(RequirePermission("settings.general_settings"))`
- [x] 2.4 **The default rule** — `is_default` is **exactly one** rule at a time.
  Setting a new default demotes the old one in the same transaction, so
  `pricing_service`'s resolution can never find two defaults or none.
  **Done**: `_demote_default` clears the old default in the **same** transaction
  as the new one, so there is never a moment with two or with none. The
  uniqueness is **per `tax_type`** — a shop may have one default sales rule and
  one default purchase rule — which is what
  `pricing_service.resolve_tax` looks up (`is_default and tax_type == …`)
- [x] 2.5 **Deactivation, not deletion** — a rule that has been used on a sale is
  **deactivated** (`is_active = false`), never deleted: `sale_items.tax_rule_id`
  points at it and the receipt's tax snapshot must keep its reference. Deleting a
  referenced rule is refused.
  **Done**: `update_tax_rule` handles `is_active`, and `delete_tax_rule` refuses
  a rule that `rule_is_referenced` finds on a sale line (`409 tax_rule.in_use`)
  or that is the current default (`409 tax_rule.is_default`). The **default
  cannot be retired** — that would leave the shop with no default without
  anybody having decided it — so the operator moves the default first. The
  **code is immutable**: a rule with the wrong code is retired and replaced,
  never edited
- [x] 2.6 **Tests** — the CRUD, the code's partial uniqueness and release, the
  one-default rule, the deactivation of a referenced rule, the `422` on an unknown
  `tax_type`, the rate as a string at `NUMERIC(7,4)`, the permission and CSRF
  guards, and that `pricing_service` picks up a newly created default on the next
  sale.
  **Done**: `backend/tests/test_tax_rules_api.py`, 29 tests. The guard test is
  the one that found the missing permission on the list route
- [x] 2.7 **Frontend** — `frontend/src/lib/api/tax-rules.ts` (new module) and
  `frontend/src/app/(dashboard)/settings/tax/page.tsx` rewritten from
  `UnavailablePanel` to a real list, a create form and a deactivate action, with
  the **rate shown as a percentage** and the server's ratio sent back unchanged.
  `UNAVAILABLE_ENDPOINTS.taxRules` is deleted. The i18n namespace
  `settings.tax.*` gains the new keys in **both** locales, written from one table
  of `[key, english, bangla]` triples as Phase 7 did.
  **Done**: `frontend/src/lib/api/tax-rules.ts` (new module) and
  `frontend/src/components/settings/tax-rules.tsx` (new component), and the page
  rewritten off `UnavailablePanel`. The **old screen's four invented rules** at
  10%, 5%, 0% and 10% and its "Default Tax Rate (%)" field holding `10` are
  gone — that field only appears once somebody opens the create form, and it
  starts empty. `UNAVAILABLE_ENDPOINTS.taxRules` is deleted. 26 new keys in each
  locale (1212 in each)
- [x] 2.8 **Docs** — `docs/api-contracts.md` §12 gains the four endpoints and the
  `tax_rule.*` error codes; §19's tax row is rewritten to record that it is
  closed. `docs/decisions.md` gains the decision on deactivation-over-deletion.
  **Done**: `docs/api-contracts.md` gains a new **§12.2** documenting all five
  endpoints, the rate-as-a-ratio-and-a-string rule, the four rules (code
  uniqueness among active rules, one default per `tax_type`, deactivate-never-
  delete, code immutable) and the four `tax_rule.*` error codes; §12's two
  "no" rows flip to "yes"; §19's tax row moves **out** of the "specified but
  not built" table into a closed-gap paragraph beneath it, following the
  `stock_status=low` precedent; the endpoint count goes 159 → **164**.
  `docs/decisions.md` gains **DEC-35** (a tax rule is deactivated, never
  deleted; the code is immutable) with its summary-table row and a change-log
  row. The stale "the POS hardcodes `TAX_RATE = 0.1` and ignores this table
  entirely" claim was in **six** files, not the two the plan named, and all six
  were corrected: `docs/data-dictionary.md`, `docs/database-planning.md`,
  `docs/product-specifications.md` §5.5, `docs/features-planning.md` (F-19, F-92),
  `docs/decisions.md` (DEC-33's worked example) and
  `backend/app/models/tax_rules.py`'s docstring

### Wave 3 — Pharmacy profile and the remaining settings reads

`pharmacy_profile` is a table, a model and a seeded row. The settings that the
contract puts on the pharmacy and security screens — the **password policy** and
the **session timeout** — live in `backend/app/core/passwords.py` and the
session service. Both are read-only views: the policy is code, not configuration,
so the endpoint **reports the policy the server actually enforces** and does not
let a client change it.

- [x] 3.1 **Schema** — `backend/app/schemas/pharmacy.py`:
  `PharmacyProfileResponse`, `PharmacyProfileUpdate`. The row's columns are the
  data dictionary's; the money and identifier figures travel as strings.
  **Done**: `backend/app/schemas/pharmacy.py` (new) with both schemas, and
  `backend/app/schemas/security.py` (new) with `SecurityPolicyResponse` — the
  nine figures the policy read reports. `PharmacyProfileUpdate` is
  **`extra="forbid"`**, so a field the server does not have — a typo like
  `licence_number`, or the PII field `nid_number` — is a `422
  validation.failed` at the edge rather than being silently dropped.
  Pydantic ignores unknown fields by default, and a silently-dropped field is
  the worst outcome available: the caller is told the change was applied and
  it was not
- [x] 3.2 **Router** — `GET /api/v1/settings/pharmacy` and
  `PATCH /api/v1/settings/pharmacy` in `backend/app/api/routers/settings.py`
  (the settings router already holds `settings.general_settings`, so the
  pharmacy profile joins it there rather than in a router of its own). Read and
  write both need `settings.general_settings`; the write needs CSRF.
  **Done**: both routes join `backend/app/api/routers/settings.py`, under the
  existing `_manage_settings` guard; the `PATCH` adds `require_csrf`. The
  service is `backend/app/services/pharmacy_profile_service.py` (new) and the
  `PATCH` records an audit row, `pharmacy_profile.updated`, carrying **only
  the fields that actually moved** — this row is a receipt's header, so an
  audit row carrying the whole profile on every change would bury the one
  thing an audit row is for. **No migration was needed**: the table, the model
  and the seeded row have always existed (migration `0001_initial_schema.py`),
  so `EXPECTED_SCHEMA_REVISION` stays at `0013`
- [x] 3.3 **The security policy read** — `GET /api/v1/settings/security` returns
  the password policy the server enforces (minimum length, whether uppercase,
  digits and special characters are required, the lockout threshold and the
  backoff window, the idle and absolute session timeouts) — **read-only**. It is
  read from the same constants the password service and the session service use,
  so the screen cannot describe a policy the server does not apply. A write
  endpoint is **not** built: the policy is enforced in code, and a setting that
  does not change the enforcement is a lie.
  **Done**: `GET /api/v1/settings/security` is served, and the service is
  `backend/app/services/security_policy_service.py` (new) — it reads the same
  `security_settings` the enforcers read. **There is no `PATCH`, and the
  contract table was corrected to match**: it had listed `GET`/`PATCH`, and a
  `PATCH` on a figure the enforcement does not read would accept a number and
  leave the rule in force exactly as it was. See **DEC-36**
- [x] 3.4 **Tests** — the profile read and update, the validation on the update,
  the permission and CSRF guards, and that the security policy the endpoint
  reports **matches** the constants `passwords.py` and the session service
  actually enforce (a test that compares the endpoint's answer to the enforcing
  constants, so the two cannot drift).
  **Done**: `backend/tests/test_pharmacy_security_settings_api.py`, 19 tests.
  The drift-proof test compares the reported figures against the constants
  **and** feeds the reported minimum length to `validate_password_strength`,
  checking that one character shorter is refused and the minimum itself is
  not — so the number on the screen is the number the validator uses
- [x] 3.5 **Frontend** — `frontend/src/app/(dashboard)/settings/pharmacy/page.tsx`
  and `settings/security/page.tsx` rewritten to read the server's answer. The
  security screen keeps its **working** password change (it already posts to
  `POST /api/v1/auth/password/change`) beside the now-real policy read.
  `UNAVAILABLE_ENDPOINTS.pharmacyProfile` and `.securityPolicy` are deleted.
  **Done**: `frontend/src/lib/api/pharmacy.ts` and
  `frontend/src/lib/api/security.ts` (new modules),
  `frontend/src/components/settings/pharmacy-profile.tsx` and
  `frontend/src/components/settings/security-policy.tsx` (new components), and
  both pages rewritten off `UnavailablePanel`. The **old screen's invented
  pharmacy** is gone — the New York licence `PH-2024-NYC-00123`, the expired
  `2025-12-31` expiry, the `REG-NY-2024-0456` registration, the `12-3456789`
  tax ID and the "Upload Logo" button with no handler. The security screen
  **offers no switch** on the policy, because the policy is read-only. The
  form sends **only the fields that were changed**. `UNAVAILABLE_ENDPOINTS`
  loses its two entries. 39 new keys and 1 rewritten in each locale (1251 in
  each)
- [x] 3.6 **Docs** — `docs/api-contracts.md` §12 gains the three endpoints;
  §19's pharmacy-profile and password-policy rows are rewritten as closed.
  **Done**: `docs/api-contracts.md` gains a new **§12.3** documenting all three
  endpoints, the two identity rows, the `nid_number` exclusion, the
  `extra="forbid"` unknown-field refusal, the empty-string-clears semantics,
  the `country_code` normalisation and the read-only policy with the table of
  which enforcer uses which figure; §12's two "no" rows flip to "yes"; §19's
  pharmacy-profile and password-policy rows move **out** of the "specified but
  not built" table into closed-gap paragraphs beneath it, following the
  `stock_status=low` and tax-rule precedent; the endpoint count goes 164 →
  **167**. `docs/decisions.md` gains **DEC-36** (the security policy is served
  read-only; the two identity rows stay separate) with its summary-table row
  and a change-log row. `docs/data-dictionary.md` §3.1 records the new
  schema and service. `docs/features-planning.md` F-89 and F-96 are marked
  done. The stale "eleven areas" and "159 live endpoints" counts are
  corrected to **nine** and **167**

### Wave 4 — Stock adjustments, transfers and counts (the three stock writes)

This is the largest wave: three new document families, and all three write the
**append-only** `stock_movements` ledger. `routers/stock.py` served
**four `GET`s and no writes**; the three document families now have their own
router, `routers/stock_documents.py`.

- [x] 4.1 **Schema — adjustments** — `backend/app/models/stock_adjustments.py`:
  `stock_adjustments` (header: `adjustment_number` from `ADJ-`, `adjustment_type`
  ∈ `addition`/`subtraction`/`expiry`/`damage`/`restock`, `reason_code` ∈ the six
  the contract fixes, `notes`, `status`, `total_quantity`, `total_value`) and
  `stock_adjustment_items` (`medicine_id`, `batch_id`, `location_id`, `quantity`,
  `quantity_before`, `quantity_after`, `unit_cost`, `total_value`). The header is
  `CHECK`-constrained on the type and the reason code, so an unknown value cannot
  be written by a migration, a console or a hand-edited row.
- [x] 4.2 **Schema — transfers** — `backend/app/models/stock_transfers.py`:
  `stock_transfers` (`transfer_number` from `TRF-`, `from_location_id`,
  `to_location_id`, `status`, `notes`) and `stock_transfer_items`. The two
  locations are `CHECK`-constrained to be **different**.
- [x] 4.3 **Schema — counts** — `backend/app/models/stock_counts.py`:
  `stock_counts` (`count_number`, `location_id`, `counted_at`, `status`, `notes`)
  and `stock_count_items` (`medicine_id`, `batch_id`, `system_quantity`,
  `counted_quantity`, `variance_quantity`, `unit_cost`). A count's header is
  immutable once posted; the variance is the difference and is never edited.
- [x] 4.4 **Migration `0014`** — creates the six tables in dependency order, seeds
  the `stock_count` sequence (`STC-`), and gives every one of the six the
  `bunotiq_append_only()` trigger, because **a posted document is never edited** —
  a mistake is a correcting movement, exactly as Phase 4 did for a sale.
  **Shipped** as `0014_stock_write_documents`. The count sequence is seeded as
  **`CNT-`**, not `STC-` — the contract fixes the format `CNT-{YYYY}-{NNNN}`.
  The immutability is a **parent-aware pair of triggers** rather than a blanket
  append-only: `bunotiq_stock_line_frozen()` rejects an `UPDATE`/`DELETE` on a
  line whose parent has left `draft`, and `bunotiq_stock_document_immutable()`
  fires on the state the header row is **leaving**, so a draft may be edited and
  a posted document may not.
- [x] 4.5 **Service — the movement writer** — the three services share one
  internal writer in `backend/app/services/stock_adjustment_service.py` (or a
  small `stock_write_service.py`) that, in **one transaction**, locks the
  `stock_levels` rows `FOR UPDATE` in a deterministic order, writes the new
  quantity, and appends the `stock_movements` row with `quantity_before`,
  `quantity_delta` and `quantity_after`. The ledger's
  `CHECK (quantity_after = quantity_before + quantity_delta)` then holds by
  construction. **Either all of it lands or none of it does** — a half-applied
  adjustment is a stock figure nobody can defend.
  **Shipped** as `backend/app/services/stock_write_service.py`, shared by the
  three services. The lock order is ascending `(batch_id, location_id)`, so two
  documents touching the same batch cannot deadlock. On-hand is the figure that
  moves; `quantity_reserved` belongs to sales in flight and is left alone. A
  **zero delta writes no row**, because the ledger's
  `CHECK (quantity_delta <> 0)` says a movement that changes nothing is not a
  movement.
- [x] 4.6 **Service — adjustments** — create (posted), list, get, and the five
  types' semantics: `addition` and `restock` **increase** the quantity,
  `subtraction`, `expiry` and `damage` **decrease** it. An adjustment that would
  take a batch's available below zero is **refused** unless
  `business_settings.allow_negative_stock` is on — and the refusal says which.
  **Shipped**. The refusal turns on **`quantity_on_hand`**, the physical figure
  the `stock_levels` `CHECK` guards, and the message names the shortfall.
  **The direction comes from the type, not from the sign of the number on the
  wire** — the client always sends a positive quantity and the server computes
  the signed delta (DEC-37). `quantity_before` and `quantity_after` are
  recomputed server-side.
- [x] 4.7 **Service — transfers** — create (posted). A transfer moves the stock
  between two locations and writes **two** movements: a `transfer_out` at the
  source and a `transfer_in` at the destination, with **equal and opposite**
  deltas. The total is conserved across the two locations, and the transfer is
  the single document that says so.
  **Shipped**, with the transfer **two-phase**: `POST /stock-transfers` creates
  the document in `draft` and checks the source can cover it without moving
  anything; `/dispatch` writes the `transfer_out`; `/receive` writes the
  `transfer_in`. Dispatch and receipt are **separately idempotent** — a retried
  dispatch returns the transfer that was already dispatched rather than taking
  the stock out twice.
- [x] 4.8 **Service — counts** — create (draft), then **post**: for each counted
  item the difference between the counted quantity and the system quantity
  becomes a `stock_count` movement, and the count's status becomes `posted`. The
  **system quantity is snapshotted into the item row** at the moment of posting,
  so the variance is the difference between what was counted and what the shelf
  was believed to hold, and it cannot be recomputed later against a quantity that
  has since moved.
  **Shipped**. The snapshot is read under the **same `FOR UPDATE` lock** as the
  posting, so both halves of the question — what we believed and what was there
  — come from the same moment. A line whose counted quantity is null was **not
  counted** and posts no movement at all, which is not the same as counted as
  zero.
- [x] 4.9 **Routers** — `backend/app/api/routers/stock.py` gains
  `POST/GET /api/v1/stock-adjustments`, `GET /api/v1/stock-adjustments/{id}`,
  `POST/GET /api/v1/stock-transfers`, `GET /api/v1/stock-transfers/{id}`,
  `POST/GET /api/v1/stock-counts`, `GET /api/v1/stock-counts/{id}`,
  `POST /api/v1/stock-counts/{id}/post`. The writes need `stock.adjust`,
  `stock.transfer` and `stock.count` respectively (plus the `inventory.*`
  companions the catalogue already grants), and every write needs CSRF and an
  `Idempotency-Key`.
  **Shipped** as a new `backend/app/api/routers/stock_documents.py` — the
  existing `stock.py` serves the read-side stock endpoints, and the three
  document families are their own router. The transfers gain **two** further
  paths, `/dispatch` and `/receive`, which the plan did not enumerate. Every
  write carries the `Idempotency-Key` header, and the movement-level keys
  carry the caller's key so a **retry** (same key → 200) is distinguishable
  from a **mistake** (different key → 409).
- [x] 4.10 **Tests** — the three document families end to end against real
  PostgreSQL: the movement ledger's before/after for every type, the negative-stock
  refusal, the transfer's equal-and-opposite pair and the conserved total, the
  count's snapshot and variance, the append-only trigger refusing an `UPDATE`,
  the idempotent replay returning the original document, and the rollback leaving
  **zero** rows when a transaction fails midway.
  **Shipped** — `backend/tests/test_stock_documents.py` plus the page tests in
  `frontend/tests/stock-documents-pages.test.tsx`, which run against a **faked
  network** rather than a mocked module, so the real client, the real hooks and
  the real pages all run.
- [x] 4.11 **Frontend** — `inventory/adjustments/page.tsx`,
  `inventory/transfers/page.tsx` and a new `inventory/counts/page.tsx` are
  rewritten from `UnavailablePanel` to real forms posting to the API. The five
  adjustment types and the six reason codes stay **exactly** as they are today
  (`ADJUSTMENT_TYPES` and `ADJUSTMENT_REASON_CODES` in
  `frontend/src/lib/api/stock.ts`) — the contract fixed them and the server now
  enforces them. `UNAVAILABLE_ENDPOINTS.stockAdjustments`, `.stockTransfers` and
  `.stockCounts` are deleted.
  **Shipped**. The three pages share one line editor,
  `components/inventory/stock-document-lines.tsx`, which asks for a medicine
  first and then offers **that medicine's batches** from the API — the old
  dialogs carried hardcoded branch names and hand-written batch numbers. The
  transfers page offers **Dispatch** and **Receive** as the two acts a transfer
  has, and the counts page offers **Post**. The three
  `UNAVAILABLE_ENDPOINTS` entries are gone; five remain.
- [x] 4.12 **Docs** — `docs/api-contracts.md` §4.3–§4.7 gain the endpoints and the
  `stock_adjustment.*`, `stock_transfer.*` and `stock_count.*` error codes;
  `docs/data-dictionary.md` gains the six tables; `docs/decisions.md` gains the
  decision on the one-transaction write and the snapshot-at-posting rule.
  **Shipped**. `docs/api-contracts.md` §4.3–§4.7 now carry the endpoints and the
  error codes, and the endpoint count goes 167 → **179**. `docs/decisions.md`
  gains **DEC-37** (one transaction, one writer, locks in a deterministic order;
  the count is snapshotted at posting) with its summary-table row and a
  change-log row. `docs/data-dictionary.md` gains the six tables and its built
  figures become **67 tables · 923 columns · 164 foreign keys**.
  `docs/database-planning.md` gains the immutability tiers and the `CNT-`
  sequence row; `docs/product-specifications.md` gains §13.4; and
  `docs/features-planning.md` F-35, F-36 and F-37 are marked done.

### Wave 5 — Quotations

`QUO-` is seeded and the permission key exists. A quotation is a **priced offer
that is not a sale**: it never touches stock and never posts money.

- [x] 5.1 **Schema** — `backend/app/models/quotations.py`: `quotations`
  (`quotation_number` from `QUO-`, `customer_id`, `status` ∈
  `draft`/`sent`/`accepted`/`rejected`/`expired`, `valid_until`, `subtotal`,
  `discount_amount`, `tax_amount`, `total_amount`, `notes`) and
  `quotation_items` (`medicine_id`, `batch_id`, `unit_id`, `quantity`,
  `unit_price`, `discount_percent`, `tax_rate_snapshot`, `line_total`, the
  medicine-name snapshot). The **snapshots** are what the printed quote renders
  from, so a later price change cannot rewrite what the customer was told.
  — **Built.** `quotations` carries 21 columns and `quotation_items` 17. Four
  columns the plan did not name were added because the lifecycle needed them:
  `rejection_reason` (the customer's answer, which is **not** part of the
  quoted terms and so must not be written into `notes`), and `sent_at`,
  `responded_at` and `converted_at` (when the quotation moved). The sixth
  status, `converted`, is in the `CHECK` — a quote that has become a sale has
  left the accepted state, and the record has to say where it went.
- [x] 5.2 **Migration `0015`** — creates the two tables and gives them the
  append-only trigger for their status lifecycle? **No** — a quotation's status
  *does* change (`draft` → `sent` → `accepted`), so it is **not** append-only.
  It is instead guarded by a **restricted trigger** in the style of the one
  `0011` gives `sales`: the money columns are immutable once set, and only the
  documented status transitions are permitted. The rule is stated in the
  migration's own comment.
  — **Built.** `0015_quotations.py` creates the two tables and arms **two**
  guards: `bunotiq_quotation_immutable()` for the header and
  `bunotiq_quotation_line_frozen()` for the lines. The header guard fires on
  the state the row is **leaving**, so a draft may be edited and a sent
  quotation may not; the permitted transitions are the seven documented ones; a
  no-op `UPDATE` is refused; `DELETE` is refused; and `sent_at`, `responded_at`
  and `converted_at` are exempt because they are written by the very
  transition that sets them. The line guard is **parent-aware** — it reads the
  parent `FOR UPDATE` and refuses the change only once the quotation has left
  `draft`, and it reads the parent **before** the `DELETE` refusal, because a
  draft's lines are deleted when the draft is edited. The migration seeds
  nothing: `quotation` has carried its `QUO-` prefix since `0001`.
- [x] 5.3 **Service** — `backend/app/services/quotation_service.py`: create
  (draft), list, get, update (draft only), send, accept, reject, and
  **convert to a sale**. The prices are computed by the **existing**
  `pricing_service` — the server remains the sole authority on price, discount,
  tax and totals, exactly as in Phase 4 and Phase 6. A client-sent total is
  ignored and recomputed, never compared.
  — **Built.** The service prices every line through `pricing_service` and
  recomputes the four totals from the write results. The request schema
  carries **no** price, no tax and no total at all, so a client-sent price is
  **refused at the edge** rather than ignored (ACC-16) — the only figure the
  client sends is the **discount**, and it travels as a **percentage number**
  (`10.0000` = 10%), not a rate.
- [x] 5.4 **Router** — `backend/app/api/routers/sales.py` gains
  `GET/POST /api/v1/quotations`, `GET /api/v1/quotations/{id}`,
  `PATCH /api/v1/quotations/{id}`, `POST /api/v1/quotations/{id}/send`,
  `POST /api/v1/quotations/{id}/accept`, `POST /api/v1/quotations/{id}/reject`,
  `POST /api/v1/quotations/{id}/convert-to-sale`. Every route needs
  `sales.manage_quotations`; the writes need CSRF and an `Idempotency-Key`.
  — **Built**, in its own module `backend/app/api/routers/quotations.py`
  rather than in `sales.py`, so the eight routes stand together. Every route
  needs `sales.manage_quotations`; the writes need CSRF and an
  `Idempotency-Key`. **The conversion is gated on `sales.create`** — turning a
  quote into a sale is a sale — so the catalogue did not grow.
- [x] 5.5 **The conversion is one transaction** — converting an accepted
  quotation to a sale calls `sale_service.post_sale()` rather than duplicating
  it, so the sale, its lines, its tenders, its stock movements and its stock
  levels are written exactly as an ordinary till sale is. A quotation is a
  **promise**; the sale is the fact, and the fact is written by the same code
  that writes every other sale.
  — **Built.** The conversion calls `sale_service.post_sale()` inside the same
  transaction, so the sale, its lines and its movements are written together
  or nothing is. The quotation is marked `converted` with `converted_sale_id`
  naming the sale, and a repeat of the same `Idempotency-Key` returns the
  original sale rather than posting a second one.
- [x] 5.6 **Expiry** — a quotation past its `valid_until` is marked `expired` by
  a nightly job (the pattern `prescription_service` already uses for
  prescriptions), and it can no longer be converted.
  — **Built.** The nightly job marks any quotation whose `valid_until` has
  passed `expired`. The `accepted → converted` transition is the only one out
  of a live quote, so an expired one cannot be converted.
- [x] 5.7 **Tests** — the lifecycle, the pricing coming from `pricing_service`
  and not from the client, the money columns refusing an edit, the permitted and
  refused status transitions, the conversion writing a real sale with the right
  stock movements, the expiry job, and the rollback leaving zero rows.
  — **Built.** `backend/tests/test_quotations_api.py` — **42 tests**, all
  passing against a real PostgreSQL.
- [x] 5.8 **Frontend** — `frontend/src/lib/api/quotations.ts` (new module) and
  `frontend/src/app/(dashboard)/sales/quotations/page.tsx` rewritten to a real
  list, a create form and the lifecycle actions. `UNAVAILABLE_ENDPOINTS.quotations`
  is deleted.
  — **Built.** The page was a 39-line placeholder; it now lists the server's
  rows, statuses and money, and the row menu offers **only** the moves the
  status allows — a `draft` can be sent, a `sent` quote can be accepted or
  rejected, an `accepted` quote can be converted, and a `converted` one has
  nothing left to do. The form carries **no price field**. The
  `UNAVAILABLE_ENDPOINTS.quotations` entry is gone.
  Two bugs were fixed on the way: the shared `SelectField` was setting a
  `defaultValue` **and** spreading a `value`, so every controlled select in
  the app was silently showing its first option (≈48 call sites); and the
  form held its idempotency key in the parent, so it outlived the dialog — a
  second quotation raised in the same session would have carried the first
  attempt's key and the server would have returned the first quotation.
- [x] 5.9 **Docs** — `docs/api-contracts.md` §5.7 gains the seven endpoints and
  the `quotation.*` error codes; §19's quotation row is rewritten as closed.
  — **Built.** `api-contracts.md` §5.7 is rewritten (eight endpoints — the
  plan counted seven — with the request and response shapes, the refusals and
  the expiry job) and §19's quotation row is replaced by a write-up of what
  changed. The counts go from **179** live endpoints to **187**, and from
  **67 tables · 923 columns · 164 foreign keys** to **68 · 957 · 172**.
  `data-dictionary.md` §9.6–§9.7, `database-planning.md` §3.7.6–§3.7.7,
  `product-specifications.md` §13.5 and the fix table, `decisions.md` DEC-14
  and `database-erd.html` all carry the built schema and the two guards.

### Wave 6 — Notifications and notification preferences

The contract's §11.2–§11.4. The dashboard's alerts (expiry, low stock, pending
work) are already computed by `GET /api/v1/dashboard`; the notifications table
turns them into a **per-recipient inbox** with read and dismissed states.

- [x] 6.1 **Schema** — `backend/app/models/notifications.py`:
  `notifications` (`notification_type`, `title`, `body`, `severity`, `reference_type`,
  `reference_id`, `created_at`) and `notification_recipients`
  (`notification_id`, `staff_member_id`, `is_read`, `read_at`, `is_dismissed`,
  `dismissed_at`). The recipient row is what makes an inbox **per person**: the
  same notification is one row with many recipients, not one row per person.
  — **Built.** The two tables, in `backend/app/models/notifications.py`. The
  schema differs from the plan in two places, both forced by the contract: the
  content is a **catalogue key** (`title` + `message_key` + `message_params`),
  not a display string, so a notification can be shown in the member's own
  language without the server knowing what language it is in (F-111); and the
  row carries a **`dedupe_key`** under a partial unique index, which is what
  stops the scheduled generator raising the same alert every night. The
  recipient row holds `delivered_at`, `read_at` and `dismissed_at` — the
  delivery state, and the only thing that changes.
- [x] 6.2 **Migration `0016`** — creates the two tables and the `bunotiq_append_only()`
  trigger on `notifications` (the **content** is a fact and is never edited), while
  `notification_recipients` carries the read/dismissed flags and is therefore
  **mutable** — those flags are the only thing that changes.
  — **Built.** `backend/alembic/versions/0016_notifications.py`. The trigger is
  on `notifications` **only**; `notification_recipients` is mutable, because
  `read_at` and `dismissed_at` change when the person acting changes them.
- [x] 6.3 **Service** — `backend/app/services/notification_service.py`: the
  **generator** that turns the shop's state into notifications (an expiring batch
  becomes an expiry notification; a medicine at its reorder level becomes a
  low-stock notification; a pending approval becomes a pending-work notification),
  the inbox query for the calling staff member, the mark-read and the
  dismiss. The generator **reuses** the dashboard's own computation, so the inbox
  and the dashboard cannot disagree about what is low.
  — **Built.** `backend/app/services/notification_service.py`. The inbox query
  **starts** at `notification_recipients` and is bounded by the caller's own id —
  the per-person filter is applied by the query, not after it. A notification
  addressed to somebody else is `404 notification.not_found`, the same answer as
  one that does not exist, so a member cannot learn of another member's
  notifications by guessing ids. Reading it twice keeps the **first** `read_at`;
  dismissing also reads.
- [x] 6.4 **The generator runs on a schedule** — `backend/app/workers/` gains a
  notification job on the same cron entry the expiry job uses
  (`backend/docker/backup/crontab.example`), because a notification generated on
  every request would be a notification generated many times.
  — **Built.** `backend/app/workers/notification_generator.py`, run by
  `python -m app.cli generate-notifications` on the expiry job's cron entry. It
  owns its own session and commits.
- [x] 6.5 **Router** — `backend/app/api/routers/notifications.py`:
  `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`,
  `POST /api/v1/notifications/{id}/dismiss`,
  `GET /api/v1/notifications/preferences`,
  `PATCH /api/v1/notifications/preferences`. The reads need
  `notifications.manage` (the catalogue's existing key); the writes need the same
  key plus CSRF.
  — **Built.** `backend/app/api/routers/notifications.py` — **five** routes (the
  plan counted five, and the unread count was added as a sixth operation
  alongside them). **The key changed, and the change is the point.**
  `notifications.manage` is Administrator-only, and using it meant a cashier
  could not read the low-stock alerts about their own shelf. The contract
  already named `notifications.view`; the catalogue did not have it. So the
  catalogue grew `notifications.view`, every role holds it, and migration
  `0017_seed_notifications_view` seeded it — the same seam DEC-34 recorded for
  Phase 8. `notifications.manage` stays with the Administrator alone:
  *generating* notifications for other people is not the same act as
  *receiving* them. The preferences routes need only a **session**, because
  every member has preferences.
- [x] 6.6 **The preferences are the column that already exists** —
  `GET/PATCH /api/v1/notifications/preferences` read and write
  `staff_members.notification_preferences`, the JSONB column the staff schemas
  already carry. The preferences are **per staff member**: the endpoint writes the
  **calling member's own** row and no one else's. The shape is a closed set of
  booleans (one per notification type), so an unknown key is a `422`.
  — **Built.** The endpoint takes **no member id**, so there is nothing for a
  caller to aim the write at somebody else's row — the row written is the one
  the session belongs to, always. The closed set is the five notification types
  (`low_stock`, `expiry`, `sale`, `purchase`, `system`); an unknown key or a
  non-boolean is `422 validation.failed`, because a setting that is stored and
  never read is a setting that silently does nothing. **Absent means on**: a key
  the column does not hold is an alert the member has never been asked about, and
  the generator treats that as *wanting* it.
- [x] 6.7 **Tests** — the generator producing one notification per condition, the
  inbox showing only the calling member's notifications, the read and dismissed
  states, the preferences round-tripping through the JSONB column, the refusal to
  write another member's preferences, and the inbox agreeing with the dashboard's
  counts.
  — **Built.** `backend/tests/test_notifications_api.py` — **31 tests**, all
  passing against a real PostgreSQL, covering the generator's one-per-condition
  behaviour, the inbox's isolation, the read and dismiss states, the
  preferences' round-trip, the refusal to write another member's row, and the
  agreement with the dashboard's counts. Two of the tests found **real** gaps:
  the read endpoint returned `200` for a notification the caller was not
  addressed by, and the preferences test asserted the caller's own row was
  unchanged after patching it. Both are fixed. The permission count moved from
  69 to 70, and the catalogue, RBAC and seed tests were updated with it.
- [x] 6.8 **Frontend** — `frontend/src/lib/api/notifications.ts` (new module) and
  `frontend/src/app/(dashboard)/notifications/page.tsx` rewritten from
  `UnavailablePanel` to a real inbox with the read and dismiss actions.
  `frontend/src/app/(dashboard)/settings/notifications/page.tsx` rewritten to the
  real preferences toggles. `UNAVAILABLE_ENDPOINTS.notifications` and
  `.notificationPreferences` are deleted, and the two screens stop pointing at
  the dashboard as a substitute.
  — **Built.** `frontend/src/lib/api/notifications.ts`, a rewritten
  `/notifications` page and a rewritten `/settings/notifications` page. The
  topbar bell was rewritten too — it had **three hardcoded notifications**
  about a shop that did not exist, and it now reads the **same endpoint** as
  the page, so the two cannot disagree (F-86). Its failure state is
  deliberately **not** "0 unread": a failed request sets the count to unknown,
  because a zero would read as "nothing to do". The settings screen's toggles
  hold **only the changed keys**, and read the server's answer for the rest,
  so there is no second copy of the settings to drift.
- [x] 6.9 **Docs** — `docs/api-contracts.md` §11.2–§11.4 gain the endpoints and
  the `notification.*` error codes; `docs/data-dictionary.md` gains the two tables.
  — **Built.** `api-contracts.md` §11.2–§11.4 are rewritten with the five
  routes, the query parameters, the response shapes and the refusals; the
  `notification.not_found` code is in the registry; §19's two notification rows
  are replaced by a write-up of what changed; the catalogue table gains
  `notifications.view`; and the counts go from **187** live endpoints to
  **193**, and from **69** permissions to **70**. The same stale claims were
  corrected in `data-dictionary.md`, `database-planning.md`,
  `product-specifications.md`, `features-planning.md`, `decisions.md` (which
  gains **DEC-38**) and `database-erd.html`. The schema figures moved from
  **68 tables · 957 columns · 172 foreign keys** to
  **70 · 978 · 174** — the contract's 70 tables, all now built.

### Wave 7 — Bank account details, appearance and the tender switch

The last three gaps. Two of them are **new settings** and one is a **missing
route for an existing contract**.

- [x] 7.1 **Bank account details** — the shop's bank account, for a receipt or an
  invoice to show. A new table `bank_accounts` on `business_settings`' location:
  `id`, `bank_name`, `account_name`, `account_number`, `routing_number` (BD),
  `branch`, `is_default`, `is_active`, `deleted_at`. The account number is a
  **sensitive** figure: it is written by the owner and read by the owner's
  permission only. `REDACTED_KEYS` in `backend/app/core/logging.py` carries
  `card_number` and `cvv` but **not** `account_number` or `routing_number`, so
  the redaction layer gains both — otherwise a request body logged whole would
  carry the shop's bank account into the log store.
  — **Built.** Migration `0018_bank_and_appearance` creates `bank_accounts` with
  the eleven columns above, a **partial unique index** making
  `uq_bank_accounts_one_default` (`WHERE is_default AND is_active AND
  deleted_at IS NULL`) and `ix_bank_accounts_is_active_deleted_at`. The model is
  `app/models/bank_accounts.py`, the schema is
  `app/schemas/bank_accounts.py` and the service is
  `app/services/bank_account_service.py`. `account_number` is
  `VARCHAR(64)` and `routing_number` is `VARCHAR(32)` — **both strings**: an
  account number may carry leading zeros, and a leading zero dropped by an
  integer round-trip is an account that no longer exists. `REDACTED_KEYS` now
  carries `account_number` and `routing_number`.
- [x] 7.2 **Router** — `GET/POST /api/v1/settings/bank-accounts`,
  `PATCH/DELETE /api/v1/settings/bank-accounts/{id}`. The write needs
  `settings.payment_settings`; the delete is a **soft delete** (the
  `deleted_at` column), so a bank account that appeared on a printed receipt
  keeps its reference.
  — **Built.** All four routes are served from `app/api/routers/settings.py`.
  The write is gated on `settings.payment_settings` — a permission that
  **already existed** in the catalogue, so this wave needed no permission key
  and no permission migration. The delete sets `deleted_at` and the row
  survives; the list omits retired accounts unless `include_inactive` is asked
  for. The service's three-state sentinel (`UNSET`) gives PATCH its
  leave-alone/change/clear semantics, so clearing `routing_number` is a
  distinct act from leaving it alone.
- [x] 7.3 **Appearance** — the palette and the theme. The theme **already works**
  (the top bar's toggle writes `bunotiq-theme` to `localStorage`, and
  `public/theme-init.js` reads it), so it is **not** broken by this wave and the
  selector is not touched. What is missing is the **palette** — the colours that
  are compiled into `frontend/src/app/globals.css`. The endpoint
  `GET /api/v1/settings/appearance` returns the palette the server holds, so the
  shop's colours are a **setting** rather than a rebuild. A new table
  `appearance_settings` (one row) holds the palette's tokens and their hex
  values, and `PUT /api/v1/settings/appearance` writes it. The build keeps its
  compiled-in defaults; the endpoint's answer is the **override**, and the
  frontend applies it as a CSS-variable override on top of the compiled palette.
  — **Built.** `appearance_settings` is a **single-row** table — `id`,
  `palette` (`JSONB`, default `{}`), `created_at`, `updated_at` — seeded with
  one empty row by migration `0018`. `GET` returns it and `PUT` replaces the
  map **whole**, not merged, so removing an override actually removes it. The
  token set is **closed** (43 CSS custom-property names) and every value must
  be a hex colour, so an unknown token or a bad colour is
  `422 validation.failed` rather than a palette the screen cannot paint.
  `app/schemas/appearance.py` holds `PALETTE_TOKENS` and the hex pattern;
  `app/services/appearance_service.py` holds `load()` and `update()`.
- [x] 7.4 **The tender switch** — `PATCH /api/v1/payment-methods/{id}` is in the
  contract and **not served**. The endpoint is built: it toggles a tender's
  `is_active`, so a tender the shop no longer accepts stops appearing in
  `GET /api/v1/payment-methods` and stops being accepted at the till. A tender
  that **has been used** on a posted sale is **deactivated, never deleted** — the
  sale's `payment_method_id` points at it and the receipt must keep its reference.
  — **Built.** `PATCH /api/v1/payment-methods/{method_id}` is served from
  `app/api/routers/sales.py`. The **read** is `sales.access` — the till needs
  the tenders it can pay with — and the **write** is
  `settings.payment_settings`, because turning a tender off is the owner's
  decision. The endpoint refuses to deactivate the **last** active tender with
  `409 payment_method.last_tender`; a shop with no way to take money cannot
  open. `payment_method_service.set_payment_method_active()` and
  `method_is_referenced()` carry the rule, and `delete_payment_method()`
  refuses a used tender with `409 payment_method.in_use`.
- [x] 7.5 **Tests** — the bank account CRUD and its soft delete, the redaction of
  the account number in a log payload, the appearance read and write, the theme
  toggle still working after the wave, the tender deactivation and its effect on
  `GET /api/v1/payment-methods`, and the refusal to delete a used tender.
  — **Built.** `backend/tests/test_bank_accounts_appearance_tenders.py` — 29
  tests, all passing.
- [x] 7.6 **Frontend** — `frontend/src/lib/api/settings.ts` gains the three
  endpoints; `settings/payment/page.tsx` shows the shop's real tenders with the
  **working switch** and the real bank accounts, and `settings/appearance/page.tsx`
  shows the server's palette beside the theme selector that already works.
  `UNAVAILABLE_ENDPOINTS.bankAccount` and `.appearance` are deleted.
  — **Built.** `settings.ts` gains the bank-account and appearance calls;
  `sales.ts` gains `setPaymentMethodActive()`. Two new components:
  `components/settings/bank-accounts.tsx` (the list, the form and the retire
  confirmation) and `components/settings/appearance-palette.tsx` (the server's
  overrides and the editor). The palette is applied to
  `document.documentElement`, so every screen moves at once rather than one
  subtree — a subtree override would leave the sidebar, the modal and the top
  bar on the old colours. The editor sends only the tokens the operator
  **actually changed** and that differ from the server's stored value, so
  changing one colour does not pin all twelve. The theme selector was **not
  touched**. The `UNAVAILABLE_ENDPOINTS` map is gone from
  `frontend/src/lib/api/stock.ts`.
- [x] 7.7 **Docs** — `docs/api-contracts.md` §12 gains the endpoints; §19's bank,
  appearance and tender rows are rewritten as closed.
  — **Built.** `api-contracts.md` gains **§12.4** (the bank accounts — the four
  rules, `bank_account.not_found` and `bank_account.inactive`), **§12.5** (the
  appearance — the override semantics, the closed token set and the hex
  validation) and **§12.6** (the tender switch — the read/write permission
  asymmetry, the switched-not-deleted rule and `payment_method.not_found` /
  `.in_use` / `.last_tender`); the §12 table's three rows flip to **yes**; and
  §19's gap table is emptied and replaced by the Wave 7 closure write-up.
  `decisions.md` gains **DEC-39** ("A bank account is retired, not deleted; the
  palette is an override; a tender is switched off"). The same stale claims
  were corrected in `data-dictionary.md`, `database-planning.md`,
  `product-specifications.md` (which gains §13.7 and three new rows in §16),
  `features-planning.md` (F-93, F-97 and a new **F-128**), `pilot-deployment.md`
  §3.2, `staff-guide.md` §6.3–§6.4 and `database-erd.html`. The counts moved
  from **193** live endpoints to **201**, and the schema figures from
  **70 tables · 978 columns** to **72 · 993** — the contract's 72 tables, all
  now built.

  **All eleven gaps are closed.** Wave 7 was the last of them, so the
  "specified but not built" list in `api-contracts.md` §19 is now empty. The
  remaining `UNAVAILABLE_ENDPOINTS` map is gone from
  `frontend/src/lib/api/stock.ts`; the `UnavailablePanel` component and the
  `common.notAvailableInThisBuild` message stay until **Wave 8**, which is
  where they are removed.

  **Two findings from the security gate were fixed in passing.** Wave 6's
  `GET`/`PATCH /api/v1/notifications/preferences` were authenticated but
  declared no permission, and `scripts/security_check.py` reported them as two
  **High** findings. They are self-service routes — every member has
  preferences, and the route takes no member id — so they joined
  `SELF_SERVICE_ROUTES` with their reasons. The gate now reports **no
  findings**.

### Wave 8 — Closing the loop

- [x] 8.1 **`docs/api-contracts.md` §19 is rewritten** — the eleven rows become a
  table of the **closures**: what each area serves now, the endpoints, and the
  wave that closed it. The section survives (a future gap needs somewhere to be
  recorded) but it no longer lists these areas as missing.
- [x] 8.2 **`UNAVAILABLE_ENDPOINTS` is emptied or removed** — the map in
  `frontend/src/lib/api/stock.ts` holds one list of what this build does not
  serve. When the last entry goes, the map goes, and every `UnavailablePanel` and
  every `common.notAvailableInThisBuild` message goes with it — a message that
  says "not available in this build" on a screen that **is** available is a lie
  in the opposite direction.
- [x] 8.3 **The i18n bundles are re-checked** — `npm run check:messages` must pass
  with the new keys in **both** locales. Any key that becomes orphaned by a
  closed wave is removed from **both** bundles in the same change, so the two
  never drift.
- [x] 8.4 **The counts are updated** — `docs/api-contracts.md`'s header says how
  many endpoints are live; it is now the previous number plus this wave's
  endpoints. `docs/data-dictionary.md`, `docs/database-planning.md` and
  `docs/database-erd.html` gain the new tables, so the four documents agree.
- [x] 8.5 **`docs/decisions.md` gains the new decisions** — one per wave that
  made a choice worth recording (deactivation over deletion, the snapshot at
  posting, the equal-and-opposite transfer pair, the read-only security policy).
- [x] 8.6 **`backend/scripts/security_check.py` still passes** — every new route
  declares a permission, is CSRF-protected on its writes, and uses a real
  permission key. The script is the project's own rule that *every route has a
  permission check*, and a new route that skips it is a **Critical** finding.
- [x] 8.7 **The full verification** — `ruff check`, `ruff format --check`,
  `mypy app` (strict), `pytest -q` (all passing, against real PostgreSQL),
  `alembic check` clean, and the migration round-trip (upgrade → downgrade to
  base → upgrade again) against PostgreSQL; on the frontend `npm run check:messages`,
  `npm run lint` (0 errors), `npx tsc --noEmit`, `npm run test` and
  `npm run build` all clean.
- [x] 8.8 **A live probe** — the endpoints are probed against a running uvicorn
  server, not only through the test suite: a stock adjustment writes a movement
  whose before/after balance, a transfer's two movements conserve the total, a
  count's variance, a tax rule created then read back, a quotation converted to a
  real sale, a notification generated and read, a tender deactivated and gone from
  the list, and `stock_status=low` returning only the low-stock rows. The probe
  data is removed afterwards and the database is returned to its seeded state.
- [x] 8.9 **The pilot-facing documents are updated** — `docs/staff-guide.md` gains
  the new till procedures (a count, a transfer, a quotation), and
  `docs/pilot-deployment.md` §3's "what must be true before the day" checklist
  gains the new settings that must be set before the pilot opens.

### Notes and constraints for whoever builds this

- **No wave invents data.** A quotation has no price until the server prices it; a
  tax rule has no rate until the pilot sets one (DEC-7 stays provisional); a
  notification appears only when the shop's state actually produces one.
- **The permission catalogue does not grow.** Every key this plan needs is
  already in `backend/app/core/permissions.py` and already granted. If a wave
  needs a key that is not there, that is a signal the design is wrong — record a
  decision and seed the key properly, the way `0013` did, rather than adding a
  guard that resolves to nothing.
- **The server stays the sole authority** on price, discount, tax and totals.
  Every wave that touches money computes it server-side and ignores the client's
  figure.
- **Every document that has been posted is immutable.** Corrections are new
  documents against the old one, never edits — the rule Phase 4 established for
  sales and Phase 8 enforced with a trigger.
- **The append-only trigger is not applied to a mutable document.** A quotation's
  status changes, so it gets the restricted trigger `0011` gives `sales`, not the
  append-only one. `notification_recipients` carries read flags and is therefore
  mutable too.
- **Money and quantities are strings at the column's own scale.** `NUMERIC(14,2)`
  for money, `NUMERIC(14,3)` for quantities, `NUMERIC(7,4)` for a rate — never a
  float, and never a re-rendered figure that loses its decimals.
- **One definition per concept.** The `low` filter and the dashboard's low-stock
  count must read the same definition; the notification generator and the
  dashboard must read the same computation; the tender list and the till's tender
  buttons must read the same endpoint. Two copies of a rule will disagree, and
  the disagreement will look like a data error.
- **Each wave is independently shippable.** If wave 5 cannot be finished, waves
  1–4 still leave the build green and the screens still say what is missing. A
  half-finished wave leaves the endpoint **absent** — never half-served.
