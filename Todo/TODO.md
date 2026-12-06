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
- [ ] 6. Phase 3 — Catalogue & inventory reads: categories, brands, units, forms, manufacturers, medicines, barcodes, batches, expiry, stock levels, ledger, seed reference data
- [ ] 7. Phase 4 — Online POS slice: search and barcode lookup, FEFO batch selection, cart validation, transactional checkout, payments, stock movements, receipt, idempotency and concurrency tests
- [ ] 8. Phase 5 — Offline POS & sync: PWA shell and service worker, IndexedDB, outbox, push/pull, conflict and retry UI, provisional receipts
- [ ] 9. Phase 6 — Customers, purchases, prescriptions: customers and groups, customer ledger, suppliers, POs with lines, GRNs creating batches, purchase returns, prescription line editor, dispensing linked to sale
- [ ] 10. Phase 7 — Finance & reporting: cash register sessions and close/variance, expenses, other income, balances, all seven reports verified against manual examples
- [ ] 11. Phase 8 — Hardening: backup and restore drill, device revocation, security review, audit-log integrity, printer compatibility, upgrade and rollback, installation and staff guides, pilot deployment

## Frontend To-Do List
- [x] 1. Set Up the Frontend Project Architecture Using Next.js
- [ ] 2. Configure Docker for the Frontend
- [ ] 3. Create the Required Files and Folders Based on the Backend API Documentation
- [ ] 4. Plan Frontend Sprints
- [ ] 5. Develop the Frontend Sprint by Sprint
- [ ] 6. Perform Frontend Testing Through Test Automation

### Frontend Integration Sequence (spec §13)
- [ ] 1. Typed API client and common error handler
- [ ] 2. Authentication and session handling
- [ ] 3. TanStack Query hooks for catalogue and list pages
- [ ] 4. Replace static category, brand, unit and medicine arrays with API calls
- [ ] 5. Loading, empty, error and permission-denied states on every page
- [ ] 6. Wire inventory read pages
- [ ] 7. Wire create and update forms with server validation
- [ ] 8. Build the POS flow against the online API (cart → batch → payment → receipt)
- [ ] 9. Add IndexedDB and offline state (only after online checkout is correct)
- [ ] 10. Add visible sync status and stale-data indicators
- [ ] 11. Add report APIs and remove hardcoded dashboard metrics
- [ ] 12. Extract the message catalogue per module as each module is touched
- [ ] 13. Move the app under `[locale]` and add the language switcher (en + bn)

## Known Defects to Fix (spec §16)
- [ ] 1. POS cart line is `{id, qty}` against aggregate stock — no batch, expiry or FEFO
- [ ] 2. Both POS footer buttons clear the cart; no payment step
- [ ] 3. `TAX_RATE = 0.1` hardcoded; Tax Settings page ignored
- [ ] 4. POS search does not match barcode despite the scanner hint
- [ ] 5. `generic` means dosage form on POS but INN name on inventory
- [ ] 6. Customer-group discount defined but never applied at the till
- [ ] 7. Administrator has 24 of 41 permissions; "All Access" tag is hardcoded
- [ ] 8. No Prescriptions permission group; clinical notes visible to every role
- [ ] 9. `nav-data.ts` has no `permission` field; every nav item renders for everyone
- [ ] 10. `formatCurrency` hardcodes USD — must be BDT
- [ ] 11. No date formatter exists
- [ ] 12. Reference numbers use 20+ inconsistent schemes; `TXN-` used for two concepts
- [ ] 13. GRN table column "PO #" filled with `PUR-` values
- [ ] 14. Stock adjustments missing the `restock` type; `Expiry` has no tile
- [ ] 15. Sales-return statuses differ from purchase-return statuses
- [ ] 16. "Senior" vs "Senior Citizen" spellings; five language options with no behaviour
- [ ] 17. `RowMenu` and `ViewButton` have no handlers
- [ ] 18. Barcode SVG is decorative, not scannable
- [ ] 19. Catch-all route renders "Coming soon" instead of 404
- [ ] 20. Reference-data dropdowns are truncated subsets (6 of 10 categories, 5 of 6 brands, 5 of 8 units)
- [x] 21. `backend/app/main.py` uses `allow_origins=["*"]` with credentials — now an explicit allowlist from `CORS_ORIGINS`, with `Idempotency-Key`, `X-CSRF-Token` and `X-Correlation-ID` allowed and `X-Correlation-ID` exposed. A disallowed origin receives no `Access-Control-Allow-Origin`
- [x] 22. `backend/app/config.py` is JWT-based; `backend/.env` holds a committed secret — the JWT configuration is replaced by opaque server-side session settings (`SECRET` has no default and is a `SecretStr`), and `backend/.env` is gitignored with `.env.example` as the committed template
- [x] 23. `backend/app/api/routes.py` was empty — `master_router` did not exist, so `app.main` raised `ImportError` and the API could not boot at all
- [x] 24. Interactive API docs (`/docs`, `/redoc`, `/openapi.json`) were exposed in the production container — now disabled when `APP_ENV=production`, re-enabled with `ENABLE_API_DOCS=1`
