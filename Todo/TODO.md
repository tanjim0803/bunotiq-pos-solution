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
- [ ] 4. Phase 1 — Backend foundation: settings from env, PostgreSQL + first Alembic migration, structured logging, health/readiness, pytest and CI
- [ ] 5. Phase 2 — Auth & access: staff model, Argon2id, server-side sessions (replace the JWT config), roles and permissions, server-enforced RBAC, device registration and approval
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
- [ ] 21. `backend/app/main.py` uses `allow_origins=["*"]` with credentials
- [ ] 22. `backend/app/config.py` is JWT-based; `backend/.env` holds a committed secret
- [x] 23. `backend/app/api/routes.py` was empty — `master_router` did not exist, so `app.main` raised `ImportError` and the API could not boot at all
- [x] 24. Interactive API docs (`/docs`, `/redoc`, `/openapi.json`) were exposed in the production container — now disabled when `APP_ENV=production`, re-enabled with `ENABLE_API_DOCS=1`
