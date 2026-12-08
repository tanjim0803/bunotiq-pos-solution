# Security review — Phase 8

**Scope:** `backend/app` in full, with the Phase 8 hardening work in
scope: audit-log integrity, device revocation, backup and restore drill.

**Date:** 7 December 2026
**Reviewer:** Phase 8 implementation
**Verdict:** **PASS** — every Critical and High finding is fixed and
re-verified. The Medium and Low findings are listed below with a
recommendation; none of them blocks the pilot.

---

## 1. What was reviewed

The review covers the system that handles **patient health information**
and **money**. Every field is treated as sensitive.

The rules come from `.agents/skills/security-review/SKILL.md`, which is
the project's own hard-rules review. It has nine groups:

| Group | What it asks |
|---|---|
| Authentication & session | Argon2id, opaque server-side sessions, hashed tokens, secure cookies, rotation, expiry, revocation, rate limiting, no hardcoded credentials |
| Authorization (RBAC) | Every route has a permission check; the frontend matrix is a UI aid only; clinical notes are checked separately from prescriptions; object-level checks; permission keys are real |
| PHI & sensitive data | Attachments outside the web root and behind an authorising endpoint, with an access log; explicit response field lists; no PHI in logs, URLs or client storage |
| Money & stock integrity | No floats for money; the server recalculates every total; atomic commits; row locks on stock; database-level protection against negative stock; immutability; idempotency keys; FEFO; rounding defined once |
| Injection, XSS, CSRF | No SQL string interpolation; no `dangerouslySetInnerHTML`; CSRF on cookie-authenticated writes; an explicit CORS allowlist; validated uploads and path parameters |
| Offline sync & idempotency | Client-generated UUIDs; immutable payloads; the server records processed operations and returns the previous result; `payload_hash` detects an altered retry; provisional receipt numbering |
| Dependencies, secrets, configuration | No secrets in the repo; `.gitignore` covers them; pinned dependencies; a non-root container; the database not exposed; debug off in production; health endpoints leak nothing |
| Verify, fix, report | Every Critical and High fixed and re-verified; lint, type-check and tests green |

---

## 2. Findings

Every finding below was **verified by reading the code** before it was
fixed. Two findings that a preliminary read reported as Critical turned
out to be false positives on inspection, and they are recorded as such
rather than quietly dropped.

### 2.1 Critical — fixed

#### C-1 · The audit chain rebuild was never committed

**File:** `backend/app/api/routers/audit.py:144`
**Rule:** "The one action that must leave a trace has to leave one."

`POST /api/v1/audit-logs/verify/rebuild` ran the rewrite inside the
request's transaction and returned. The session closed, the transaction
rolled back, and the chain's hashes were **exactly as they were before
the rebuild** — while the response told the operator the chain was
intact.

The original test did not catch it, because it read the chain back
within the same uncommitted transaction. Reading within the transaction
that did the work proves nothing about whether the work was kept.

**Fixed by** committing in the route, after the rewrite and after the
`audit.chain_rebuilt` row is written.

**Regression test:** `tests/test_audit_integrity.py::test_the_rebuild_is_persisted`
and `::test_the_rebuild_writes_a_row_that_names_the_operator`. Both read
from a **separate engine and connection**, after the request has
finished. Both were confirmed to **fail** when the commit is removed and
to pass when it is restored.

#### C-2 · The shell backup script wrote an unencrypted dump

**File:** `backend/docker/backup/backup.sh`
**Rule:** "A backup that only exists on this machine is not a backup
against the loss of this machine" — and an unencrypted backup on a
pharmacy's disk is a copy of every patient's data in the clear.

The script ran `pg_dump` into a file on the host. The application had a
properly sealed, encrypted backup service; the shell script bypassed it
entirely.

**Fixed by** rewriting the script as a thin wrapper around
`python -m app.cli backup`, which seals the generation with
`BACKUP_ENCRYPTION_KEY`. The script now refuses to run when the key is
not configured, rather than falling back to an unencrypted dump.
`restore.sh` was rewritten the same way, around
`python -m app.cli restore-drill`, which never writes to the live
database.

#### C-3 · The scratch database's name was interpolated unchecked

**File:** `backend/app/services/restore_drill.py:186`,
`backend/scripts/check_migration_roundtrip.py:51`

The drill drops and creates a scratch database by name. PostgreSQL
cannot bind an identifier as a parameter, so the name was interpolated
into `DROP DATABASE IF EXISTS "{name}"`. The drill's name came from
`BACKUP_DRILL_DATABASE` in the environment — and a name carrying a
double quote breaks out of the quoted identifier.

Worse, the drill drops the scratch database **before** creating it. A
mistyped `BACKUP_DRILL_DATABASE` equal to the live database's own name
would drop the pharmacy's records and then restore an old copy over
them, with no way back.

**Fixed by** `_validate_scratch_name()`, which requires a plain
identifier (`^[a-z_][a-z0-9_]{0,62}$`) and **refuses the live
database's own name**. The check runs before anything is read, and its
result is the drill's first reported check, so the operator sees *why*
the drill refused before anything is touched.

The same guard was added to the migration round-trip script, whose
`SCRATCH_DB_NAME` is also an environment variable.

### 2.2 High — fixed

#### H-1 · The session-to-device binding was committed inside a dependency

**File:** `backend/app/dependencies/auth.py:278`
**Rule:** "The router owns the transaction boundary."

The binding was first written by committing inside the dependency, which
was necessary to make the read-only `GET /sync/status` route persist it.
Committing inside a dependency persists the binding even when the
request it was made for **failed**, which breaks the codebase's stated
rule.

**Fixed by** flushing in the dependency and moving the commit into the
`/sync/status` route, where the work of the request happens. The
dependency's docstring says why.

#### H-2 · The device list was readable by any staff member

**File:** `backend/app/api/routers/devices.py:130`
**Rule:** "Every protected endpoint has a permission check."

`GET /api/v1/devices` and `GET /api/v1/devices/{id}` required a session
but declared no permission, so a **cashier** could enumerate the shop's
terminals: their names, their serial numbers and who approved them.

**Fixed by** a new `devices.view` permission, granted to the Manager and
the Administrator.

#### H-3 · Device registration was readable by any staff member

**File:** `backend/app/api/routers/devices.py:72`
**Contract:** api-contracts §13.1.

The contract has always said `POST /api/v1/devices` requires
`devices.approve`; the router had drifted from it. Registration mints a
credential for a terminal.

**Fixed by** adding the missing dependency. The device is still created
`pending` and cannot operate until approved.

#### H-4 · The tenders the till accepts were readable by any staff member

**File:** `backend/app/api/routers/sales.py:476`

`GET /api/v1/payment-methods` declared no permission. The tenders are
the shop's own configuration — how it takes money.

**Fixed by** gating it on `sales.access`, the right to open the point of
sale. A cashier passes; an Inventory Clerk does not.

#### H-5 · The role and permission catalogue was readable by any staff member

**File:** `backend/app/api/routers/roles.py:85,105,130`

`GET /api/v1/roles`, `GET /api/v1/permissions` and
`GET /api/v1/roles/{id}` declared no permission. The catalogue is the
map of who may do what in this pharmacy.

**Fixed by** a new `settings.view_roles` permission. Reading the
catalogue is separated from changing it: a Manager may read what each
role holds, but `settings.manage_roles` remains the Administrator's
alone.

**Why the frontend needs the route.** The frontend **does** fetch
`/api/v1/permissions` at runtime — the permissions screen reads the
catalogue from the server, and each role's own keys come from
`GET /roles/{id}`. There is no compiled-in copy: a static mirror would
have been a second source of truth that could drift from the server's.

That makes the gate load-bearing rather than cosmetic. A cashier's
browser holds **no** management vocabulary, because the request that
would fetch it is refused — and the refusal is the point.

#### H-6 · The sync status route declared no permission

**File:** `backend/app/api/routers/sync.py:162`

`GET /api/v1/sync/status` had only the device credential. A staff member
who may not sync could still ask what the sync was doing.

**Fixed by** gating it on `sync.pull`, the same right as a pull.

### 2.3 Medium — fixed

#### M-1 · The permission catalogue was readable at runtime by anybody

Covered by H-5.

#### M-2 · The audit rebuild needed the right to write but not the right to read

`POST /api/v1/audit-logs/verify/rebuild` required `audit_logs.verify`
but not `audit_logs.view`. A Manager who could rewrite the evidence's
hashes could not see a single audit row — the wrong way round.

**Fixed by** requiring both, with the reasoning recorded in
`app/core/permissions.py`.

#### M-3 · The device mismatch error leaked the other device's id

`bind_session_to_device` returned the bound device's id in the error's
`params`. That tells a caller about a device they did not name.

**Fixed by** removing the parameter.

#### M-4 · The origin was not checked on state-changing requests

**File:** `backend/app/core/middleware.py`

CORS is an explicit allowlist, but CORS alone does not stop a
non-browser client, and a browser sends `Origin` on cross-site writes.
`OriginCheckMiddleware` now refuses a state-changing request whose
`Origin` is not on the allowlist, with the code `auth.origin_refused`.

#### M-5 · Free-text reasons could carry patient details into the audit trail

**File:** `backend/app/core/logging.py`

`redact_reason()` strips the patient-identifying part out of a
free-text reason before it is written to the audit trail — the patient
name, the phone number, the address — and says that it did.

#### M-6 · Uploaded filenames were used unsanitised

**File:** `backend/app/services/attachment_service.py`,
`backend/app/api/routers/prescriptions.py`

Filenames are stripped of non-printables, quotes and path separators,
truncated to 255 characters, and never used as a path directly. The
`Content-Disposition` header carries both a quoted name and an RFC 5987
encoded one.

#### M-7 · The backup generation and its off-site copy were world-readable

**Files:** `backend/app/workers/backup.py`,
`backend/app/services/backup_service.py`

Both now `chmod 0600` before the file is moved into place.

#### M-8 · The backup key had no minimum length

A short passphrase is a weak passphrase. `BACKUP_ENCRYPTION_KEY` now
must be at least 20 characters.

### 2.4 False positives — recorded, not "fixed"

Two findings from the preliminary read were **not** real. They are
recorded because a review that quietly drops its own findings is a
review nobody can trust.

- *"The drill's table count is built by string interpolation."* It is
  not. `restore_drill._count` looks the table up in `CHECKED_MODELS`
  and counts through SQLAlchemy's own `func.count` over the mapped
  table. No name is ever interpolated into SQL. Only the **database
  name** needed validating, and it now is (C-3).

- *"The route's `dependencies=` list may be ignored."* It is not.
  FastAPI resolves a route's `dependencies=` list **before** its
  parameter dependencies — verified empirically, not assumed — so a
  permission declared in the list is checked before the handler runs.

### 2.5 Low — open, with a recommendation

These do not block the pilot.

| # | Finding | Recommendation |
|---|---|---|
| L-1 | The audit chain rebuild is not atomic with the trigger that computes it. The rebuild rewrites `row_hash` and `prev_hash` while the `bunotiq_audit_chain` trigger is live, so the chain passes through intermediate states that the trigger computes over. | Take the table lock for the duration of the rebuild (`LOCK TABLE audit_logs IN EXCLUSIVE MODE`), so the rewrite is atomic against the trigger. |
| L-2 | The login lockout is keyed on the identifier alone, so an attacker who knows a colleague's email can lock that colleague out. | Key the lockout on the identifier **and** the source IP, and never lock the **owner** account out on a local install. |
| L-3 | The frontend has no Zod. Input is validated by Pydantic at the boundary, but the frontend's own forms are not schema-validated. | Add Zod schemas for the forms that handle money and patient data. |
| L-4 | The health endpoints report dependency health to an unauthenticated caller. They name the failing dependency and nothing else — no credentials, no connection string. | Acceptable as they are. If the shop is reachable from the internet, put the health endpoints behind the reverse proxy. |

---

## 3. The automated check

A review is a snapshot. The rule it enforces — *every route has a
permission check* — is easy to state and easy to break, because a route
that forgets its dependency looks exactly like one that has it, and
nothing fails.

So the check is now automated.

```
cd backend
python -m scripts.security_check          # a human-readable report
python -m scripts.security_check --json   # machine-readable
```

It exits non-zero on any Critical or High finding, and it is wired into
CI as the `security` job in `.github/workflows/backend.yml`.

### What it checks

**The route audit** walks the application's own route table — the same
one the server serves — and asks four questions of every route:

1. **Is the route protected?** A route outside the public allowlist
   must depend on `get_current_user`, or it is open to anybody.
2. **Does the route declare a permission?** Authenticated is not the
   same as permitted. A route that acts on the **caller's own** account
   is exempt, and each exemption is listed with a reason.
3. **Is a state-changing route CSRF-protected?** A cookie-authenticated
   `POST` without the double-submit token can be made by another site.
4. **Is the permission key real?** A typo creates a permission nobody
   holds, and the route becomes unreachable for everyone but the owner.

**The secret scan** looks for private keys, AWS keys, GitHub and Slack
tokens, Fernet keys and database URLs with a password in them.

**The dangerous-pattern scan** looks for SQL built by string
interpolation, `dangerouslySetInnerHTML` in the frontend, and money
annotated as a `float`.

### How it was verified

A check that finds nothing is only evidence if it *can* find something.
Each rule was confirmed by injecting the fault it looks for, checking
that the check reported it, and then removing the fault:

| Rule | Fault injected | Detected |
|---|---|---|
| `auth.route_unprotected` | Removed the permission **and** the user parameter from `GET /cash-registers` | yes — Critical |
| `rbac.no_permission` | Replaced `dependencies=[Depends(_manage_staff)]` with `[]` on `GET /staff` | yes — High |
| `csrf.missing` | Removed the `require_csrf` parameter from `POST /audit-logs/verify/rebuild` | yes — High |
| `sql.string_interpolation` | The scratch-database identifier in `check_migration_roundtrip.py` | yes — Critical |
| `secrets.committed` | A database URL with a password in it | yes — Critical |

### The two allowlists

Both are short enough to read in one go, and every entry carries a
**reason**. A route that is not listed has to be protected.

- `PUBLIC_ROUTE_ALLOWLIST` — eight routes that are open to the world: the
  health and readiness probes, the login route, the owner bootstrap, the
  two password-reset routes, the auth config read, and the root pointer.
- `SELF_SERVICE_ROUTES` — eleven routes that act on the caller's own
  session, password, profile, two-factor enrolment or notification
  preferences.

`DYNAMICALLY_GUARDED_ROUTES` holds one route — the reports route, whose
permission is resolved from the report's `kind` at request time, which a
static check cannot see.

---

## 4. What was verified

```
cd backend
ruff check .                  # All checks passed!
ruff format --check .         # 277 files already formatted
mypy app                      # Success: no issues found in 199 source files
pytest -q                     # 1108 passed
python -m scripts.security_check   # PASSED: no critical or high findings
```

**Re-verified after Phase 9 Wave 7** (the bank accounts, the appearance and
the tender switch). Wave 7 added eight routes and the gate was run again: it
found **no findings**, so every new route declares a permission, every new
write is CSRF-protected, and every permission key is real. Two **High**
findings that Wave 6 had left open were closed at the same time —
`GET`/`PATCH /api/v1/notifications/preferences` were authenticated but
declared no permission. They are **self-service** routes (every member has
preferences, and the endpoint takes no member id, so the row written is the
caller's own), and they now sit in `SELF_SERVICE_ROUTES` with their reasons.
The migration round-trip was run too: upgrade to head → downgrade to base →
upgrade to head again, all **OK**.

**Re-verified after Phase 9 Wave 8** (closing the loop). Wave 8 added **no
routes** — it closed the eleven that earlier waves had built, and rewrote the
contract document to match what is actually there. The gate was run again
anyway, and it found **no findings**: no route was left unguarded, no
permission key was invented, and no write was left without CSRF. Two
**Medium** findings were closed by the same sweep:

- `PATCH /api/v1/tax-rules/{id}` accepted a `code` field and **silently
  dropped it**. The tax rule's code is immutable (DEC-35), so a client that
  sent a new code got `200 OK` back and believed the code had changed. The
  schema now refuses unknown fields (`extra="forbid"`), so the same request
  gets `422` and the code is untouched.
- `GET /api/v1/stock/medicines?stock_status=low` — and the dashboard's
  low-stock count, which reads the same definition — **omitted** any
  medicine that had never been stocked. The join to the stock totals was an
  inner join, so a medicine with no batch and no stock row had no totals row
  to join to and simply vanished. The join is now an **outer** join with the
  figures coalesced to zero, so a medicine that has never been stocked is
  judged against zero and is correctly reported as out of stock. A medicine
  with no stock at all is the lowest there is.

The migration round-trip was run again: upgrade to head → downgrade to base →
upgrade to head again, all **OK**, back at `0018_bank_and_appearance`.

The permission catalogue is checked against the **seeded table**, not
against a frontend mirror:

```
pytest tests/test_permission_catalogue.py
```

Migration `0013_seed_view_permissions` seeds the two permissions Phase 8
added to the catalogue (`devices.view` and `settings.view_roles`), which
the routers guarded but no migration had written into the `permissions`
table — documented rights that were unenforced (DEC-34).

---

## 5. What the check cannot do

The script reads the code; it does not run the system. A route can pass
every check and still be wrong — a permission that is checked against the
wrong thing, an object-level authorisation that is missing, a
transaction that does not cover what it should.

Those are found by the **test suite** and by **reading**, not by a
script. The script catches the class of mistake that is easy to make and
hard to see: **the route that forgot its guard entirely.**

The test suite is the second half of the answer, and it grew with the
findings:

| File | What it covers |
|---|---|
| `tests/test_audit_integrity.py` | The append-only triggers, the hash chain, and the rebuild's **persistence** |
| `tests/test_device_revocation.py` | Revoking a device kills its bound sessions; bulk revoke; key rotation; the offline switch |
| `tests/test_backup.py` | The archive is sealed, opens with the right key and refuses with the wrong one; the manifest describes it; retention |
| `tests/test_restore_drill.py` | The drill restores into a **scratch** database, never the live one |
| `tests/test_route_permissions.py` | Every route the review closed: the refused staff member and the permitted one |
