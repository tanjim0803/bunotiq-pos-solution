---
name: security-review
description: Security review of any BunotiQ change — auth, RBAC, PHI exposure, money/stock integrity, XSS/CSRF, secrets, append-only records. Use before committing or opening a PR, and when touching login, sessions, permissions, prescriptions, payments, stock, sync, file uploads, or settings.
allowed-tools: Read, Grep, Glob, Edit, Write, Bash
when_to_use: Use when the user asks to review changes for security, before committing code that touches auth/RBAC/prescriptions/payments/stock/sync/uploads, or when asked to "check security", "security review", "audit this change", "is this safe to ship", "check for vulnerabilities", "review for PHI/patient data exposure". Also use when the user asks to add a new endpoint, permission, or migration that could weaken access control.
argument-hint: "[optional: path or diff scope to review, e.g. 'backend/app/api/v1/sales' or 'staged changes']"
context: inline
---

# Security Review — BunotiQ Pharmacy POS

A hard-rules security review for a system that handles **patient health
information (PHI)** and **money**. This is a single-pharmacy POS but it holds
prescriptions with clinical notes and customer data — treat every field as
sensitive.

Run this review **before** declaring work done on anything in the sensitive
surface area. Fix what you find; do not just report it.

## Inputs

- `$scope` (optional): a path, directory, or "staged changes" to narrow the
  review. Default: review all changes in the working tree
  (`git status` + `git diff`) plus any files named in the request.

## Goal

Produce a **pass/fail verdict** per rule group, with every finding tied to a
`file:line`, a severity, and a concrete fix. The work is not complete until
every **Critical** and **High** finding is fixed and re-verified.

Severity:
- **Critical** — exploitable data breach, money/stock corruption, or auth bypass.
- **High** — realistic privilege escalation, PHI leakage to unauthorized roles, or a missing control on a money path.
- **Medium** — hardening gap, defense-in-depth missing.
- **Low** — style/defense-in-depth nit.

## Steps

### 1. Establish scope

Determine the files under review.

```bash
git status --short
git diff --stat
git diff --cached --stat
```

If `$scope` is given, resolve it to a file list. Include every file the
change **transitively** affects: a change to `app/services/checkout.py` pulls
in `app/api/v1/sales.py` and the models it touches.

**Success criteria**:
- [ ] A concrete file list exists (no "everything").
- [ ] The diff has been read in full — not just the diff stat.

### 2. Authentication & session review

Check every rule. Cite `file:line` for each pass/fail.

- [ ] Passwords hashed with **Argon2id** (`argon2-cffi`), never bcrypt/MD5/SHA1
      or plaintext.
- [ ] `password_hash` is **never** serialised into an API response. Check the
      Pydantic response model, not just the ORM model.
- [ ] Sessions are **opaque server-side** rows in PostgreSQL, not self-signed
      JWTs. The token stored server-side is a **hash**, not the raw token.
- [ ] Session cookies are `HttpOnly`, `Secure`, and `SameSite=Lax` or
      `Strict`.
- [ ] Session identifier rotates on login **and** on privilege change.
- [ ] Inactivity timeout and absolute expiry are both enforced server-side.
- [ ] Sessions are revoked when a staff member is disabled, a role changes,
      or a password changes.
- [ ] Login is rate-limited, and lockout cannot permanently lock out the
      **owner** account on a local install.
- [ ] `login_attempts` records identifier, time, outcome, and IP.
- [ ] Logout invalidates server-side state — clearing a cookie alone is not
      logout.
- [ ] No hardcoded credentials, default passwords, or bootstrap secrets in
      source. The owner bootstrap must be an explicit runtime flow.

**Success criteria**:
- [ ] Every rule above has an explicit pass/fail verdict.
- [ ] No plaintext or weak password handling found.
- [ ] No credential appears in any response schema.

### 3. Authorization (RBAC) review

- [ ] **Every** protected endpoint has a permission check — a `Depends(...)`
      or an explicit service-level check. A route with no permission dependency
      is a finding, even if the UI hides it.
- [ ] The frontend permission matrix is treated as a **UI aid only**; it is
      never the enforcement point.
- [ ] `prescriptions.clinical_notes.view` is checked **separately** from
      `prescriptions.view`. A cashier with general prescription access must
      still be denied clinical notes.
- [ ] Object-level authorisation is checked, not just role-level. Can this
      staff member access *this specific* record, or only records of this type?
      (e.g. another pharmacy's sale, a prescription outside their location.)
- [ ] List endpoints filter by the caller's permissions, rather than
      returning everything and hoping the UI hides it.
- [ ] Permission codes are checked against the canonical list — no typos
      creating a silently-unreachable permission.
- [ ] Denied access returns **403**, not 404-as-cover, unless hiding existence
      is a deliberate decision for PHI.
- [ ] Audit events are written for permission and role changes.

**Success criteria**:
- [ ] Every route in scope has a permission verdict.
- [ ] Clinical-notes access is proven separately from general prescription access.
- [ ] No "the UI hides the button" reasoning appears in the findings.

### 4. PHI & sensitive-data exposure review

- [ ] Patient age, gender, address, and clinical notes are **not collected**
      without a documented business/legal need.
- [ ] Prescription attachments are stored **outside** the public web root
      (`frontend/public/`) and served through an authorising endpoint.
- [ ] Attachment access is **logged** (who viewed which attachment, when).
- [ ] Response schemas use explicit field lists — no blanket "return the
      ORM object" patterns that leak `password_hash`, internal notes, or
      future-added columns.
- [ ] No PHI is written to **logs**. Check log statements in prescription,
      customer, and dispensing paths for interpolated patient data.
- [ ] No PHI in **client-side** storage beyond the documented minimum.
      IndexedDB caches are reviewed against the offline-scope table.
- [ ] API error responses do not echo user input or include stack traces.
- [ ] `INET`/IP fields and user agents are handled as personal data.

**Success criteria**:
- [ ] No PHI in logs, URLs, or client storage outside the documented minimum.
- [ ] Attachments are unreachable without an authorisation check.
- [ ] All response schemas are explicit field lists.

### 5. Money & stock integrity review

This is the highest-risk area. Money and stock corruption is *silent*.

- [ ] **No float/double** for money anywhere — not in Python, not in SQL, not
      in TypeScript. `NUMERIC`/`Decimal` server-side; JS math is display-only.
- [ ] The **server recalculates** every total. Client-sent totals are ignored,
      not trusted.
- [ ] Sale + items + payments + stock movements + balances + audit event
      commit **atomically** — or none of them do.
- [ ] Stock deduction uses a row lock (`SELECT ... FOR UPDATE`) or an atomic
      conditional `UPDATE ... WHERE quantity >= :n`. No read-then-write.
- [ ] Negative stock is prevented at the database level, not only in Python.
- [ ] Posted `stock_movements`, `sales`, `sale_payments`, and `audit_logs` are
      **immutable** — corrections are reversals, not edits.
- [ ] `audit_logs` is append-only at the application **and** database
      permission level.
- [ ] `Idempotency-Key` is enforced on checkout, payments, returns, and sync —
      and the server actually stores and checks it.
- [ ] Expired, quarantined, and recalled batches cannot be sold.
- [ ] Batch selection respects FEFO by default; overrides are permission-
      gated and audited.
- [ ] Rounding is applied **once**, at a defined place, with a defined rule —
      and the receipt shows the same total as the ledger.

**Success criteria**:
- [ ] Every money path verified atomic.
- [ ] No float arithmetic for money anywhere in the diff.
- [ ] Concurrency-safety argument written out for the stock path (not just
      "it uses a transaction").

### 6. Injection, XSS, CSRF, and input handling review

- [ ] **No SQL string interpolation.** SQLAlchemy expressions or bound
      parameters only. Grep for f-strings/`%`/`+` inside `.where(...)`,
      `.execute(...)`, `text(...)`, and raw SQL.
- [ ] **No `dangerouslySetInnerHTML`** with user-controlled data.
- [ ] Output is encoded by React by default; verify no `dangerouslySet*`
      escape hatches were added.
- [ ] **CSRF** protection is present for cookie-authenticated state-changing
      requests (double-submit token or `SameSite=Strict` plus a token).
- [ ] The `Origin`/`Referer` header is validated where relevant.
- [ ] File uploads validate **content type, extension, size, and filename**;
      filenames are never used as a path directly; the file is written outside
      the web root.
- [ ] Path parameters are validated (no traversal via `../`).
- [ ] CORS is an **explicit allowlist**, not `*`, and never reflects an
      arbitrary `Origin` with credentials enabled.
- [ ] `Content-Security-Policy` in `next.config.ts` is not weakened. Check
      for a wildcard added to `script-src` or `connect-src`.
- [ ] Input is validated at the boundary with Pydantic (backend) and Zod
      (frontend), with **length limits** to prevent resource abuse.
- [ ] Secrets are not logged, not returned in errors, and not in the repo.

**Success criteria**:
- [ ] No string-built SQL in the diff.
- [ ] CSRF protection confirmed for the session-cookie flow.
- [ ] CSP not weakened.

### 7. Offline-sync & idempotency review

- [ ] Client generates UUIDs **before** the first network request; a
      sequential server ID is never the only identifier for an offline record.
- [ ] The operation payload is **immutable** after submission; retries reuse
      the same idempotency key.
- [ ] The server records processed operation IDs and **returns the previous
      result** on a duplicate submission rather than reprocessing.
- [ ] `payload_hash` detects an altered retried payload.
- [ ] An operation is not marked synced until the server confirms it.
- [ ] Offline receipts use a **local provisional** reference; the final
      invoice number is assigned server-side after sync.
- [ ] The UI never shows plain "success" for a locally-stored sale — it
      shows "Pending sync — provisional receipt".
- [ ] A revoked device is denied sync and instructed to purge local data.

**Success criteria**:
- [ ] Idempotency verified end-to-end (client key → server check → stored
      result), not just the header being sent.
- [ ] Provisional-vs-final invoice numbering respected.

### 8. Dependencies, secrets, and configuration review

- [ ] No secrets in the repo, in `.env.example` beyond placeholders, in
      build args, or in CI logs.
- [ ] `.gitignore` covers `.env*`, keys, and local database volumes.
- [ ] New dependencies are justified and pinned; check for a known-vulnerable
      version.
- [ ] Docker images run as a **non-root** user.
- [ ] PostgreSQL is **not** exposed to the LAN or internet — only the API
      connects.
- [ ] Debug mode is off in production config; no `DEBUG = True` in settings
      defaults.
- [ ] Health endpoints do not leak version/dependency detail to unauthenticated
      callers.

**Success criteria**:
- [ ] No secret material anywhere in the diff.
- [ ] Container runs non-root; database not exposed.

### 9. Verify, fix, and report

For each finding: fix it if the fix is clear and low-risk. If the fix is
architectural or risky, stop and ask the user.

Then re-run the checks you can run:

```bash
cd frontend && npm run lint && npm run build
cd backend && ruff check . && mypy app && pytest
```

**Success criteria**:
- [ ] Every **Critical** and **High** finding is fixed and re-verified.
- [ ] Lint, type-check, and tests pass (or the failure is reported with the
      reason).
- [ ] Medium/Low findings are listed with a recommendation.
- [ ] The verdict is stated explicitly: **PASS**, or **FAIL** with the
      blocking list.

## Rules

- **Never** mark a task complete while a Critical or High finding is open.
- **Never** silence a finding by hiding the UI. UI hiding is not access control.
- **Never** weaken a test to make a security check pass.
- Report with `file:line` for every finding. A finding without a location is
  not actionable.
- If a rule genuinely does not apply yet (e.g. uploads before Phase 6), say
  so explicitly rather than silently skipping it.
- Do not invent vulnerabilities to pad the report. "No findings" is a valid
  result when the code is clean.
- Do not refactor beyond the review. Fix the finding; leave the rest alone.
