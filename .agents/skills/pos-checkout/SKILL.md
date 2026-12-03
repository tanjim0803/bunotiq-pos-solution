---
name: pos-checkout
description: Build or change the pharmacy POS checkout path — cart, batch selection, FEFO, server-authoritative pricing, payment capture, atomic stock deduction, receipt/invoice. Use when working on the POS screen, cart state, checkout endpoint, sale service, payments, receipts, or stock deduction on sale.
allowed-tools: Read, Grep, Glob, Edit, Write, Bash
when_to_use: Use when the user asks to build, change, or review the POS checkout flow, cart, medicine search, barcode scanning, batch picker, payment dialog, sale creation, receipt/invoice rendering, or stock deduction during a sale. Examples: 'add checkout', 'the cart total is wrong', 'wire the POS to the API', 'implement sale endpoint', 'batch picker shows expired items', 'receipt print layout'.
argument-hint: "[optional: which part of the checkout path, e.g. 'cart validation', 'payment capture', 'receipt rendering']"
context: inline
---

# POS Checkout — BunotiQ Pharmacy POS

The counter workflow is the **primary** workflow of this product: *search or
scan a medicine → select a batch → add to cart → validate → take payment →
deduct stock → produce a receipt*. Get this right and the rest of the product
follows.

This skill covers building and changing that path. It is not a generic
checkout guide — the pharmacy specifics (batch, expiry, FEFO, unit
conversion, provisional offline receipts) are the whole point.

## Inputs

- `$scope` (optional): the sub-area of checkout to work on —
  `cart`, `search`, `batch`, `pricing`, `payment`, `stock`, or `receipt`.
  Default: the whole path.

## Goal

A checkout that is **correct under concurrency, retry, and failure** — never
oversells, never double-charges, never partially records a sale, and always
produces a receipt matching the ledger.

The three failure modes that matter, in order:
1. **Overselling** — two terminals sell the last unit.
2. **Duplicate sale/payment** — the browser retries after a timeout.
3. **Partial transaction** — payment recorded but stock not deducted.

All three must be provably impossible, not just unlikely.

## Steps

### 1. Read the current implementation

Before changing anything, read the existing path end to end:

- Frontend: `frontend/src/app/(dashboard)/sales/pos/page.tsx`, the cart
  store (`src/store/`), `src/lib/api/`, `src/lib/query/`.
- Backend: the sale route (`app/api/v1/sales.py`), `app/services/checkout.py`,
  `app/services/pricing.py`, `app/services/fefo.py`, `app/services/stock.py`,
  the `sales` / `sale_items` / `sale_payments` / `stock_movements` models.

Note what is real vs. hardcoded. Today the POS page is a **static prototype**
with inline mock arrays — if there is no API yet, you are building the
service layer, not wiring an existing one.

**Success criteria**:
- [ ] Every file in the path has been read.
- [ ] You can state which parts are real and which are mock.
- [ ] You know where the money and stock totals are currently computed.

### 2. Model the sale domain correctly

The sale is not a generic order. It has:

- **Batch selection.** Every line references a specific
  `medicine_batches` row, with its own expiry and unit cost. A sale of
  "Paracetamol" is really a sale of "Paracetamol 500mg, batch B-2214,
  expires 2027-03".
- **Expiry.** Expired batches cannot be sold. Quarantined and recalled batches
  cannot be sold.
- **FEFO.** Default batch suggestion is First Expiry, First Out.
- **Unit conversion.** Box → strip → tablet. Conversions are **per medicine**
  (a strip may hold 10 or 14 tablets depending on the product) — never a
  global factor.
- **Snapshots.** Medicine name, batch number, expiry, unit cost, tax rate,
  and discount are frozen onto the sale line. A later price change must not
  alter a historical invoice or its COGS.
- **Payments.** A sale may be settled by multiple methods (cash + card +
  mobile). Change is computed against the sum of payments.

**Success criteria**:
- [ ] The sale model carries batch, expiry, unit, and cost snapshots.
- [ ] Unit conversion resolves per-medicine.
- [ ] Nothing in the sale depends on mutable master data at read time.

### 3. Cart state (frontend)

- [ ] Cart lives in the **Redux slice** (transient UI state), not in
      TanStack Query and not in IndexedDB.
- [ ] Cart lines carry: `medicine_id`, `batch_id`, `quantity`, `unit_id`,
      `discount`, and the **snapshot values shown to the customer**.
- [ ] Changing quantity re-validates against available stock (from the query
      cache) and re-fetches if the cached snapshot is stale.
- [ ] Cart survives a page refresh within a session (Redux persistence) but is
      **not** the source of truth for a committed sale.
- [ ] Removing a line, clearing the cart, and applying a discount all update
      totals through the same helper — no duplicated total maths.
- [ ] Discounts are clamped by the **customer group's** `max_discount_percent`
      and by the staff member's `sales.discount.apply` permission.
- [ ] The cart shows a visible warning when its stock data is a stale
      snapshot (offline or stale cache), including the last-sync timestamp.

**Success criteria**:
- [ ] No server entity is duplicated in Redux.
- [ ] Total calculation lives in exactly one place.
- [ ] Discount limits are enforced in the UI *and* server-side (the UI check
      is convenience, not security).

### 4. Cart validation API (server)

A single endpoint validates the whole cart and returns authoritative pricing.

```text
POST /api/v1/sales/validate
```

- [ ] Validates every line: medicine active, batch exists, batch not
      expired/quarantined/recalled, quantity positive, unit valid, unit
      conversion defined, quantity available.
- [ ] **Recalculates** unit price, discount, tax, and totals from the
      database. Any client-sent price is **ignored**, not compared.
- [ ] Suggests a FEFO batch when the client did not specify one.
- [ ] Returns per-line problems (machine-readable codes, not prose) so the
      UI can show them in Bangla or English.
- [ ] Returns the authoritative total the client must display.

**Success criteria**:
- [ ] A tampered client price does not change the returned total — there is a
      test proving it.
- [ ] Errors are codes the frontend can translate.
- [ ] Expired batch is rejected with a distinct code.

### 5. Payment capture

- [ ] The payment dialog supports **multiple methods per sale**, each with an
      optional `reference_number` (card auth code, MFS transaction ID).
- [ ] The client sends a **generated `Idempotency-Key`** with the checkout
      request. The key is created once per checkout attempt and **reused on
      retry** — a retry must not create a second sale.
- [ ] Change (`paid - total`) is computed **server-side** and returned. The
      client may display its own estimate, but the server value is final.
- [ ] Cash-register session, if open, is recorded against the sale.
- [ ] Overpayment beyond change is handled by an explicit policy (reject or
      record as customer credit) — not silently absorbed.

**Success criteria**:
- [ ] Idempotency key present on the request and honoured server-side.
- [ ] Retry with the same key returns the original sale, not a new one.
- [ ] Change is server-computed.

### 6. Atomic checkout transaction (server — the critical step)

The checkout service performs **one** transaction:

```text
BEGIN
  lock stock rows (SELECT ... FOR UPDATE) for each line's batch+location
  verify available quantity >= requested
  insert sale
  insert sale_items (with cost/name/batch/expiry snapshots)
  insert sale_payments
  insert stock_movements (negative, type=sale)
  update stock_levels (on_hand, available)
  insert customer_transactions (if customer)
  insert cash_movements (if cash register session)
  insert audit_logs (sale.posted)
COMMIT  -- or ROLLBACK everything on any error
```

- [ ] All of the above happen in **one** transaction. No partial commits.
- [ ] Stock rows are locked with `FOR UPDATE`, or updated with an atomic
      conditional `UPDATE stock_levels SET quantity_on_hand = quantity_on_hand - :n
      WHERE batch_id = :b AND location_id = :l AND quantity_on_hand >= :n`
      and the affected-row count checked.
- [ ] The business number (`SAL-2026-000001`) is allocated **server-side**
      from the transactional counter table.
- [ ] `unit_cost_snapshot` is written from the **batch's** current cost — this
      is what makes COGS correct later.
- [ ] Audit event `sale.posted` records actor, device, and totals.
- [ ] On any failure, everything rolls back and a stable error code is
      returned.
- [ ] The response includes the final `sale_number` and the server-computed
      totals.

**Success criteria**:
- [ ] A rollback test proves that a failure in the last step leaves **zero**
      rows behind.
- [ ] A concurrency test proves two simultaneous checkouts for the last unit
      result in exactly one success.
- [ ] An idempotency test proves a repeated request with the same key creates
      exactly one sale.
- [ ] The business number is allocated server-side and never collides.

### 7. Receipt & invoice rendering

- [ ] Receipt renders from the **server's** returned values — never from
      local cart state.
- [ ] A4 invoice and thermal receipt have separate CSS print layouts.
- [ ] The receipt shows the same total as the ledger, including tax and
      discount lines.
- [ ] Receipt text is **localised** — see the `i18n-bangla` skill.
- [ ] Printing must not be blocked by the browser's default margins causing
      clipping; verify against the actual paper width.
- [ ] Offline mode prints a **provisional** receipt clearly marked
      "Pending sync — provisional receipt" with the local reference, and the
      final invoice number appears after sync.

**Success criteria**:
- [ ] Receipt total == server total == ledger total.
- [ ] Thermal layout fits the paper width with no clipping.
- [ ] Provisional receipt is unmistakably distinguishable from a final one.

### 8. Client-side state and error handling

Every screen must distinguish these states explicitly:

- [ ] Loading
- [ ] No records (empty state)
- [ ] Failed request (with retry)
- [ ] Permission denied
- [ ] Offline with cached data (stale-data banner + last-sync time)
- [ ] Offline with no cached data
- [ ] Pending synchronization

- [ ] Stock conflicts surface a clear, actionable message — the cashier
      needs to know whether to pick another batch or ask a manager.
- [ ] A failed checkout **never** leaves the cart in a half-submitted state.

**Success criteria**:
- [ ] All eight states have a defined UI.
- [ ] No plain "success" state for a locally-stored sale.

### 9. Verify

```bash
cd frontend && npm run lint && npm run build
cd backend && ruff check . && mypy app && pytest
```

- [ ] Concurrent checkout test passes.
- [ ] Idempotency test passes.
- [ ] Rollback test passes.
- [ ] Expired-batch rejection test passes.
- [ ] Tampered-client-total test passes.

**Success criteria**:
- [ ] All five tests exist and pass.
- [ ] Lint, type-check, and build are clean.

## Rules

- **The server is always the authority on money.** Never trust a client-sent
  total, price, or discount — ignore it and recompute.
- **Never use float for money.** `NUMERIC`/`Decimal` server-side; JavaScript
  math is display-only.
- **One transaction.** Sale + items + payments + stock + balances + audit.
- **Never delete** a posted sale, payment, or stock movement. Reverse it.
- **Always snapshot** medicine name, batch, expiry, and unit cost onto the
  line.
- **Never trust a browser fingerprint** for device identity.
- **Don't fake persistence.** If there is no backend yet, build the service
  layer honestly rather than wiring the UI to more mock data.
- Follow the existing design system: 4–5px radii, hairline rules, flat panels,
  no new shadows. Use `components/inventory/data-table.tsx` primitives.
- Comment the *why* when it isn't visible from the code. Skip restating the
  code.
- Don't refactor beyond the task. Fix the checkout path; leave the rest alone.
