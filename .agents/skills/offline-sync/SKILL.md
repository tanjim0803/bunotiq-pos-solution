---
name: offline-sync
description: BunotiQ offline-first POS — client UUIDs, immutable outbox payloads, idempotent server replay, provisional receipts, stock-conflict policy, device trust and revocation, offline cache hygiene. Use when working on the service worker, IndexedDB stores, outbox queue, sync push/pull endpoints, device registration, or any offline sale flow.
allowed-tools: Read, Grep, Glob, Edit, Write, Bash
when_to_use: Use when the user asks to implement or change offline behaviour, the service worker, IndexedDB/Dexie stores, the pending-operations outbox, sync push/pull, device registration or revocation, offline catalogue snapshots, provisional receipts, or stock-conflict handling. Examples: 'add offline mode', 'sync is duplicating sales', 'service worker caching', 'device registration', 'outbox retries', 'offline stock conflict'.
argument-hint: "[optional: which part of the offline flow, e.g. 'outbox', 'push endpoint', 'service worker', 'device trust']"
context: inline
---

# Offline Sync — BunotiQ Pharmacy POS

Offline support is **not** "cache the pages." A sale made offline must be
recorded safely, get a stable unique ID, be protected from duplicate
submission, and reconcile with the server **without silently overselling
stock**.

This is the highest-complexity area in the product and the place where
silent data corruption happens. A duplicated sale looks like revenue. A
missing sale looks like theft. Oversold stock is a regulatory problem.

## Inputs

- `$scope` (optional): `outbox`, `push`, `pull`, `service-worker`,
  `indexeddb`, `device-trust`, `conflicts`, or `cache-hygiene`.
  Default: the whole offline flow.

## Goal

An offline sale on a registered device that, after reconnection, lands on the
server **exactly once**, carries the correct final invoice number, and never
causes the server to oversell — with every pending/failed/conflicted
operation visible to staff.

The three invariants, all of which must hold:
1. **Exactly-once** — server-side effect happens once, even under retry.
2. **Immutable intent** — what the cashier saw is what gets recorded.
3. **No silent loss** — nothing disappears without a human seeing it.

## Steps

### 1. Read the current implementation

- Frontend: `src/lib/db/` (Dexie), `src/lib/offline/` (outbox, sync engine),
  `src/lib/permissions`/session handling, `frontend/src/next.config.ts` (SW
  config).
- Backend: `app/api/v1/sync/`, `app/services/sync.py`, the `devices`,
  `sync_operations`, `sync_cursors` models.
- Device trust: `app/api/v1/devices.py`, `app/core/security.py`.

Today none of this exists — the frontend has no IndexedDB, no service worker,
and no sync layer. If you are building this from scratch, follow the order in
the steps below.

**Success criteria**:
- [ ] You know exactly which pieces exist vs. must be built.
- [ ] You have identified the offline-capable device policy (from Phase 0 in
      `Todo/TODO.md`) — **decided: bounded allowance** (DEC-1). A limited
      quantity per registered device is reserved server-side before disconnect.
      The allowance size is a configured setting.

### 2. Device trust (build this FIRST)

Offline mode is only safe for **registered, approved** devices.

- [ ] `devices` table: stable UUID, name, type (desktop/tablet/mobile),
      `device_key_hash` (hash of a device credential), `registered_by`,
      `approved_by`, `is_offline_enabled`, `status`
      (pending/active/revoked), `registered_at`, `last_seen_at`,
      `last_sync_at`, `revoked_at`, `revocation_reason`.
- [ ] Registration requires **owner/admin approval** — a device is not
      offline-eligible the moment it self-registers.
- [ ] Device identity is a **credential**, never a browser fingerprint.
      Fingerprints are spoofable and unstable.
- [ ] The device credential is stored hashed server-side, like a password.
- [ ] A revoked device is **denied sync** immediately and is instructed to
      purge its local sensitive cache.
- [ ] Revocation is audited.

**Success criteria**:
- [ ] An unregistered device cannot push operations.
- [ ] A revoked device is rejected on its next sync attempt.
- [ ] Revocation produces an audit event.

### 3. IndexedDB schema (Dexie)

The local database is **not** a second PostgreSQL database. Store only what
the offline workflows require.

| Store | Purpose |
| --- | --- |
| `app_meta` | Schema version, device ID, active locale, last successful sync time |
| `medicines` | Cached medicine catalogue |
| `categories`, `brands`, `units` | Reference data |
| `batches` | Last-synced batch snapshots (expiry, cost) |
| `stock_snapshots` | Last-synced stock by batch/location |
| `customers` | Authorized cached customer data only |
| `payment_methods` | Cached payment-method configuration |
| `user_permissions` | Last-synced permission snapshot |
| `pending_operations` | The outbox |
| `sync_conflicts` | Operations requiring review |
| `local_sales` | Locally created sales + provisional receipts |

- [ ] Schema versions are explicit — Dexie `version(n).stores(...)`.
- [ ] Migrations between versions are tested; a schema bump must not drop a
      pending sale.
- [ ] The active **locale** lives in `app_meta` so an offline device still
      renders in the right language.
- [ ] No PHI beyond the documented minimum is cached. Prescription records
      are **not** cached offline by default.
- [ ] A "clear local data" action exists and wipes every store.

**Success criteria**:
- [ ] Schema is versioned and migratable.
- [ ] A pending sale survives a schema upgrade.
- [ ] No unapproved data category is cached.

### 4. The outbox operation format

Every offline write is one durable operation:

```json
{
  "operation_id": "UUID",
  "device_id": "UUID",
  "operation_type": "sale.create",
  "schema_version": 1,
  "client_created_at": "2026-12-03T09:15:00Z",
  "idempotency_key": "UUID",
  "payload_hash": "sha256:...",
  "payload": { "local_sale_id": "UUID", "items": [], "payments": [] },
  "status": "pending"
}
```

- [ ] `operation_id` is a client-generated UUID, created **before** the first
      network request.
- [ ] A sequential server ID is **never** the only identifier for an
      offline-created record.
- [ ] `payload` is **immutable** after submission. To change a sale, create a
      new operation (a return, an adjustment) — never mutate history.
- [ ] `idempotency_key` is generated once and **reused on every retry**.
- [ ] `payload_hash` is computed over the payload so the server can detect an
      altered retry.
- [ ] `status` is one of `pending` / `syncing` / `synced` / `failed` /
      `conflict`.
- [ ] `client_created_at` preserves the original business time.

**Success criteria**:
- [ ] The operation record is written to IndexedDB **before** any network
      attempt, so a crash mid-request cannot lose the sale.
- [ ] The payload cannot be mutated after creation.

### 5. Sync protocol

Request/response, not streaming, for v1.

**Push:**

```text
POST /api/v1/sync/push
```

1. Client reconnects and authenticates; confirms the device is still
   registered and not revoked.
2. Client sends a batch of pending operations **in creation order**.
3. Server validates each operation, checks the idempotency key, and
   processes it in its own transaction.
4. Server returns a per-operation result: `accepted` / `already_processed` /
   `rejected` / `conflict`.
5. Client marks `accepted` and `already_processed` as synced.
6. `rejected` and `conflict` stay visible for staff review.

- [ ] The server records processed operation IDs and, on a duplicate
      submission, returns the **previous result** instead of reprocessing.
- [ ] Each operation is processed in **its own transaction** — one failure
      does not block the batch.
- [ ] An operation whose `payload_hash` differs from the stored one is
      rejected as a conflict, not silently reprocessed.
- [ ] Server rejects operations from revoked/unknown devices.

**Pull:**

```text
GET /api/v1/sync/pull?cursor=...
```

- [ ] The server returns changes **since the client's cursor**, per resource
      type.
- [ ] The client applies changes to its local snapshots and records the new
      cursor only after a successful apply.
- [ ] Pull is scoped by the client's permissions — a cashier's device never
      pulls clinical notes it may not read.
- [ ] `sync_cursors` tracks `last_version` per `device_id` + `resource_type`.

**Success criteria**:
- [ ] Pushing the same operation twice yields one server-side effect and two
      identical acknowledgements.
- [ ] A revoked device is rejected at push.
- [ ] A partial batch failure does not lose the successfully applied
      operations.
- [ ] A duplicated `payload_hash` is flagged as a conflict.

### 6. Stock conflict policy — the oversell question

Offline devices **cannot** know the current stock if another device sells the
same batch while disconnected. This is a business-consistency problem, not a
UI problem.

The chosen policy (from Phase 0) is **bounded allowance** — DEC-1. The
alternatives, and why they were not chosen:

- **Bounded allowance (in force)** — a limited quantity per registered
  terminal is reserved server-side before disconnection. The allocation is
  recorded, so the server knows what the device was entitled to sell. The size
  of the allowance is a configured setting.
- **Strict** — offline checkout is blocked for items whose quantity cannot be
  safely reserved. Safest, but a terminal that loses its network link then
  cannot sell at all. This is the fallback if the pilot runs more terminals
  than the allowance was sized for.
- **Pending sale with manager review** — accept locally, reconcile later.
  Not chosen: it permits negative stock, which the database-level
  `CHECK (quantity_on_hand >= 0)` exists to prevent.

- [ ] The policy is **implemented server-side**, not just described.
- [ ] The allocation is recorded so the server knows what the device was
      entitled to sell.
- [ ] The UI shows that offline stock is a **snapshot** and displays its
      last-sync timestamp.
- [ ] If the server later finds the sale exceeds reality, the conflict is
      surfaced for a manager — never silently corrected.
- [ ] Negative stock is impossible without an explicitly authorised policy.

**Success criteria**:
- [ ] The policy is enforced in code, with a test.
- [ ] The staff-facing warning about snapshot stock exists.
- [ ] Conflicts are routed to review, not auto-resolved.

### 7. Provisional receipts and final numbering

- [ ] An offline sale prints a **provisional receipt** using a **local**
      reference (not a server invoice number).
- [ ] The UI never shows a plain "success" for a locally-stored sale — it
      shows "Pending sync — provisional receipt".
- [ ] After sync, the server assigns the final invoice number and the local
      record is updated to show it.
- [ ] The final receipt can be re-printed after sync.
- [ ] The local reference and the final invoice number are both retained, so
      the trail from provisional to final is auditable.

**Success criteria**:
- [ ] No offline path produces something that looks like a final invoice.
- [ ] Post-sync the sale shows the server's final number.

### 8. Service worker behaviour

The service worker should:

1. Cache the application shell and static assets.
2. Make the installed application open when the network is unavailable.
3. **Avoid caching authenticated API responses indiscriminately.**
4. **Never treat a cached API response as proof that a write succeeded.**
5. Notify the app about connectivity and service-worker update state.
6. **Avoid silently replacing an active service worker during a sale.**
7. Support an explicit update/reload flow.
8. Precache the `en` + `bn` message bundles so an offline device still
   renders in the user's language.

- [ ] The update flow is explicit — the app prompts, the user accepts.
- [ ] A service-worker update never interrupts an in-progress sale.
- [ ] Offline data purge on revocation is wired to the SW caches as well as
      IndexedDB.

**Success criteria**:
- [ ] Offline shell loads with the network down.
- [ ] An update during a sale does not break the sale.
- [ ] Both message bundles are available offline.

### 9. Sync triggers and visibility

- [ ] Sync runs on app open and on return to the foreground — **do not rely
      exclusively on Background Sync**, whose support varies by browser and
      OS.
- [ ] A manual "Sync now" action exists.
- [ ] A header indicator shows sync state: idle, syncing, pending count,
      failed count, offline.
- [ ] A conflict review screen lists operations needing human resolution with
      enough context to decide.
- [ ] Retries use **exponential backoff with jitter**, and give up after a
      bounded number of attempts so a permanently-rejected operation surfaces
      rather than looping forever.
- [ ] A permanently-failed operation is visible to staff — it never just
      disappears.

**Success criteria**:
- [ ] Pending/failed/conflicted counts are visible.
- [ ] A stuck operation becomes visible rather than retrying forever.

### 10. Verify

```bash
cd frontend && npm run lint && npm run build
cd backend && ruff check . && mypy app && pytest
```

Required tests:

- [ ] Duplicate push of the same operation → one server-side effect.
- [ ] Altered `payload_hash` on retry → rejected as conflict.
- [ ] Revoked device → push rejected.
- [ ] Partial batch failure → other operations still applied.
- [ ] Offline sale → reconnect → exactly one sale on the server.
- [ ] Offline receipt is provisional; final number assigned post-sync.
- [ ] Outbox survives a page refresh and an app restart.
- [ ] Offline device renders in Bangla.

**Success criteria**:
- [ ] All eight tests exist and pass.
- [ ] Lint, type-check, and build are clean.

## Rules

- **Client UUIDs first.** Generate before the first network request.
- **Immutable payloads.** Correct history with new operations, never edits.
- **Same key on every retry.** A new key on retry means a duplicate sale.
- **The server is the deduplication point.** Client-side dedup is a
  convenience, not the guarantee.
- **Never auto-resolve a conflict.** A human decides.
- **Offline data is minimised.** Cache the documented set; nothing more.
- **Never mark synced until the server confirms it.**
- **Provisional receipts must look provisional.**
- PWA ≠ native app. Background Sync, storage limits, and printer access vary
  by browser and OS — always have a foreground sync path.
- Don't fake the sync layer. If the backend isn't there, build the service
  honestly.
- Don't refactor beyond the task.
