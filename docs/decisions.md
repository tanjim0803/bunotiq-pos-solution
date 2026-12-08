# BunotiQ Pharmacy POS — Decision Record

**Version:** 1.3 · **Updated:** 9 December 2026

Phase 0 of the roadmap (`docs/product-specifications.md` §13). This file records
the resolutions of **DEC-1 … DEC-18**, the decisions that were open in spec §12,
**DEC-19 … DEC-24**, the decisions Phase 6 had to make while it built the
Purchasing and Prescriptions groups, **DEC-25 … DEC-32**, the decisions
Phases 7 and 8 had to make while they built the Cash Register, the audit
trail, the backups and the security review, and **DEC-33 … DEC-39**, the
decisions Phase 9 had to make while it closed the eleven gaps the contract
specified but the backend had not built.

The spec is the reference for *what must be true*. This file records *why it is
that way* — the reasoning behind each choice, so a later change can challenge a
decision rather than re-derive it.

**Spec §12 is now the index of these decisions.** Where the two disagree, this
file carries the rationale and the spec carries the rule.

---

## How to read this

| Field | Meaning |
|---|---|
| **Status** | `Decided` — settled; build against it. `Provisional` — a working assumption pending an external fact, with the phase that must confirm it named. |
| **Blocks** | The phase that cannot start until the decision holds. `—` means nothing is blocked. |
| **Revisit when** | The trigger that would reopen the decision. A settled decision is still revisable — that is not a failure of the decision. |

**Three statuses exist deliberately.** A decision marked `Decided` that later
proves wrong is corrected by a new row here, not by silently editing the spec.
A decision marked `Provisional` is *not* a gap to be closed by whoever happens
to implement it — it is an open question with a named owner and a deadline.

---

## Summary

| # | Decision | Status | Blocks |
|---|---|---|---|
| DEC-1 | Offline stock conflict policy | **Decided** — bounded allowance, with strict as the fallback | Phase 5 |
| DEC-2 | Number of POS terminals | **Provisional** — one terminal at pilot | Phase 5 |
| DEC-3 | Deployment topology | **Decided** — single shop computer, Docker Compose | Phase 8 |
| DEC-4 | Customer credit allowed at the till | **Decided** — yes, bounded by balance | Phase 4 |
| DEC-5 | Who may override FEFO batch selection | **Decided** — Pharmacist + Manager, audited | Phase 4 |
| DEC-6 | Discount authority by role | **Decided** — Manager above cap, Cashier within | Phase 4 |
| DEC-7 | Tax treatment and rate | **Decided** (treatment) / **Provisional** (rate) | Phase 3 (rate only) |
| DEC-8 | Patient data collection | **Decided** — age/gender only, opt-in on documented need | Phase 6 |
| DEC-9 | Prescription clinical notes access | **Decided** — Pharmacist + Administrator only | Phase 2 |
| DEC-10 | Payment methods at launch | **Decided** — Cash, Card, Mobile Payments, Bank Transfer | Phase 3 |
| DEC-11 | Multi-location | **Decided** — schema supports it, UI ships single | — |
| DEC-12 | Remote access | **Decided** — LAN only in v1 | Phase 8 |
| DEC-13 | Medicine catalogue sourcing | **Decided** — manual entry, seeded starter set | Phase 3 |
| DEC-14 | Quotation vs invoice | **Decided** — priced draft, no reservation | Phase 6 |
| DEC-15 | Cash register per terminal | **Decided** — one register, session-scoped | Phase 7 — **shipped** |
| DEC-16 | Receipt numbering | **Decided** — `{PREFIX}{YYMM}-{NNNN}`, prefix configurable | Phase 3 |
| DEC-17 | Prescription validity period | **Decided** — 30 days, configurable | Phase 6 |
| DEC-18 | Refund policy on returns | **Decided** — original method or credit, never cash unless approved | Phase 6 |
| DEC-19 | Where a PO's `in_transit` and `received` come from | **Decided** — derived from posted GRNs, never hand-set | Phase 6 |
| DEC-20 | When a supplier is paid | **Decided** — at post time in Phase 6; a separate settle endpoint is Phase 8 | Phase 6 |
| DEC-21 | How a purchase return reaches `rejected` | **Decided** — a `reject` endpoint gated on the approval permission | Phase 6 |
| DEC-22 | How a prescription is edited | **Decided** — `PATCH`, legal only before the first dispense | Phase 6 |
| DEC-23 | How dispensing, sale and prescription stay in step | **Decided** — the dispensing calls the sale service; one transaction | Phase 6 |
| DEC-24 | Where attachment bytes live | **Decided** — the filesystem, behind an authorising endpoint; the `/media` mount is removed | Phase 6 |
| DEC-25 | Who computes the register's expected cash | **Decided** — the server, from the cash movements in the session | Phase 7 — **shipped** |
| DEC-26 | How a posted expense or income entry is corrected | **Decided** — a reversal, never an edit | Phase 7 — **shipped** |
| DEC-27 | Where a payment document lives | **Decided** — attached to its parent, never free-standing | Phase 7 — **shipped** |
| DEC-28 | How a report keeps revenue and outstanding balance apart | **Decided** — separate figures, reported side by side | Phase 7 — **shipped** |
| DEC-29 | How the audit trail proves it was not edited | **Decided** — a database-computed hash chain, verified separately | Phase 8 — **shipped** |
| DEC-30 | How a backup is encrypted, kept, and proved | **Decided** — a separate key, bounded retention, and a restore drill | Phase 8 — **shipped** |
| DEC-31 | What revoking a device actually does | **Decided** — it revokes the sessions bound to the device | Phase 8 — **shipped** |
| DEC-32 | How the permission catalogue is guarded | **Decided** — read and change are separate rights, and the check is automated | Phase 8 — **shipped** |
| DEC-33 | What a screen does when the server does not serve it | **Decided** — it stays and names the missing endpoint; no invented data | Phase 9 — **shipped** |
| DEC-34 | How the permission catalogue is kept in step with the seeded table | **Decided** — the catalogue is the only source of truth, and the table is checked against it | Phase 8 — **shipped** |
| DEC-35 | How a tax rule is retired | **Decided** — deactivated, never deleted; the code is immutable | Phase 9 — **shipped** |
| DEC-36 | How the security policy and the two identity rows are served | **Decided** — the policy is read-only and cannot drift; the two identity rows stay separate | Phase 9 — **shipped** |
| DEC-37 | How a stock write touches the ledger, and when a count is measured | **Decided** — one transaction, one writer, locks in a deterministic order; the count is snapshotted at posting | Phase 9 — **shipped** |
| DEC-38 | How the notification inbox is addressed, and who may read it | **Decided** — the inbox is per person, and reading your own is not an administrative act | Phase 9 — **shipped** |
| DEC-39 | How the bank accounts, the palette and the tenders are retired | **Decided** — a bank account is retired, not deleted; the palette is an override on the compiled one; a tender is switched off, never deleted | Phase 9 — **shipped** |
| DEC-40 | What the low-stock filter counts, and what a request that cannot be honoured says | **Decided** — the stock totals are joined with an outer join and coalesced to zero, so a never-stocked medicine is judged; a field that cannot be honoured is refused, not dropped | Phase 9 — **shipped** |

**Two decisions remain provisional.** DEC-2 and DEC-7's rate both require a fact
only the pilot pharmacy can supply. Neither blocks Phase 1, Phase 2 or the
architecture of any later phase — see each entry for exactly what it holds up.

**DEC-19 … DEC-24 were settled in Phase 6** rather than in Phase 0, because they
concern contracts that did not exist until the Purchasing and Prescriptions
groups were built. Each is a decision the schema now encodes, and each is
revisable on the trigger its entry names.

**DEC-33 was settled while the frontend was wired against the API**, because
eleven areas turned out to have no endpoint and the question of what a screen
shows in that case could not be answered screen by screen. It is recorded here
because it is a rule about the whole system, not about one page.

**All eleven are now closed.** They were closed one wave at a time: the
pharmacy profile and the security policy in Wave 3, the three stock
documents and the tax rules in Wave 4, the **quotations** in Wave 5, the
**notifications** and the **notification preferences** in Wave 6, and the
**bank account**, the **appearance settings** and the **tender switch**
in Wave 7.

**The frontend's list of unbuilt endpoints is gone with them.** The
`UNAVAILABLE_ENDPOINTS` map was emptied in Wave 7 and deleted in Wave 8,
and with it the `UnavailablePanel` component and its
`common.notAvailableInThisBuild` message in both locales. No screen is
left reporting a missing endpoint. DEC-33 is **obeyed**, not revisited:
every gap panel was replaced by a real screen that reads the server's
answer.

**The rule still stands for whatever comes next.** It was never a rule
about these eleven areas; it is a rule about the next eleven, and the
section it lives in — `docs/api-contracts.md` §19 — is where a new gap
gets recorded.

**What Wave 7 settled** is recorded in **DEC-39** — a bank account is
retired rather than deleted, the palette is an override on the compiled
one rather than a replacement for it, and a tender is switched off rather
than deleted.

**What Wave 8 settled** is recorded in **DEC-40** — the live probe found
that the low-stock filter and the dashboard's low-stock count both
**omitted** any medicine that had never been stocked, and that a `PATCH`
sending an immutable tax rule's `code` was **silently dropped** rather
than refused. The first is now an outer join with the figures coalesced to
zero; the second is now a `422`.

---

## The decisions

### DEC-1 — Offline stock conflict policy

**Decision.** **Bounded allowance.** Before a terminal loses connectivity, the
server reserves a limited quantity per registered device. The reservation is
recorded in `stock_levels.quantity_reserved`, so the server always knows what
the device was entitled to sell.

**Status.** Decided. The *policy* is settled; the *allowance quantity* is a
configured setting, not a constant.

**Rationale.** A single pharmacy has a small, finite stock. Strict blocking
would mean a terminal that loses its network link cannot sell anything — at a
busy counter that reads as the shop being closed, and staff would route around
it by keeping a second connection or by recording sales on paper. "Pending
with review" is worse: it permits negative stock, which the spec's
`CHECK (quantity_on_hand >= 0)` exists to prevent, and an oversell in a
regulated pharmacy is a licensing problem, not a reporting nuisance.

Bounded allowance is the middle position: offline operation stays useful, and
the oversell window is capped at a quantity the owner can choose to make small.

**Implementation notes.**
- The allowance is a **business setting**, not a hardcoded number. The owner
  chooses it; a sensible default is derived from the size of the location's
  stock. It is not a decision this project should make for them.
- The reservation is **server-side and recorded**. The client does not decide
  what it was entitled to sell.
- A sale exceeding the allowance is **never auto-resolved**. It becomes a
  conflict routed to a manager (spec §8, `.agents/skills/offline-sync/`).
- If the pilot runs more terminals than the allowance was sized for, the
  fallback is strict — see DEC-2.

**Blocks.** Phase 5 (offline POS & sync) — F-106.

**Revisit when.** The allowance proves too tight in practice (staff blocked
from selling), or the pilot confirms a terminal count high enough that
per-device reservations are impractical.

---

### DEC-2 — Number of POS terminals

**Decision.** **Provisional: one terminal at pilot.** The architecture supports
any number; the pilot is assumed to run a single POS terminal, with the
offline allowance sized for that.

**Status.** Provisional — pending confirmation from the pilot pharmacy.

**Rationale.** This is the only fact in DEC-1..DEC-18 that cannot be derived
from the code, the spec or reasonable reasoning. It is an operational fact
about the pilot shop, and guessing it silently would make DEC-1's branch
selection and the allowance quantity look settled when neither is.

One terminal is assumed because it is the smallest assumption that is also
*safe*: with a single terminal, bounded allowance and strict produce nearly
identical behaviour, so an incorrect guess of "one" cannot oversell. Guessing
"three" and being wrong in the other direction would.

**What this actually blocks.** Only the *magnitude* of the DEC-1 allowance,
not the policy, not the schema, not the sync protocol. Phases 1–4 are
unaffected — they run against a single online terminal either way.

**Owner.** Pilot pharmacy. **Confirm before** Phase 5 begins.

**Revisit when.** The pilot shop confirms its terminal count, or a second
terminal is installed.

---

### DEC-3 — Deployment topology

**Decision.** **A single shop computer running Docker Compose.** FastAPI and
PostgreSQL run as Docker services on it; the frontend is served through the
same local reverse proxy.

**Status.** Decided.

**Rationale.** The pharmacy owns one machine and one internet connection that
is not guaranteed. A single-host deployment means one thing to back up, one
thing to restore and one thing to keep offline. It also means the API can be
run without internet access — which the offline requirements demand and which
a hosted deployment cannot promise.

**Implementation notes.**
- PostgreSQL is **not exposed to the LAN**. Only the API connects to it.
- Backups go to multiple generations, encrypted, **at least one off the shop
  computer** (spec §14).
- The reverse proxy terminates TLS for LAN access.

**Blocks.** Phase 8 (hardening) — F-126.

**Revisit when.** The pharmacy operates more than one location, or the shop
computer is replaced by a rented server.

---

### DEC-4 — Customer credit allowed at the till

**Decision.** **Yes — bounded by the customer's outstanding balance.** Store
credit is a supported tender in the payment stage.

**Status.** Decided.

**Rationale.** Credit sales are a normal part of a neighbourhood pharmacy's
trade, and the customer group / balance machinery already exists to support
them (spec §4, `customer_transactions`). Refusing credit entirely would push
the practice off-system, onto paper — which loses the audit trail that is one
of the three reasons this system exists.

The bound is what makes it safe. A credit tender is validated against the
customer's outstanding balance at checkout and posted as a ledger entry. A
cashier cannot extend credit beyond what the customer already owes; a manager
can, and that action is audited.

**Implementation notes.**
- The bound is the customer's **outstanding balance**, not a credit limit
  field that is free to drift. `business_settings.default_credit_limit` exists
  as a fallback ceiling but the balance is authoritative.
- A credit sale with a `balance_due` posts a `customer_transactions` row
  (`CTX-` series) in the same transaction as the sale.
- A credit tender with no customer attached is rejected — there is no account
  to owe the balance.

**Blocks.** Phase 4 (online POS slice) — F-21, F-59.

**Revisit when.** The pilot reports that credit sales are a significant share
of trade and needs a formal credit-limit workflow.

---

### DEC-5 — Who may override FEFO batch selection

**Decision.** **Pharmacist and Manager only.** The override is **audited**:
actor, batch chosen, batch skipped, reason.

**Status.** Decided.

**Rationale.** FEFO exists so that the medicine with the shortest life is sold
first. An override is a deliberate decision to sell a different batch than the
system chose — which is sometimes correct (the earlier batch is quarantined
pending a quality check, the customer asked for a specific brand, the earlier
batch's packaging is damaged) and sometimes is an attempt to sell stock that
should not be sold.

Two roles is the right line. The **Pharmacist** is the only role with the
professional judgement to assess a batch's condition. The **Manager** owns
the stock and its commercial risk. A **Cashier** has neither — they are
counting money at a till and should not be adjudicating medicine quality.
An **Inventory Clerk** handles stock records, not clinical or commercial
judgement about a specific batch being sold.

**Implementation notes.**
- Enforced **server-side** on the sale endpoint, not by hiding a button. The
  frontend permission matrix is a UI aid only (spec §10, `AGENTS.md`).
- The audit row is written **in the checkout transaction**, so an override
  cannot be separated from the sale it justified.
- Expired, quarantined and recalled batches are **never** overridable — no
  role may sell them. The override selects between *sellable* batches only.
- This is the permission `sales.discount.apply`'s sibling: a distinct
  permission, e.g. `sales.batch.override`.

**Blocks.** Phase 4 (online POS slice) — F-13.

**Revisit when.** The pilot needs a manager to delegate override authority
to a pharmacist who is not the account holder, or vice versa.

---

### DEC-6 — Discount authority by role

**Decision.** **Cashier may apply discount up to the customer group's cap.
Manager may exceed the group cap, up to a configured maximum. Every manual
discount is audited.**

**Status.** Decided.

**Rationale.** Two distinct discount sources exist, and conflating them is the
trap:

1. **The customer group's automatic discount** (`discount_percent`) — a
   standing arrangement, applied by the system at line level before tax, capped
   by the group's `max_discount_percent`. This is not a privilege; it is a
   customer benefit, and every role that can sell may apply it.
2. **A manual discount at the till** — a discretionary act with a margin cost.

The rule separates them. A Cashier selling to a customer in a group with a 10%
discount applies 10% and is within their authority — this is what makes the
group discount meaningful at all. A Cashier wanting to give 15% on a 10% group
is exceeding the arrangement and cannot. A Manager can exceed the cap, because
the Manager owns the commercial decision and the margin, and the amount is
audited.

**Implementation notes.**
- Discount applies at **line level, before tax** — spec §5.5 calculation order.
- The cap is enforced **server-side** against the group's
  `max_discount_percent` and the caller's effective permission.
- "Manager above the group cap" needs an upper bound, or it is unbounded
  discretion. That upper bound is a **business setting** (a maximum
  discount percent), not a constant in code. It is left unset until the pilot
  sets it — the Manager's authority is capped by the group cap until then.
- Manual discounts write an `audit_logs` row with actor, customer, line,
  percent and amount.

**Blocks.** Phase 4 (online POS slice) — F-18.

**Revisit when.** The pilot wants managers to discount freely, or wants a
second tier between Cashier and Manager.

---

### DEC-7 — Tax treatment and rate

**Decision — treatment (settled).** Tax **resolves from `tax_rules` at
pricing time, server-side only**. The rate is configuration, never a constant.
The `tax_rules` table supports `tax_type` (`sales` | `exempt` | `purchase`) and
`tax_included_in_price`, so a rate can be tax-inclusive (extraction from the
shelf price) or tax-exclusive (added on top).

**Decision — rate (provisional).** **No rate is seeded.** The `tax_rules`
table is created and left empty until the pilot pharmacy confirms its
registration status and rate. The POS resolves tax from the rules table; with
no active rule, the resolved tax is zero.

**Status.** Treatment decided. Rate provisional — pending the pilot pharmacy.

**Rationale.** The spec's warning — *"do not assume 10%"* — is correct, and the
hardcoded `TAX_RATE = 0.1` in the POS is the exact defect it describes. The
deeper fix is architectural: **the rate must not be a constant anywhere**, in
the frontend or the backend. Once it is configuration, the question of what to
seed is a data-entry task, not an architectural one — and that is why the
treatment could be settled now while the rate remains open.

A pharmacy in Bangladesh that is not registered for VAT charges no tax. Seeding
a rate would either over-collect from every customer or under-collect from the
registered ones. Seeding **nothing** is the only safe default: the pharmacy
configures the rate once, correctly, and until then the system charges what
the pharmacy actually charges.

**Implementation notes.**
- The POS's `TAX_RATE = 0.1` constant was **removed** in Phase 6, not earlier.
  Leaving it in place while "the rate is configuration" is decided would be
  a decision that exists only on paper.
- Tax is resolved by the pricing service, not by the frontend. The frontend
  never computes tax; it renders the server's `tax_amount`.
- An empty `tax_rules` table yields zero tax — this is a valid, tested
  configuration, not an error state.
- Tax is a **line-level snapshot** (`tax_rate_snapshot`, `tax_amount`); a
  later change to the rule never alters a historical invoice (ACC-9).
- The table is **read and written** through `/api/v1/tax-rules` (Phase 9
  Wave 2, DEC-35): a rule is deactivated rather than deleted, and its
  `code` is immutable.

**Blocks.** Nothing. The *treatment* shipped with the Phase 4 pricing
service, the constant went in Phase 6, and the **rate itself** was
settled by not seeding: migration `0003` created `tax_rules` **empty**,
and it is still empty until the pilot sets one on the Tax Settings page.

**Owner.** Pilot pharmacy. **Confirm before** the pilot opens — the
tax rate is the one figure the shop must supply.

**Revisit when.** The pilot confirms its VAT registration status and rate.

---

### DEC-8 — Patient data collection

**Decision.** **Age and gender only, and only when a documented business or
legal need exists.** No address, no name beyond what the transaction requires,
no clinical detail beyond the prescription's clinical notes.

**Status.** Decided. The *columns exist but stay NULL* until a documented need
is established.

**Rationale.** This is a privacy decision with a compliance tail, and the
default must be the restrictive one. Every field collected without a need is
PHI the system stores, encrypts, backs up and can leak. Bangladesh's pharmacy
regulation requires prescription records to be retained; it does not require a
full patient profile for a cash sale.

The decision is split from the implementation deliberately. `prescriptions.patient_age`
and `patient_gender` exist in the schema, nullable, and are **not populated**
until someone documents why. That way the schema does not have to be migrated
later, and the privacy default is enforced by leaving data absent rather than
by removing a capability.

**Implementation notes.**
- Patient age/gender are collected **on prescriptions**, not on every sale.
  A cash sale with no prescription needs no patient record.
- When age is collected, it is stored as an **age at issue**, not a date of
  birth — a date of birth is a stable identifier and supports re-identification
  across records; an age does not.
- `patients.date_of_birth` in the customer table stays NULL and is not exposed
  in any list response.
- Clinical notes are a separate matter — see DEC-9.

**Blocks.** Phase 6 (customers, purchases, prescriptions) — F-48, F-53.
**Shipped** in Phase 6: the four PHI fields are absent, not null, from the
response when the caller lacks the grant.

**Revisit when.** A documented legal or business need for a specific patient
field is established. The need is written down before the field is populated.

---

### DEC-9 — Prescription clinical notes access

**Decision.** **Pharmacist and Administrator only.** `prescriptions.clinical_notes.view`
is a **separate permission** from `prescriptions.view`.

**Status.** Decided.

**Rationale.** Clinical notes carry the patient's diagnosis, medication history
and clinical reasoning — the most sensitive data in the system. A cashier
taking payment has no clinical role and no need for it. Granting general
prescription access implicitly grants clinical-note access, which is how the
current frontend leaks it: the detail page renders `"Clinical Notes"`
unconditionally, and no Prescriptions permission group exists at all.

Separating the permission is the whole point. A Cashier may legitimately need
to *see that* a prescription exists and *that it is dispensed* — to ring up the
medicine — without seeing why the doctor prescribed it. `prescriptions.view`
covers the former; `prescriptions.clinical_notes.view` covers the latter.

Administrator is included because the owner of the pharmacy is accountable for
every record the system holds, and an owner who cannot read a record cannot
audit it.

**Implementation notes.**
- `prescriptions.clinical_notes.view` is checked **separately** on the
  prescription detail endpoint and **filtered out of list responses**. A list
  of prescriptions must not carry clinical notes to a caller who may not read
  them (spec §10: list endpoints filter by the caller's permissions).
- The cashier cannot read patient age or gender by default either — those ride
  the same permission as clinical notes.
- The prescription **print** output (`prescriptions.print`) includes clinical
  notes **only** when the caller holds the clinical-notes permission. A
  prescription printed for dispensing purposes may need the notes; one printed
  for a receipt may not. This is checked at render time, not assumed.
- Attachments are served through an authorising endpoint with access logged —
  never as a public path (spec §10, `.agents/skills/security-review/`).

**Blocks.** Phase 2 (auth & access) — the permission catalogue and the
Administrator's full grant.

**Revisit when.** The pilot needs a dispensing technician role with clinical
access — a new role, not a widened grant.

---

### DEC-10 — Payment methods at launch

**Decision.** **Cash, Card, Mobile Payments, Bank Transfer.** Store Credit is
also a configured method (DEC-4), enabled when the customer-credit flow ships.

**Status.** Decided.

**Rationale.** These four cover Bangladeshi pharmacy trade: cash for most
sales, card for larger ones, bKash/Nagad/rocket for the mobile-first majority,
and bank transfer for institutional or bulk orders. "Mobile Payments" is one
configured method rather than three per provider — the provider is recorded in
the payment's `reference_number` (the transaction ID), which is what the
pharmacy reconciles against anyway.

**Implementation notes.**
- The seed creates exactly these rows. **"Online" and "Mixed" are not
  methods.** "Mixed" is a *derived display value* for a sale with more than
  one tender and must never be seeded (spec §6, `docs/database-planning.md`).
- `requires_reference` is set for Card and Mobile Payments — the card auth
  code or MFS transaction ID is the reconciliation key. Cash does not.
- A method used on a posted sale is never deleted, only deactivated.
- `CHECK (NOT (is_cash AND is_credit))` — a tender is cash or credit, never
  both.

**Blocks.** Phase 3 (catalogue & inventory) — the `payment_methods` seed.

**Revisit when.** The pilot reports a method in daily use that is missing —
Cheque, for instance, is plausible for institutional orders.

---

### DEC-11 — Multi-location

**Decision.** **The schema supports multiple locations. The UI ships
single-location.** Every stock table is keyed by `location_id`; the interface
shows one location.

**Status.** Decided.

**Rationale.** `stock_levels` is unique on `(batch_id, location_id)` and stock
movements carry a location. Retrofitting that later means migrating every
stock row, every movement and every transaction header — far more expensive
than carrying one extra column from the start.

The UI does not need the complexity. A single pharmacy with a single shop does
not have branches to switch between, and a location switcher in the sidebar is
a control nobody uses and somebody eventually mis-clicks during a busy
transaction. The schema is future-proofed; the interface is not.

**Implementation notes.**
- One `locations` row is seeded with `is_default = true`.
- The POS resolves the location from the session, not from a client field, so
  a client cannot sell stock from an arbitrary location.

**Blocks.** Nothing.

**Revisit when.** The pharmacy opens a second location or a storage area that
holds its own stock.

---

### DEC-12 — Remote access

**Decision.** **LAN only in v1. No public exposure.** The API is reachable from
the local network only; it is never published to the internet.

**Status.** Decided.

**Rationale.** The system holds patient clinical notes and a complete money
ledger, and it runs on one shop computer. Publishing it would mean exposing
an internet-facing FastAPI instance — the largest attack surface in the
project — to benefit a case that does not yet exist. A shop owner working from
home needs a remote-desktop session, not a public API.

**Implementation notes.**
- PostgreSQL is **not exposed to the LAN or the internet**. Only the API
  connects to it (spec §10, `backend/docker/compose.yaml`). The backend's
  compose file publishes **no** database port; the API itself is published on
  loopback only, so LAN traffic arrives through the reverse proxy.
- LAN access is over **HTTPS** through the local reverse proxy (Caddy or
  Nginx), so session cookies can be `Secure`.
- CORS is an **explicit allowlist** — never `*`, never reflecting an arbitrary
  `Origin` with credentials enabled. The current `allow_origins=["*"]` in
  `backend/app/main.py` is a finding and is replaced in Phase 1 (F-123).
- No cloud tunnel, no public reverse-proxy rule, no port forwarding.

**Blocks.** Phase 8 (hardening) — deployment and the security checklist.

**Revisit when.** The pilot asks for access from outside the pharmacy. That
conversation is about a VPN or a bastion host, not about opening a port.

---

### DEC-13 — Medicine catalogue sourcing

**Decision.** **Manual entry, with a seeded starter set.** Reference data
(units, categories, brands, dosage forms, manufacturers) is seeded; **no fake
medicines, suppliers, customers, prescriptions or sales** are seeded as if
they were real data.

**Status.** Decided.

**Rationale.** The pharmacy already has its catalogue — it is in a drawer, on a
shelf, in a spreadsheet, or in the owner's head. Importing it is a data-entry
task the owner performs once. What the software must supply is the *structure*
to receive it: the canonical list of units, the category tree, the dosage
forms, the brand names.

The one hard rule is that seeded reference data is **structural** and seeded
**business data is absent**. A seeded medicine named "Test Tablet 500mg" is
indistinguishable, six months later, from a real medicine nobody can account
for — and it will be sold, costed and reported on. The pharmacy's own catalogue
is entered by the pharmacy.

**Implementation notes.**
- The seed covers: units (8), categories (10), brands (6), medicine forms,
  manufacturers, one default location, one default customer group, one
  walk-in customer, five system roles, the full permission catalogue, number
  sequences, payment methods, business settings and the pharmacy profile
  placeholder.
- Category, brand and unit dropdowns are populated from the API — **the full
  list, not the truncated subsets** the prototype shows (6 of 10 categories,
  5 of 6 brands, 5 of 8 units) (spec §16, gap 20).
- The seed is **versioned and idempotent** — running it twice changes nothing.
- A barcode must be **scannable**, not decorative (spec §16, gap 18).

**Blocks.** Phase 3 (catalogue & inventory) — F-27, F-28.

**Revisit when.** The pilot has an existing catalogue in a spreadsheet that
would justify a one-off import tool.

---

### DEC-14 — Quotation vs invoice

**Decision.** **A quotation is a priced draft. It reserves no stock, holds no
batch, and does not become an invoice on its own.**

**Status.** Decided.

**Rationale.** A quotation and an invoice look similar and mean different
things. An invoice records money that changed hands and a batch that left the
shelf. A quotation records a price offered to a customer who has not bought
anything.

Conflating them is how pharmacies accidentally oversell. If a quotation
reserved stock, then a month of unanswered quotations would hold the shop's
entire slow-moving stock off the shelf — and if it did not, but was treated as
an invoice, the books would show revenue that never existed.

**Implementation notes.**
- `quotations` and `quotation_items` exist, with lines, prices and totals —
  a quotation is priced (DEC-14 is why `quotation_items` was added to the
  schema at all).
- A quotation does **not** create `stock_movements`, does **not** update
  `stock_levels`, does **not** create a customer ledger entry and does
  **not** post to the financial ledger.
- Converting a quotation to an invoice is a **new sale** that copies the
  lines, with prices **re-resolved at the server** — the quotation's prices
  are a snapshot of what was offered, not a price lock. The conversion is
  audited and both documents are retained.
- A quotation may expire. Expiry does not affect stock either way.

**Blocks.** Phase 6 (customers, purchases, prescriptions) — F-69 in
`docs/features-planning.md`, and the quotation table work.
**Shipped** in Phase 6 for the purchasing side, and **in Phase 9 Wave 5**
for the sell side: the two tables (migration `0015_quotations`), the
service, the eight routes and the `/sales/quotations` screen are built.
The conversion is one transaction — it calls `sale_service.post_sale()`
inside the same transaction — and is gated on `sales.create`, because
turning a quote into a sale is a sale.

**Revisit when.** The pilot wants quotations to hold a price for a period
long enough to be honoured at conversion.

---

### DEC-15 — Cash register per terminal

**Decision.** **One cash register, session-scoped.** A register session is
opened with an opening float by a named staff member and closed with a
counted amount; the variance is recorded.

**Status.** Decided.

**Rationale.** A "cash register" in a single-location pharmacy is the physical
drawer at the counter. It is not an abstract account. Modelling one register
with many concurrent sessions would imply a cashier can open the same drawer
twice, which is precisely the error the cash reconciliation exists to catch.

Session-scoping gives the reconciliation something to reconcile against: the
sales that posted a `cash_movement` into a named session, the expenses paid
from it, the withdrawals from it, the counted amount at close, and the
difference.

**Implementation notes.**
- `cash_registers` permits more than one row; `cash_register_sessions` is
  where the discipline lives. A register may have **one open session** at a
  time.
- A sale posted against an open session writes its `cash_movement` **inside
  the checkout transaction** — the movement is not a follow-up step that can
  fail separately.
- A cash sale with **no open session** is rejected, not silently untracked.
  That is a deliberate refusal: cash that is not in a drawer cannot be
  reconciled.
- The close endpoint computes expected vs counted and records the variance.
  DEC-25 records the exact split: the client sends what was **counted**, the
  server computes what should have been there.
- A register may have **one open session** at a time. A second open attempt
  on the same register is `409 register.session_already_open`.

**Blocks.** Phase 7 (finance & reporting) — F-63, F-64, F-65. **Shipped.**

**Revisit when.** The pharmacy operates more than one till at the counter and
needs per-till registers.

---

### DEC-16 — Receipt numbering

**Decision.** **`{PREFIX}{YYMM}-{NNNN}` — e.g. `PH2601-0001`.** The prefix is
configurable per installation (`business_settings.invoice_prefix`, default
`PH`). The number is allocated **server-side** from `number_sequences`.

**Status.** Decided.

**Rationale.** The prefix lets each pharmacy's invoices carry its own
identifier, which matters for a regulated trade where invoices are submitted
to authorities. The `YYMM` period makes the number sortable by month and
readable to a human, and the `{NNNN}` counter gives a fixed-width number that
sorts correctly as a string.

The full scheme is in spec §4. The formats differ per document type
(`PUR-`, `PO-`, `GRN-`, `RET-`, `CTX-`, `TXN-`, …) but they all resolve from
`number_sequences` under `FOR UPDATE`, so two terminals never mint the same
number.

**Implementation notes.**
- The offline client **never mints an invoice number**. It uses a local
  provisional reference until the sale syncs (spec §8).
- `number_sequences` is allocated inside the transaction that creates the
  document, so a rolled-back transaction does not burn a number.
- `TXN-` is the **financial** ledger only. The customer ledger is `CTX-`. The
  prototype reuses `TXN-` for both — that is a defect, not a format (spec
  §16, gap 12).

**Blocks.** Phase 3 — the `number_sequences` seed and the `business_settings`
row.

**Revisit when.** The pilot specifies its own invoice format requirement
(mandated format, different period grouping, sequential-without-period).

---

### DEC-17 — Prescription validity period

**Decision.** **30 days, configurable per prescription.** A prescription is
valid until `issue_date + validity_days`.

**Status.** Decided.

**Rationale.** A prescription is a clinical authorisation to dispense a
specific medicine in a specific regimen. It is not a permanent authorisation,
and it is not valid indefinitely — a chronic patient gets a fresh
prescription, and an acute prescription should not be filled six months later
when the clinical picture has changed.

30 days matches the common practice for acute prescriptions in Bangladeshi
practice and comfortably covers a course of antibiotics. Storing the value per
prescription rather than only globally means the pharmacist can shorten or
extend it for a specific case — a chronic-condition prescription may be
re-issued with a longer window.

**Implementation notes.**
- Expiry runs as a **scheduled job**, not a lazy check at read time, and writes
  a **System-attributed** history entry (spec §5, `docs/features-planning.md`
  F-50). A prescription that expires is visible as expired, with a reason —
  it does not silently disappear from the queue.
- The expiry job does not delete the record. An expired prescription remains
  auditable.
- Dispensing an expired prescription is rejected with a distinct error code.
- Dispensing a prescription past its validity window is blocked even if the
  medicine is in stock.

**Blocks.** Phase 6 (customers, purchases, prescriptions) — F-48, F-50.
**Shipped** in Phase 6: `valid_until = issue_date + validity_days` (default
30), the expiry job marks the record and never deletes it, and enforcement
is a date comparison rather than a dependency on the job having run.

**Revisit when.** The pilot's prescribers routinely use a different window, or
chronic-condition prescriptions need a longer default.

---

### DEC-18 — Refund policy on returns

**Decision.** **Refund to the original payment method, or to customer credit.
Never cash unless explicitly approved.**

**Status.** Decided.

**Rationale.** A refund to the original method is the default because it
returns the money by the route it came, which is what the customer's own
statement will show and what the pharmacy's reconciliation expects. Store
credit is the alternative because a customer who received cash back can walk
out with the cash and the goods.

**Cash refunds require explicit approval** — by a role holding a refund
permission, recorded in the audit log with the actor and reason. Cash is the
only tender that leaves the shop's traceable system entirely; an unrestricted
cash refund is an unrecorded removal of money and unrecorded return of stock.

**Implementation notes.**
- A return is computed **from the original sale lines** (ACC-7), never from
  the current price of the medicine. The refund reflects what was paid.
- **Restock is approved per item**, not per return. A returned item goes back
  on the shelf only when it is approved restockable; the restock creates a
  `stock_movements` row. A returned item that is not restocked is written
  off, and the two outcomes are distinguishable in the ledger.
- The refund amount is bounded by the amount actually paid on the original
  sale. A refund cannot exceed the original payment.
- Sales-return statuses are the same vocabulary as purchase-return statuses.
  The prototype uses different sets on the two pages (spec §16, gap 15).

**Blocks.** Phase 6 (customers, purchases, prescriptions) — the sale-return
and purchase-return work.
**Shipped** in Phase 6: restock is approved **per item**, the two returns
pages speak one vocabulary, and the refund is bounded by what was paid.

**Revisit when.** The pilot needs cash refunds without per-transaction
approval, or requires a refund policy that differs by payment method.

---

### DEC-19 — Where a purchase order's `in_transit` and `received` come from

**Decision.** Both states are **derived from posted goods receipts**, never
set by hand. `in_transit` when the first GRN is posted against the PO;
`received` when every PO line's `received_quantity` equals its `quantity`.

**Status.** Decided.

**Rationale.** The contract lists six PO states but only `submit`, `approve`
and `cancel` have endpoints — so two states had no home. The obvious
home for a hand-set flag is the worst one, because a flag can be set
without anything having physically happened.

`in_transit` is a **physical** state. The only event that proves the goods
moved is a goods receipt being posted: the batch, the stock level and the
stock movement are written in one transaction. Deriving the state from that
event makes it **unforgeable** — a PO cannot claim to be in transit because
somebody set a column, only because a receipt was actually posted against it.

`received` is derived from the PO lines' `received_quantity`, which is
itself recomputed from the posted GRN items — never taken from the client. A
client that claims to have received more than it ordered is rejected with
`422 purchase.receipt_exceeds_ordered`.

**Implementation notes.**
- `POST /goods-receipts/{id}/post` is the only writer of either state.
- The PO must be `approved` (or already `in_transit`) to be received against;
  otherwise `422 purchase.approval_required` (F-41).
- The purchase's own `goods_receipt_status` moves `pending → partial →
  received` on the same trigger, and is **independent** of the purchase's
  `payment_status` (F-45).

**Blocks.** Phase 6 (purchasing).

**Revisit when.** The pilot needs a "partially received" state on the PO
itself that distinguishes "some goods received" from "goods received and in
transit".

---

### DEC-20 — When a supplier is paid

**Decision.** **Payment is taken at post time.** `POST /purchases/{id}/post`
accepts an optional `payments` array and sets `paid_amount`, `balance_due`
and `payment_status` in the posting transaction. A **separate**
`POST /purchases/{id}/payments` endpoint is **deferred to Phase 8**.

**Status.** Decided.

**Rationale.** F-45 requires that "partial payment with goods received" be
representable, and the contract says the two axes are independent. Payment
at post time makes that representable: a purchase can be posted with half
its value paid, and a GRN can then be received against it — `payment_status
= 'partial'` and `goods_receipt_status = 'partial'` at the same time.

The separate settle-after-posting endpoint is genuinely different work: it
writes to the Finance ledger (`financial_transactions`) and so needs
`finance.record_payments` — a permission Phase 6 does not need and Phase 8
does. Deferring it keeps Phase 6's scope the TODO's scope.

**Status update, 6 December 2026.** The Finance ledger and the
`finance.record_payments` permission now exist (Phase 7 shipped). What
remains is the endpoint itself, and it is **Phase 8** work.

**Implementation notes.**
- `payment_status` is **never accepted from a client**. It is recomputed from
  `paid_amount` against `total_amount`, exactly as the sale path does, so a
  client cannot mark its own purchase paid.
- The same is true of `subtotal`, `discount_total`, `tax_total` and
  `total_amount` — the server recomputes every one of them.

**Blocks.** Phase 6 (purchasing).

**Revisit when.** A purchase balance needs settling after posting — the
ledger exists, so only the endpoint is outstanding.

---

### DEC-21 — How a purchase return reaches `rejected`

**Decision.** A new **`POST /purchase-returns/{id}/reject`**, gated on
`purchases.approve_orders`, requiring a `reason`, writing an audit row.

**Status.** Decided.

**Rationale.** The `rejected` state exists in the schema. A state that
cannot be entered is **dead schema** — it makes the status vocabulary a lie,
and every reader of the list has to ask which statuses are real.

Rejecting is an **approval act**, so it takes the approval permission, not
the returns permission. The person who raised the return is not the person
who decides it. `approve` and `reject` are the two sides of one decision,
and they must not sit with the same person.

**Implementation notes.**
- A rejection sets `status = 'rejected'`, records the rejector in
  `approved_by`/`approved_at`, leaves `credit_issued_at` **null**, and writes
  **no** `stock_movements` row. Nothing left the shelf, so nothing moves.
- `approve` moves `pending → approved → completed` in one transaction:
  restock and credit happen together, so a return is never credited without
  the stock and never restocked without the credit.

**Blocks.** Phase 6 (purchasing).

**Revisit when.** The pilot wants a returns queue with a separate
supervisor role, or a return that can be withdrawn by the raiser.

---

### DEC-22 — How a prescription is edited

**Decision.** **`PATCH /api/v1/prescriptions/{id}` is added**, gated on
`prescriptions.create`, and it is **legal only while nothing has been
dispensed**. After the first dispense the prescription freezes with
`409 prescription.already_dispensed`.

**Status.** Decided.

**Rationale.** The contract has no `PATCH`, so a prescription could be
created and read but never corrected. That is wrong in the most common case:
a pharmacist who mistypes a dosage should not have to void the clinical
record and start again — a voided record is a false statement in the
patient's history.

Before the first dispense, a prescription **is** a draft clinical record, and
editing it in place is correct. After a dispense it is an **authorisation
already acted upon** — the pack left the shelf against it — and editing it
would make the record disagree with what was dispensed.

**Implementation notes.**
- **Lines are replaced, not merged.** A line the client omits becomes
  `status = 'cancelled'`; it is never deleted, because a cancelled line is
  part of the clinical history.
- `dispensed_quantity` is **never client-writable**, and a PATCH that would
  reduce a dispensed line is `422 prescription.quantity_exceeded`.
- Every edit writes an audit row.
- **No `route` column is added.** The data dictionary lists 22 columns for
  `prescriptions` and none is a route; the dictionary is not amended to fit
  an implementation.

**Blocks.** Phase 6 (prescriptions).

**Revisit when.** The pilot needs a pharmacist to amend a dispensed
prescription — an amendment record, not an edit, would be the right shape.

---

### DEC-23 — How dispensing, sale and prescription stay in step

**Decision.** **`POST /prescriptions/{id}/dispensings` calls
`sale_service.post_sale()`** rather than duplicating it. One transaction
writes the sale, the sale items, the payments, the stock movements, the
stock levels, the customer ledger row, the cash movement and the audit row,
then the `dispensings` row, the `dispensing_items` and the prescription
status updates.

**Status.** Decided.

**Rationale.** A dispense **is** a sale — the pack leaves the shelf, the
customer pays, the ledger moves. If the dispensing path wrote its own
stock movements and its own prices, there would be two implementations of
"sell something", and they would drift. Calling the sale service means the
dispensing path gets the FEFO batch selection, the group discount, the tax
rules, the customer ledger and the cash movement **for free**, and cannot
disagree with the till about any of them.

**Implementation notes.**
- **No client price, discount or total is read.** `post_sale` recomputes
  everything from the batch's `selling_price` and the customer's group
  discount, exactly as a till sale.
- A **partial dispense is first-class** (ACC-12): a line dispensed 10 of 20
  keeps `dispensed_quantity = 10.000` and `status = 'partially_dispensed'`,
  and only the 10 that left the shelf is deducted.
- A line split across two batches produces **two** `sale_items` and **two**
  `dispensing_items`, each with its own `batch_id` — the existing FEFO
  splitter already produces one allocation per batch.
- The expiry enforcement is a **date comparison**, not the status flag. The
  nightly job marks the record so it *is visible* as expired, but
  enforcement must not depend on the job having run; both use the same
  predicate, in one function.

**Blocks.** Phase 6 (prescriptions).

**Revisit when.** The pilot needs a dispensing flow that does not create a
sale — a ward stock issue, or a return-to-shelf without a charge.

---

### DEC-24 — Where attachment bytes live

**Decision.** **The filesystem**, under a new `ATTACHMENT_ROOT`, in a
per-prescription subdirectory with a **generated** filename
(`{uuid4().hex}{ext}`). The bytes are served **only** through
`GET /attachments/{id}/content`, which requires `prescriptions.view`,
writes an `audit_logs` row on **every** access, and returns
`Cache-Control: no-store, private`.

**Status.** Decided.

**Rationale.** The uploaded filename is a **traversal vector** — a name like
`../../etc/passwd` or `..\..\windows\system32` escapes any directory the
server picks. Generating the name removes the vector entirely: the client's
name is never a path, only a piece of display metadata.

Serving the bytes from a static mount would be worse. `/media` served every
file with **no authorisation check and no access log** — a clinical
photograph readable by anyone who guessed the path, and no record that
anyone read it. DEC-9 forbids that, so **the `/media` mount is removed**
from `backend/app/main.py`.

`prescription_attachments.stored_path` is the seam: if the pilot moves to
object storage, the column changes meaning and the endpoint does not.

**Implementation notes.**
- `file_name` is metadata for display only. The stored path never contains
  the original filename.
- Upload validates the content type against an allowlist **and** checks the
  **magic bytes**, not the extension, and enforces the 10 MB limit while
  streaming — so a refused upload writes **no file**.
- `DELETE /attachments/{id}` soft-deletes the row (`deleted_at`), removes the
  file and writes an audit row.
- Attachments are **never cached offline**.

**Blocks.** Phase 6 (prescriptions).

**Revisit when.** The pilot stores attachments off the shop computer, or the
attachment volume needs to be shared across terminals.

---

### DEC-25 — Who computes the register's expected cash

**Decision.** The **server**, from the session's own cash movements, at
close time. The close body carries `closing_counted` and an optional
`variance_note` and **nothing else** — `expected_cash` and `variance_amount`
are absent from the request shape, and the close dialog has no field for
them.

**Status.** Decided.

**Rationale.** A close is a reconciliation between what the drawer *should*
hold and what the cashier *counted*. If the client could assert the expected
figure, it could assert the variance away — a drawer short by 5,000 would
close at a variance of zero if the client simply said so. The whole point of
the variance is that it is **not** the cashier's story.

So the split is: the client reports **an observation** (what is in the
drawer), and the server reports **a calculation** (what should be in it). The
cashier's observation is the one thing only the cashier can supply.

**Implementation notes.**
- `variance_amount = closing_counted − expected_cash`. A **short** is
  negative, a **surplus** is positive; the sign carries the meaning.
- A non-zero variance writes a `closing_adjustment` cash movement, so the
  drawer's running balance ends at exactly what was counted. The variance is
  visible in the ledger, not only in a column.
- `expected_cash` and `variance_amount` are **never null** — they are `0.00`
  before the drawer has moved, not absent.
- A `reviewed` state follows `closed`: a supervisor has looked at the variance
  and accepted it. A session that is still open cannot be reviewed — there is
  no variance to review yet.

**Blocks.** Phase 7 (the close endpoint). Shipped.

**Revisit when.** A drawer needs to be reconciled across more than one
currency, or a partial close is required.

---

### DEC-26 — How a posted expense or income entry is corrected

**Decision.** By **cancellation**, never by editing the amount. The row
**stays**, moves to `cancelled`, and a **reversing** cash movement and a
**reversing** ledger row are written.

**Status.** Decided.

**Rationale.** Money that has been recorded is evidence. Editing the amount
rewrites the record of what was spent; the drawer and the ledger then agree
with each other and disagree with what actually happened. A cancellation
keeps both: the original entry and the correction are both visible, and the
ledger's running balance tells the truth.

This is the same rule the Sales group already follows — a posted sale is
corrected by a return, not by an `UPDATE` — applied to the Finance group.

**Implementation notes.**
- A **posted** expense's `amount` and `tax_amount` cannot be edited. The
  server refuses the `PATCH`.
- `POST /expenses/{id}/cancel` and `POST /income/{id}/cancel` both require a
  `reason`.
- The `status` vocabulary is `draft` | `posted` | `cancelled`, and the
  `CHECK` constraint makes an unknown value impossible at the database level.

**Blocks.** Phase 7 (the expense and income endpoints). Shipped.

**Revisit when.** An expense can be partially credited — a refund from a
supplier against an expense already booked.

---

### DEC-27 — Where a payment document lives

**Decision.** There is **no** free-standing payment document. A payment is
recorded against a **sale** — `POST /api/v1/sales/{id}/payments` (api-contracts
§5.4) — and the Payments page lists **sales** and their payment state.

**Status.** Decided.

**Rationale.** A payment is money received *against something*. A payment
document with no sale behind it has nothing to settle, nothing to reconcile
against and nothing to refund against. The contract already puts the
endpoint under `/sales/{id}`, and the sale's `payment_status` is recomputed
from the sum of its tenders on **every** write — so the status is the
server's, never a client-sent field.

**Implementation notes.**
- The tender **settles the balance and may not exceed it**. The server
  refuses the excess rather than absorbing it, so the amount is pre-filled
  with the balance.
- `payment_status` ∈ `paid` | `partial` | `unpaid` | `refunded`, recomputed
  on every write.

**Blocks.** Phase 7 (the Payments page and its dialog). Shipped.

**Revisit when.** The pharmacy takes a deposit against an order that is not
yet a sale — a quotation deposit, for instance.

---

### DEC-28 — How a report's revenue and outstanding balance are kept apart

**Decision.** They are **separate figures**, reported side by side and never
added together. The customer report returns `revenue` and
`outstanding_balance` as two distinct columns, and the profit-and-loss
report counts **neither** the customer's debt nor the customer's payment as
revenue.

**Status.** Decided.

**Rationale.** Money **received** and money **owed** are not the same thing.
A report that added them together would report a number that means nothing —
and the number would look exactly like a meaningful one, which is worse than
a visibly wrong figure. A customer who owes 5,000 has not bought 5,000 of
medicine.

**Implementation notes.**
- The customer report's *top customers* table carries both figures as two
  columns with two different tones; the frontend never sums them.
- The profit-and-loss report's revenue is **posted sales − returns − voids**
  — what was actually taken, not what was invoiced.

**Blocks.** Phase 7 (the customer and profit-and-loss reports). Shipped.

**Revisit when.** The pharmacy starts carrying receivables on its balance
sheet as an asset, at which point a receivables ageing report is a separate
deliverable rather than a column.

---

### DEC-29 — How the audit trail proves it was not edited

**Decision.** The audit trail is protected by a **database-computed hash
chain**, not by the append-only trigger alone. Every `audit_logs` row carries
`prev_hash` and `row_hash`: a SHA-256 over a canonical payload of the row's
own contents together with the previous row's hash. The hash is computed by a
`BEFORE INSERT` trigger, `bunotiq_audit_chain()`, not by the application. The
chain head lives in a single-row table, `audit_chain_state`. Verification is a
separate, permission-gated operation: `GET /api/v1/audit-logs/verify` recomputes
the chain and reports the first break, and
`POST /api/v1/audit-logs/verify/rebuild` rewrites it over the rows as they
stand, with a mandatory recorded reason.

**Status.** Decided.

**Rationale.** An append-only trigger stops an `UPDATE` and a `DELETE`. It
does not stop a `TRUNCATE`, a superuser dropping the trigger, a row written
with a false story, or an application bug that writes a row that should never
have existed. A trigger is a guard; a hash chain is **evidence**. An edit or a
removal anywhere in the middle breaks every hash after it, so the damage
cannot be hidden behind a plausible-looking tail.

The hash is computed by the **database** because the database is the only party
that cannot be asked to compute a different one. An application that hashed its
own rows could be coerced, misconfigured, or simply wrong, and the chain would
still look intact. The trigger takes a `FOR UPDATE` lock on
`audit_chain_state`, so two concurrent inserts cannot land in the same chain
position.

**Implementation notes.**
- The canonical payload is defined **once**, in
  `app/services/audit_integrity_service.py`, and must stay byte-for-byte
  identical to the trigger's definition. Three renderings are pinned, each for
  a reason: **JSONB** is read back from the database as text, because
  PostgreSQL sorts a JSONB object's keys by length and then by bytes, which
  Python's `sort_keys` does not reproduce; **UUIDs** use the hyphenated form,
  which is what PostgreSQL's `::text` gives; **timestamps** are rendered in UTC
  with six microsecond digits, because a bare `::text` would render in the
  session's timezone and the same row would hash differently on a machine set
  to Asia/Dhaka.
- `tests/test_audit_integrity.py` recomputes a hash from a row the application
  wrote and asserts it equals the hash the database stored. That test is what
  keeps the trigger and the service from drifting.
- A row whose free-text fields contain the `|` separator is reported as
  **unverifiable**, not as a break. Two different rows must never be able to
  hash to the same payload.
- `audit_logs.verify` is a **separate permission** from `audit_logs.view`.
  Reading the trail and rewriting it are different acts, and the rewrite is
  itself recorded in the trail as `audit.chain_rebuilt`.
- A posted sale is not fully static — voiding, returning and paying all update
  the row. The `sales` guard therefore refuses money-column changes
  absolutely while permitting only the documented lifecycle transitions;
  `sale_payments` and `stock_movements` take the plain append-only guard.

**Blocks.** Phase 8 (the audit-log integrity workstream). Shipped.

**Revisit when.** The pharmacy needs to prove the chain to a third party — an
auditor, a regulator, or a customer's lawyer — at which point a signed
checkpoint of the chain head (a timestamped signature over `last_hash`) would
make the proof portable rather than internal.

---

### DEC-30 — How a backup is encrypted, kept, and proved

**Decision.** Every backup generation is **sealed** with a dedicated
`BACKUP_ENCRYPTION_KEY`, which is **not** the session secret. A generation is
one file carrying the database dump, the attachment bytes and a manifest, and
it is written to a named volume on the shop computer. Retention is bounded by
**both** a count and an age, and a generation is removed when either limit is
passed. At least one generation is copied off the shop computer. The backup is
proved by a **restore drill** that restores the newest generation into a
**scratch** database and verifies the result — the row counts against the
manifest, the schema version, the audit trail's hash chain, and the rows a
login depends on — without ever touching the live database.

**Status.** Decided.

**Rationale.** A backup of a pharmacy's records holds patient data: names,
prescriptions, clinical notes. An unencrypted dump on a shop computer's disk
is one stolen laptop away from a data breach, so the encryption is not
optional.

The key is **separate** from `SECRET` for one reason. `SECRET` guards the
session store, and the operator is meant to be able to rotate it. If the
archives were sealed with it, a routine rotation would make every archived
generation unreadable — the shop would discover, at the worst possible moment,
that it could not read its own backups. A backup key that outlives its backups
is a different key, and **its copy is held off the shop computer**: without
that copy, the backups cannot be restored anywhere, and a backup nobody can
decrypt is the same as no backup at all.

The drill is the part that matters. `pg_restore` exiting zero proves that
*something* was restored; it does not prove the something is right. A restore
that dropped a thousand sales, or lost the audit trail, would exit zero and
look like a success — and the audit trail is the evidence that the pharmacy's
money was handled correctly. So the drill compares the restored database with
the manifest it was sealed with, and it checks the hash chain.

**Implementation notes.**
- The dump is held in **memory** and sealed before anything is written, so
  there is never a window in which an unencrypted dump sits on the disk. The
  generation is written to a temporary name and renamed into place, so an
  interrupted write never leaves a truncated file that looks valid.
- The generation carries its own **manifest**: the schema version, the SHA-256
  of the dump, the attachment count and digest, and the row counts of the
  tables whose loss would change what the pharmacy knows or owes. The
  manifest is what makes a restore *checkable* rather than merely attempted.
- A missing encryption key is a **refusal**, not a fallback to a well-known
  key. An archive sealed with a published key is not encrypted at all.
- The drill writes to `BACKUP_DRILL_DATABASE` and drops it afterwards. It
  never touches the live database, and the tests assert that the live
  database's rows are unchanged after a drill.
- The scheduler is **cron on the host**, not a thread in the API process
  (DEC-3). Containers do not have their own cron, and the API request path
  carries no scheduler.
- The off-machine copy is a **copy**, not a move. The local generation stays,
  because the local one is what the next drill reads.

**Blocks.** Phase 8 (the backup and restore workstream). Shipped.

**Revisit when.** The pharmacy moves to a hosted database, at which point
the managed provider's own backup and point-in-time recovery becomes the
primary mechanism and this drill becomes the secondary one — or the drill's
manifest is replaced by a verification against the provider's own tooling.

---

### DEC-31 — What revoking a device actually does

**Decision.** Revoking a device is **not** a status change. It revokes the
device, turns its offline permission off, **and revokes every live staff
session bound to it**, with `revoked_reason = device_revoked`. The sessions
are revoked rather than deleted, so the row remains the evidence that somebody
was signed in on that terminal when it was pulled. Three operations exist:
revoke one device, revoke many at once, and rotate a device's credential.

The session-to-device **binding** is written by the sync endpoints: the first
sync through a terminal makes that session a session *of that terminal*, and it
stays bound. A session that tries to sync through a second device is refused.

**Status.** Decided.

**Rationale.** The obvious implementation — set `status = 'revoked'` and let
the sync door refuse the device — does not do what the word "revoke" means.
The terminal was lost, or stolen, or misplaced. The person holding it can
still open the POS and ring up a sale. Refusing its sync calls stops it
trading *offline*, and does nothing at all to a terminal that has a working
connection. A revoked device that keeps its sessions alive is a revoked device
that can still be used, which is the opposite of what the owner was told had
happened.

The binding is the other half of the same problem. Before it, a session was
never *a device's* session: the device id on `staff_sessions` was only ever
set for a session that had been told which terminal it was on, and the login
endpoint has no device to say. So a revocation swept the device's sessions and
found none — the stolen terminal's session was somebody's session, just not
the device's. Binding the session on first sync closes that gap, and it is
what makes the sweep reach the terminal that was actually stolen.

The binding is deliberately **not** re-bindable. A session that could wander
to another terminal would let one stolen terminal's revocation be dodged by
moving the session somewhere else, which defeats the whole operation.

**Rotating the key is a different operation, not a softer revocation.** It is
for the case where the **key** was exposed — a screenshot, a support call, a
log — but the terminal itself is still legitimate. The device keeps its
identity, its approval and its offline permission; only the credential changes.
It is the **wrong** operation for a lost terminal: whoever holds the terminal
can still present the old key, rotating only invalidates the key the *server*
knows, the terminal would have to be re-keyed in person, and the sessions stay
alive. So a revoked device cannot be re-keyed — it has to be registered again,
and the revocation stays on the record.

**Implementation notes.**
- A bulk revocation requires a **reason** (8–500 characters), unlike the
  single-device request. A bulk revocation kills several terminals at the same
  moment, and the reason is the only record of why.
- A bulk revocation refuses the **whole** operation on an unknown device id,
  naming the ids it did not find. Revoking half a list and failing on the rest
  is worse than refusing: the caller would not know what actually happened.
- A device that was already revoked is not counted as *newly* revoked, but its
  sessions are still swept — a device revoked in a hurry, before the bulk
  operation existed, may still have live sessions on it.
- Turning offline operation **off** is always allowed, on any device. Stopping
  a terminal trading offline is never the wrong direction; only turning it
  **on** requires an approved device.
- The binding is **flushed** by the dependency and **committed by the route**,
  because the codebase's rule is that the router owns the transaction
  boundary. `GET /sync/status` is the one read-only route that has to persist
  the binding, so it commits it itself. Committing inside the dependency would
  have persisted the binding even when the request it was made for failed.

**Blocks.** Phase 8 (the device revocation workstream). Shipped.

**Revisit when.** The pharmacy runs terminals in a pool — a shared tablet
handed between staff members through the day — at which point the binding
becomes too strict and the model will need a "this session may use any device
in the counter group" variant.

---

### DEC-32 — How the permission catalogue is guarded

**Decision.** Reading the catalogue and changing it are **separate rights**.
`settings.view_roles` is the right to see which roles exist and what each of
them may do; `settings.manage_roles` is the right to create a role or change
what it may do. `devices.view` is the right to read the list of registered
terminals; `devices.approve` and `devices.revoke` are the rights to change
one. The catalogue is now **70 permissions in 15 groups**.

And the rule that every protected route declares a permission is
**automated**: `backend/scripts/security_check.py` walks the application's own
route table — the one the server serves — and asks four questions of every
route. It runs in CI as the `security` job.

**Status.** Decided.

**Rationale.** Two problems, one cause.

The first is that the routes and the catalogue had drifted. The contract said
`POST /api/v1/devices` required `devices.approve`; the router said
"authenticated". The contract said nothing about the role catalogue at all, so
the router said "authenticated" there too — and a **cashier** could read the
map of who may do what in the pharmacy. Splitting read from change fixes both
without giving anyone more power than they had before: a Manager can now read
the catalogue and still cannot change a role.

The second problem is the more interesting one. "Every route has a permission
check" is a rule that is easy to state and easy to break, because a route
that **forgets** its dependency looks exactly like one that has it. Nothing
fails; the route is simply open. A review catches the instances that exist at
the moment it runs and says nothing about the next one.

So the rule had to become a check. The script reads the route table the
application itself builds, which means it cannot drift from what the server
actually serves — there is no second list to keep in step. Each rule was
verified by **injecting the fault it looks for** and confirming the check
reported it, then removing the fault: a check that finds nothing is only
evidence if it *can* find something.

**The two allowlists are short and every entry carries a reason.** Eight
routes are open to the world (the probes, the login, the bootstrap, the
password reset, the root pointer). Nine act on the caller's own account. One
— the reports route — resolves its permission from the report's kind at
request time, which a static check cannot see. A route that is not on one of
the three lists has to be protected.

**What the check cannot do.** It reads the code; it does not run the system.
A route can pass every check and still be wrong — a permission checked against
the wrong thing, a missing object-level check, a transaction that does not
cover what it should. Those are found by the test suite and by reading.

**Blocks.** Phase 8 (the security review workstream). Shipped.

**Revisit when.** The route table changes shape — a dynamic router that
builds its paths at startup, for instance — at which point the walk needs to
know how to follow it.

---

### DEC-33 — What a screen does when the server does not serve it

**Decision.** A screen whose endpoint the server does not serve **stays, and
says so**. It names the endpoint, in the message catalogue, in both
locales, and it shows **no data at all** rather than data the server did
not send. Where the feature has a **working part** — a password change
that posts, a theme that applies, a list that reads — the screen keeps
that part and reports the gap for the rest.

**Status.** Decided.

**Rationale.** The frontend was being wired against the API, and eleven
areas turned out to have no endpoint. There were three ways to handle
each, and the choice mattered more than it looked. **All eleven have
since been closed** — the pharmacy profile, the security policy, the
tax-rule CRUD, the three stock writes, the quotations, the notifications
and their preferences, the bank account, the appearance settings and the
tender switch — and the rule is what all eleven of those screens now
follow.

**Hide the screen.** This breaks a link. The navigation has
`/sales/quotations`, `/notifications` and the rest, because the contract
specifies them; removing the screen removes the link but leaves the
contract, and the next person to read the contract builds the screen
again without knowing the others exist.

**Show it with invented rows.** This is what the screens did, and it is
the worst of the three. The security screen typed in a minimum password
length of 8, a session timeout of 30 minutes and 5 login attempts; the
pharmacy profile typed in a licence number of `PH-2024-NYC-00123` — a
**New York** licence, on a screen belonging to a pharmacy in Dhaka — and
an expiry of `2025-12-31`, which was in the past; the payment screen
typed in a routing number of **`021000021`**, which is a real **United
States** routing number, for a bank that is not this shop's. The
notification screen held five preferences whose toggles persisted
nowhere. **Every one of those numbers has been replaced by the server's
own**, and the screens that carried them now read the real thing.

Every one of those was plausible. That is what makes them dangerous: a
pharmacist reading "Password length 8, session timeout 30 minutes" has
no way to tell a rule the server enforces from a number someone typed
into a form. The screen was not obviously broken, so nobody would ask
whether it was true. **A screen that is confidently wrong is worse than a
screen that is absent**, because the absence gets investigated.

**Say what is missing.** The screen names the endpoint. That turns the
gap into a **specification** the backend team can read, from the screen
itself, and it is legible to the operator: a manager who opens
`/settings/notifications` and reads "not available in this build,
`/settings/notifications`" knows what is happening, where a screen full of
zeroes and a `10%` tax rate does not.

**And when the endpoint arrives, the screen follows it.** `/settings/tax`
was one of these screens; Phase 9 built `/api/v1/tax-rules` and the
screen now lists, creates, deactivates and re-defaults the shop's **own**
rules. It did not keep the four invented ones it used to show, and it did
not keep a "Default Tax Rate (%)" field holding `10` — a rate DEC-7
explicitly leaves provisional until the pilot pharmacy sets it. The
invented rows were removed, not decorated.

`/settings/pharmacy` and `/settings/security` were two more, and Phase 9
built their endpoints too. The pharmacy screen now reads and edits the
pharmacy's own row, and the invented New York licence and the expired
licence date are **gone**. The security screen now reports the policy the
server enforces, read from the same constants the validator and the rate
limiter use — and it still offers **no switch**, because the policy is
read-only (DEC-36). The working password change on that screen stayed
working throughout, exactly as this decision says a working part should.

**The three stock documents were three more, and they were closed in Phase 9
Wave 4.** The adjustments, transfers and counts pages were `UnavailablePanel`s
— they said the endpoint was missing and named it. The endpoints now exist,
and the three pages show **the server's own documents**: the adjustments page
lists the server's adjustments with their signed quantities, the transfers
page offers **dispatch** and **receive** — the two acts a transfer has — and
the counts page offers **post**, which is what snapshots the quantity and
writes the movements. The old pages' four adjustment types became five, and
the missing one (`restock`) is the defect this wave closed.

**The rule that decides the sub-cases.** The question is not "can I fake
this?" but **"is there a server's answer for this?"**. If there is, the
screen shows it. If there is not, the screen says the endpoint is
missing. A **number the server chose** is shown; a number the server
does not choose is not. That single question settles the awkward cases:
the theme was shown (the server's bootstrap script and the top bar's
toggle both write `bunotiq-theme`, so there *is* an answer); the palette
was not (the colours were compiled into `globals.css` and there was no
endpoint that read them); the tenders were shown
(`GET /payment-methods` serves them), a switch on them was not
(`PATCH /payment-methods/{id}` did not exist).

**Both of the latter two are now answered.** The palette is served by
`GET /api/v1/settings/appearance` and the tender switch by
`PATCH /api/v1/payment-methods/{id}` — both built in Phase 9 Wave 7, and
both recorded in DEC-39. The screens now show the server's answer and
offer a switch that changes it.

**The awkward case: a filter that does nothing.** `stock_status=low` was
accepted by both `GET /medicines` and `GET /stock` and **ignored** — the
service declared the constant and then branched only on `in_stock` and
`out_of_stock`, so `low` fell through and returned every row. This was
worse than a missing endpoint, because the endpoint *worked*. The caller
was not refused; the caller was **answered wrongly**.

**Settled in Phase 9.** The filter now works, and the parameter is a
**closed set** — `in_stock`, `low`, `out_of_stock` — so an unrecognised
value is a `422` at the router rather than a no-op. The definition of
"low stock" lives in one place,
`backend/app/services/stock_status_service.py`, and the dashboard's
`low_stock_count` and both `stock_status=low` filters read it, so they
cannot drift. The frontend offers `low` as a real filter option on both
the Medicines page and the Stock Levels page.

The general rule this case taught is worth keeping: **a filter that
cannot silently do nothing.** A closed set of values, refused at the
edge, is the difference between a filter that works and one that looks
like it works.

**Why not a mock?** A mock in the frontend is a promise the server will
keep, and this server cannot. The moment a real endpoint arrives, the
mock and the endpoint disagree, and the mock is the one the frontend
trusts.

**Blocks.** Nothing. This is the rule the frontend follows, and every
screen that was built under it now reads the server's answer.

**Revisit when.** The backend serves one of these endpoints — then the
gap panel is replaced by the real screen, and the decision has been
obeyed rather than revisited. **That has happened for all eleven.** The
trigger is spent, and the decision stands on its own terms for the next
gap.

---

### DEC-34 — The catalogue and the seeded table are checked against each other

**Decision.** The permission catalogue (`app/core/permissions.py`) is the
**only** source of truth, and the `permissions` table is **seeded from
it** and **checked against it**. A key that is in the catalogue and not in
the table is a defect, and a test fails the build when it happens.

**Status.** Decided.

**Rationale.** This was found by counting, not by a test failing. Phase 8's
security review added two rights to the catalogue:

- `devices.view` — reading the list of terminals;
- `settings.view_roles` — reading the roles and the permission catalogue.

Both were **enforced** by live routers (`routers/devices.py` guards the
terminal list; `routers/roles.py` guards the role catalogue) and both were
already in `ROLE_SEEDS`. But no migration ever **wrote them into the
`permissions` table**, so the catalogue held 69 keys while the seeded table
held 67.

**Why it did not crash.** The guards resolve a permission by joining the
staff member's grants through `permissions.id`, and a grant for a key that
is not in the table cannot exist — so those two screens were reachable only
by a member who was granted the key by some other route, and for everyone
else the guard had no row to match. **The right was documented and
unenforced.** That is the worst kind of gap: it looks correct.

**Why a seed and not a change to the routers.** The routers were right.
Reading the terminal list and reading the role catalogue are rights in
their own right, not side effects of approving a device or changing a role
— that separation is DEC-32. The catalogue was right too. What was missing
is the third step: the table the catalogue is supposed to be seeded into.
Migration `0013_seed_view_permissions` seeds the two keys and the grants
that follow from `ROLE_SEEDS`, idempotently and validated against the
catalogue, exactly as `0002`, `0006`, `0007` and `0011` were.

**The check that catches the next one.** The frontend used to mirror the
catalogue in a TypeScript file and a test compared the two. The frontend no
longer does that — the permissions screen reads `GET /permissions` and the
roles screen reads each role's own keys, so a static mirror would have been
a second copy of the truth that could drift and that nothing reads. The
test now checks the **seeded table** against the catalogue instead, which
is the stronger check: the guards read the rows, so the rows are what has
to be right.

**Blocks.** Nothing. This is a rule about how the catalogue is seeded and
verified.

**Revisit when.** The catalogue changes shape — for instance if the
`permissions` table stops being seeded by migration and starts being owned
by the application, in which case the check moves to the application.

---

### DEC-35 — A tax rule is deactivated, never deleted

**Decision.** A tax rule that has been used on a sale is **deactivated**
(`is_active = false`), never deleted. A rule that has **never** been used may
be deleted outright. The code is **not** editable on a rule: a rule with the
wrong code is retired and a new one created.

**Status.** Decided.

**Rationale.** `sale_items.tax_rule_id` points at the rule that priced the
line, and `sale_items.tax_rate_snapshot` carries the rate the customer was
actually charged. A delete would leave the sale line pointing at nothing, and
the receipt would lose the rule that priced it — a receipt the customer keeps
as their proof of what they paid. The refund or audit that reads it years
later would find nothing.

The **deactivation** is the alternative that keeps both: the rule stays in the
table, the sale line still resolves, and the rule stops applying to any new
sale. The shop can then create a corrected rule and move the default, and the
history stays whole.

The **code** is treated the same way, for the same reason. It is the key the
shop's own vocabulary is built on — `VAT-15` appears on receipts, on
paperwork and on the shop's invoices — and a rule whose code changed
underneath its own history would make that history unreadable. The code is
therefore immutable, and a rule with the wrong code is retired and replaced.

**The partial unique index makes the retirement safe.** `tax_rules` carries
`uq_tax_rules_one_code`, a unique index over `code` **where `is_active`**. A
deactivated rule therefore **releases its code**: the shop may retire
`VAT-15` and use the code for a different rule later, and the old rule's
history is undisturbed. Reactivating a rule whose code another active rule
has since taken is refused — the endpoint checks the code before it
reactivates, so the refusal arrives as a readable error rather than a
database constraint violation.

**The default cannot simply be retired.** `is_default` is **exactly one** rule
per `tax_type` at a time, and the pricing service's resolution depends on it.
Retiring the default would leave the shop with no default at all, and the next
sale would resolve no tax without anybody having decided that. So the
deactivation of a default rule is refused (`409 tax_rule.is_default`), and the
operator moves the default first. Moving it **demotes the old default in the
same transaction**, so there is never a moment with two defaults or none.

**Blocks.** Nothing. This is a rule about how a rule is retired.

**Revisit when.** Nothing in the schema suggests this will change. If a rule
ever needs to be *gone* rather than retired — for instance because the shop
entered it in error and it was never used — the delete path already exists and
covers it.

---

### DEC-36 — The security policy is served read-only, and the two identity rows stay separate

**Decision.** `GET /api/v1/settings/security` reports the policy the server
enforces and there is **no `PATCH`** for it. The two identity rows —
`business_settings` and `pharmacy_profile` — are served by **two separate
endpoints**, and neither reads the other.

**Status.** Decided.

**Rationale.** The contract's §12 table had listed `GET`/`PATCH` for
`/settings/security`, and the table was **wrong**. The policy is enforced in
the server's code and configuration: `passwords.validate_password_strength`
uses `password_min_length` and the three `password_require_*` flags,
`rate_limit_service.is_locked_out` uses `login_max_attempts` and
`login_lockout_minutes`, and `session_service.resolve_session` uses the two
session lifetimes. A `PATCH` on those fields would **accept a number and leave
the enforcement exactly as it was** — the operator would believe a rule was in
force that was not, which is the same failure as the old screen's typed-in
figures, only harder to spot because the save would report success.

**A setting that does not change the enforcement is a lie about the shop's
rules.** So the endpoint is a **report**, not a setting, and the frontend
offers **no switch** on it at all. The contract table was corrected to match
the honest implementation rather than the other way round.

**The report cannot drift.** The service reads the same `security_settings`
the enforcers read, and two tests hold it there: one compares the reported
figures against the constants, and one feeds the reported minimum length to
`validate_password_strength` and checks that one character shorter is refused
and the minimum itself is not. A number on the screen is the number the
validator uses.

**The two identity rows are genuinely different rows.** `business_settings`
carries the shop's **trading** name, the invoice prefix, the currency and the
receipt's six print toggles; `pharmacy_profile` carries the pharmacy's
**registered** identity — the licence, the logo, the owner's name and
signature, and the postal address. The receipt prints **both**. The old
`/settings/pharmacy` screen pointed at `/settings/business` as "the row that
can be edited" — which was true, and also the wrong answer, because it was
pointing away from the row the screen was about. Each row now has its own
endpoint and its own screen.

**`nid_number` is not editable from a settings screen.** It is excluded from
the response schema, and it is excluded from the **request** schema too. The
owner's national ID is not the shop's to type in from a settings screen, and
the update schema refuses unknown fields rather than dropping them — a
silently-dropped field is the worst outcome available, because the caller is
told the change was applied and it was not.

**Blocks.** Nothing. This is a rule about how these endpoints behave.

**Revisit when.** The policy becomes **data** rather than configuration — that
is, when it is stored in a row the server reads at enforcement time. Then a
`PATCH` would change the enforcement and the read-only rule would no longer
apply. Nothing in the schema suggests that will change.

---

### DEC-37 — A stock write is one transaction, and a count is snapshotted at posting

**Decision.** The three stock writes — the adjustment, the transfer and the
count — share **one** writer (`app/services/stock_write_service.py`), and it
holds two rules:

1. **One transaction.** The `stock_levels` figure and the `stock_movements`
   ledger row are written together. Either both land or neither does.
2. **The rows are locked `FOR UPDATE`, in ascending `(batch_id,
   location_id)` order**, so two documents touching the same batch cannot
   deadlock and cannot both read the same "before" quantity.

And a count adds a third:

3. **The system's quantity is snapshotted at posting time**, not when the
   count was opened.

**Status.** Decided.

**Rationale.** The three writes do the same thing at the bottom: they change
a quantity on a shelf and append a row to the append-only ledger saying so.
If each did it its own way, the three would drift, and the drift would show
up as a ledger that does not reconcile against the projection — a failure
that is invisible until someone reconciles it, which is exactly the failure
nobody looks for.

**A half-applied stock write is a figure nobody can defend.** If the level
moves and the ledger row does not, the shelf and the record disagree and
there is no way to say which one is true. The database cannot express "these
two writes are one thing" across two tables, so the transaction is the
mechanism, and the discipline is that **there is one place that does it**.

**The lock order is not a detail.** Two documents touching overlapping
batches, taken in the same order, queue behind each other. Taken in
different orders — one touching batch A then B, the other B then A — they
deadlock, and a deadlock that the database resolves by killing one of the
two transactions is a stock write that failed for a reason that has nothing
to do with the stock. The writer sorts the pairs before it locks them, so
the order is the same every time.

**The quantity on the wire is positive; the direction comes from the type.**
A client asking for a subtraction of 2 sends `quantity: 2.000` and
`adjustment_type: "subtraction"`. The signed delta the ledger carries is
computed server-side. A client that sent `-2` would be asking the server to
work out whether a negative quantity means "remove two" or "add minus two",
and the answer would depend on the type — two readings of one field, which
is how a sign error becomes a stock error. The same rule governs the
transfer, whose two movements are equal and opposite: the client sends one
positive quantity and the service derives the two signed deltas.

**`quantity_before` and `quantity_after` are recomputed server-side.** They
are the figures the locked `stock_levels` row held, and a client that sent
its own would be asking the server to believe a number it can check. The
ledger's `CHECK (quantity_after = quantity_before + quantity_delta)` then
cannot fire.

**A zero delta writes no row.** The ledger refuses a movement that changes
nothing, and rightly: a count line that was counted correctly produces no
movement at all.

**The count's snapshot is taken at posting, not at opening.** This is the
one rule here that could plausibly have gone the other way, and the reason
it did not is that the count answers a question with **two halves**: "what
did we believe, and what was actually there?" If the expected quantity were
read when the count was opened and the shelf was sold from in between, the
count would report a variance against a belief that no longer existed —
and the variance, which is what a manager acts on, would be a fiction. So
the snapshot is read under the same `FOR UPDATE` lock as the posting
itself, and both halves of the question come from the same moment.

**"Not counted" is not "counted as zero".** A line whose `counted_quantity`
is null was never reached; it leaves the shelf's stock alone and posts no
movement. A line counted as zero takes the stock off the shelf. The
distinction is the difference between a stocktake and a write-off, so the
`NULL` is preserved all the way through.

**A posted document is never edited.** A mistake in a posted adjustment is a
second, opposite adjustment; a mistake in a posted count is a correcting
count; a mistake in a dispatched transfer is a new transfer. The database
refuses the edit — migration `0014` adds `bunotiq_stock_document_immutable()`
for the header and `bunotiq_stock_line_frozen()` for the lines — and no
service offers one.

**The adjustment's draft is not the client's business.** The header is
written in `draft` so the totals can be filled in once the lines exist, and
the `posted` transition is the last thing that happens in the transaction.
There is no draft an operator can return to, because an adjustment that has
not moved anything yet is a piece of paper rather than a stock event.

**Blocks.** Nothing. These are rules about how the three writes behave.

**Revisit when.** The stock model grows a **negative-stock policy** — an
allowance, a write-down-at-zero, or a "may go negative with approval" mode.
The refusal currently turns on `quantity_on_hand >= 0`, the same figure the
`stock_levels` `CHECK` guards, and that is a decision about *whether* to
refuse rather than about how to write. If the policy changes, the check
changes with it, and the check is the only place the rule lives.

---

### DEC-38 — The inbox is per person, and reading it is not an administrative act

**Decision.** The notification inbox is **per person**, and it is guarded by
`notifications.view` — a right **every** role holds. `notifications.manage`
stays with the Administrator alone. The two are separate acts: *generating*
a notification for other people is administrative; *receiving* one is part
of doing the job.

**Status.** Decided.

**Rationale.** An inbox that shows everybody's alerts to everybody is not an
inbox, it is a noticeboard. The shape that makes it per person is two
tables: `notifications` holds the **fact** — a batch is expiring, a medicine
has fallen to its reorder level — and `notification_recipients` holds **one
row per person who has to see it**, with that person's own `read_at` and
`dismissed_at`. The query starts at the recipient table and is bounded by
the caller's own id, so there is no global "seen" flag that one person's
reading would clear for everybody else.

**Reading your own alerts is not an administrative act.** The contract
already named `notifications.view`, but the catalogue held only
`notifications.manage` — which **only the Administrator had**. A cashier
could not read the low-stock alerts about their own shelf, because the only
right that would let them was the right to configure notifications for
everybody. That is the same seam DEC-34 recorded for Phase 8: the right was
documented and unenforced. Wave 6 added `notifications.view` to the
catalogue, granted it to every role, and migration
`0017_seed_notifications_view` seeded it, exactly as `0013` did for the
Phase 8 keys.

**The content is a catalogue key, never a sentence.** A notification row
stores `title` and `message_key` as **keys** into the message catalogue, and
the values in `message_params`. The server never writes a display string, so
a notification can be shown in the member's own language without the server
knowing what language it is in (F-111).

**The generator cannot repeat itself.** A notification carries a
`dedupe_key` under a **partial unique index**. The generator runs on a
schedule and the shop's state does not change between two runs, so without
the key the same alert would be raised every night. A condition that is
still true raises no second alert; a condition that was resolved and came
back raises a **new** one.

**The bell and the page read one source (F-86).** Both call
`GET /api/v1/notifications`. The bell's failure state is deliberately
**not** "0 unread" — a failed request sets the count to unknown, because a
zero would read as "nothing to do" and would be a lie about a request that
never came back.

**The preferences are a column that already existed.** The settings live in
`staff_members.notification_preferences`, and the endpoint takes **no member
id** — so the row written is the one the session belongs to, always. There
is nothing for a caller to aim the write at somebody else's row. The
preferences endpoint needs only a **session**, not a permission: every
member has preferences, the column is `NOT NULL` with a `{}` default, and a
member who cannot see the notifications list can still turn off the alerts
they do not want.

**Absent means on.** A key the column does not hold is an alert the member
has never been asked about, and the generator treats that as *wanting it* —
so a member who has never opened the settings screen still receives them.
The screen reads the server's answer rather than assuming a default, so
the two can never disagree.

**An unknown key is refused** with `422 validation.failed`, rather than
being stored and never read. A setting that is stored and never read is a
setting that silently does nothing.

**Blocks.** Nothing. These are rules about how the inbox behaves.

**Revisit when.** The inbox grows a **broadcast** — a notification
addressed to the shop rather than to a person. A broadcast has no
recipient row, which breaks the "one row per person" shape; it would want
its own table or its own recipient-row convention, and the decision would
have to be made then.

---

### DEC-39 — A bank account is retired, not deleted; the palette is an override; a tender is switched off

**Decision.** Three rules, one for each of the three gaps Phase 9 Wave 7
closed.

1. **A bank account is soft-deleted.** The row survives with `deleted_at`
   set, is deactivated, and releases the default. There is no hard delete.
2. **The palette is an override, not the palette.** The design system's
   colours stay compiled into `globals.css`; what the server holds is what
   the shop has *changed*, applied on top as CSS-variable overrides. An
   empty map means the shop uses the application's own colours.
3. **A tender is switched off, never deleted.** `is_active` goes to
   `false`; there is no delete route for a tender, and the last active
   tender cannot be switched off.

**Status.** Decided.

**Rationale — the bank account.** The bank details appear on an **invoice**,
and an invoice is a document that has **already been handed to a customer**.
A hard delete would leave that paper pointing at an account that no longer
exists, and the shop would be unable to answer "which account did we print
on that invoice?" — a question asked months later, about a document the
customer still has. Soft-deleting keeps the reference and drops the account
from the list, so the operator's list is what they can use and the paper is
still answerable.

This is the same reasoning as DEC-35 (a tax rule is deactivated, never
deleted) and DEC-14 (a quotation is marked `converted`, never edited), and
it is the same shape of hazard: **a document that has left the building
still refers to a row.** The remedy is always the same — the row survives,
and a flag says whether it is still in use.

The **account number is a string** for the same class of reason: a bank
account number may carry leading zeros, and a leading zero dropped by an
integer round-trip is an account that no longer exists. A number that
cannot hold every valid value is a number that will eventually be wrong.

**Rationale — the palette.** The build must not depend on a database to be
legible. A shop whose database is down still needs screens it can read, so
the design system's colours are compiled into `globals.css` and stay there.
What the server holds is the **difference** — the shop's override — and the
frontend applies it on top. Storing the whole palette in the database would
mean the design system's colours were pinned to whatever the database said
at install time, and a design system change would need a migration for every
shop.

The palette is a **map of CSS custom properties to hex values**, not a
column per colour. The token list is the design system's, and a field per
colour would mean a contract change for every new colour the design system
grows. The map is also a **closed set** of tokens: a palette that could set
*any* custom property could set `--radius` to a number, and a value that is
not a hex colour renders nothing at all — a broken screen that looks like
it worked. Both are refused at the edge rather than stored and discovered.

**Rationale — the tender.** `sale_payments.payment_method_id` points at the
tender, and the receipt names it. A tender that has taken a sale is paper
in the same way an invoice is paper, and it is **switched off** rather than
deleted. This is DEC-35's rule applied to the till: the same row, the same
reference, the same hazard.

The **last tender cannot be switched off**, and the refusal is
`409 payment_method.last_tender`. A till that accepts nothing cannot take
money, and the shop would be locking itself out of its own till with a
switch. The guard is a `409` rather than a silent no-op, so the operator
learns what happened.

The **read and the write are different rights.** `GET /payment-methods` is
`sales.access`, because the till must know which tenders it accepts — a
cashier needs that. **Changing** the shop's tender configuration is
`settings.payment_settings`, because that is the owner's decision about
how the shop takes money. The same asymmetry governs the bank accounts:
the shop's banking details are the owner's own row, gated on the same
right.

**Why the account number is out of the audit row.** The audit trail is read
back by whoever investigates a transaction and is retained for years. The
shop's bank account number does not belong in it. The audit row names the
bank and the account's holder instead. The number is **in** the response —
the owner typed it in and needs to read it back against the bank's own
paper — and it is redacted from the **logs** through `REDACTED_KEYS`, which
is where a request body logged whole would otherwise carry the shop's
banking detail into the log store.

**Blocks.** Nothing. These are rules about how the shop's own configuration
is retired and shown.

**Revisit when.** The bank account needs to be *gone* rather than retired —
for instance because the shop entered it in error and it was never printed
on an invoice. The soft delete keeps the row, and a hard-delete path could
be added for accounts that have never appeared on a document, exactly as
DEC-35 keeps one for tax rules that have never been used. Nothing in the
schema suggests this will be needed soon.

---

### DEC-40 — A filter says what the server can answer; a request that cannot be honoured is refused, not absorbed

**Decision.** Two rules, both settled by the Wave 8 live probe rather than by
the contract.

1. **"Low stock" is defined once, and the definition judges a medicine that
   has never been stocked.** The stock totals are joined with an **outer**
   join and the figures are coalesced to zero, so a medicine with no batch
   and no stock row is still judged — and a medicine with no stock at all is
   the lowest there is. The filter and the dashboard's count read that one
   definition.
2. **A request field that cannot be honoured is refused, not dropped.** A
   `PATCH` that sends a tax rule's `code` gets `422`, not `200`. The request
   schemas forbid unknown fields.

**Status.** Decided.

**Rationale — the outer join.** The inner join that was there first was
correct SQL and wrong arithmetic. It joined the medicines to the stock
totals, and a medicine that has never been stocked has **no totals row** to
join to — so the join dropped it, and it vanished from the low-stock list and
from the dashboard's count. The medicine was not low; it was **absent**, and
absence is not a stock level. The shop's most urgent alert — the item it has
none of — was the one item the alert never named.

The tempting fix is to coalesce **inside** the totals subquery, so a
medicine with no stock reads as zero. That does not work either: a subquery
that coalesces its own figures still produces **no row** for that medicine,
and an outer join to a missing row is a missing row. The zero has to be
applied **after** the join, which is what `zero_filled_on_hand` and
`zero_filled_available` exist for.

**One definition, read by two callers.** The filter and the dashboard count
are two questions — "which medicines are low?" and "how many are low?" — and
they were two answers to one question. They now read the same
`low_stock_condition`, so the list and the count cannot disagree. A count
that does not match the list beside it is a number the operator cannot act
on.

**Rationale — the refused field.** DEC-35 made a tax rule's code
**immutable**: the code names the rule on a printed receipt, and changing it
would leave paper referring to a rule that no longer exists under that name.
The schema enforced that by simply **not having a `code` field** on the
update schema. But Pydantic's default is to **ignore** fields it does not
know, so a `PATCH` sending `{"code": "VAT-CHANGED"}` came back `200 OK`,
reported the unchanged rule, and the client — which had sent a new code —
believed the code had changed. The server had refused to do the thing and
said nothing.

The request schemas now set `extra="forbid"`, so the unknown field is a
`422` and the client learns the truth. This is the same rule DEC-33 rests
on, seen from the other side: **the server's answer must be the answer.** A
`200` that quietly declines to do what was asked is an answer that lies, and
the client that reads it is misled by the one screen it trusted.

The rule generalises: a field that cannot be honoured is **refused at the
edge**, where the caller can see it, rather than absorbed into a success.
Every request schema in the application forbids unknown fields, so the
refusal is uniform and a client never has to guess whether a field took
effect.

**Blocks.** Nothing. These are rules about what a filter counts and what a
refusal says.

**Revisit when.** The low-stock definition needs a third state — "not
counted" as distinct from "zero" — for instance when a shop wants medicines
it has never stocked excluded from the alert for a reason other than having
some. That would need a third condition and a place to record it; nothing
in the schema suggests it will be needed soon.

---

## What this file does not decide

Some open items remain in `docs/database-planning.md` §7. They are **not**
Phase 0 decisions — they are implementation choices that belong to the phase
that builds them:

| Item | Decided in |
|---|---|
| The `tax_rules` seed values | Phase 3, after DEC-7's rate is confirmed |

The two Phase 6 items that used to sit here are now decided: prescription
attachment storage is **DEC-24**, and the approval workflow depth is
**DEC-19** and **DEC-21** — one approver on a purchase order, and a rejection
that takes the approval permission.

---

## Change log

| Date | Change |
|---|---|
| 5 December 2026 | Initial record. DEC-1..DEC-18 resolved. DEC-2 and DEC-7's rate recorded as provisional pending pilot-pharmacy confirmation. |
| 6 December 2026 | DEC-19..DEC-24 added, settled while Phase 6 built the Purchasing and Prescriptions groups. The two open items that named Phase 6 — attachment storage and the approval workflow depth — are now decided (DEC-24, DEC-19 and DEC-21) and removed from the open list. |
| 6 December 2026 | DEC-25..DEC-28 added, settled while Phase 7 built the Finance and Reports groups: who computes the register's expected cash (DEC-25), how a posted expense or income entry is corrected (DEC-26), where a payment document lives (DEC-27), and how a report keeps revenue and outstanding balance apart (DEC-28). |
| 7 December 2026 | DEC-29 added, settled while Phase 8 hardened the audit trail: the audit log carries a database-computed hash chain, and verifying or rebuilding it is a separate, permission-gated act from reading it. |
| 7 December 2026 | DEC-30 added, settled while Phase 8 hardened the backups: the generations are sealed with a key that is not the session secret, retention is bounded by both a count and an age, and a restore drill proves the backup by restoring it into a scratch database and checking the result. |
| 7 December 2026 | DEC-31 added, settled while Phase 8 hardened device revocation: revoking a device revokes the sessions bound to it, the sync endpoints bind a session to the device it talks through, and rotating a credential is a separate operation from revoking a terminal. |
| 7 December 2026 | DEC-32 added, settled while Phase 8 hardened access: reading the role catalogue and changing it are separate rights, and the rule that every protected route declares a permission became an automated check over the application's own route table. |
| 8 December 2026 | DEC-33 added, settled while the frontend was wired against the API: a screen whose endpoint the server does not serve **stays and names the missing endpoint**, rather than hiding the screen, showing invented rows, or leaving a control that does nothing. The rule that decides the sub-cases is "is there a server's answer for this?" — a number the server chose is shown; a number it does not choose is not. |
| 8 December 2026 | DEC-34 added, settled while the frontend was verified against the API: the permission catalogue is the **only** source of truth, the `permissions` table is seeded from it and **checked against it**. Phase 8's `devices.view` and `settings.view_roles` were guarded by live routers but never seeded — documented rights that were unenforced. Migration `0013` seeds them, and the test that compared the catalogue to a frontend mirror now compares it to the **seeded table**, which is what the guards actually read. |
| 8 December 2026 | DEC-35 added, settled while Phase 9 closed the tax-rules gap: a tax rule that has been used on a sale is **deactivated**, never deleted, because `sale_items.tax_rule_id` points at it and the receipt must keep its reference. A rule's **code** is immutable for the same reason, and the partial unique index means a deactivated rule **releases** its code. The default rule cannot be retired until another rule has taken over. |
| 8 December 2026 | DEC-36 added, settled while Phase 9 closed the pharmacy-profile and security-policy gaps: the security policy is served **read-only**, because a `PATCH` on a figure the enforcement does not read would accept a number and leave the rule in force exactly as it was — a setting that does not change the enforcement is a lie about the shop's rules. The report is held against the enforcement by two tests. The two identity rows, `business_settings` and `pharmacy_profile`, are served by two separate endpoints; neither reads the other, and the owner's national ID is not writable from a settings screen at all. |
| 8 December 2026 | DEC-37 added, settled while Phase 9 built the three stock writes: the adjustment, the transfer and the count share **one** writer, so the ledger and the projection cannot drift apart; the level and the ledger row are written in **one transaction**, and the `stock_levels` rows are locked `FOR UPDATE` in ascending `(batch_id, location_id)` order so two documents touching the same batch cannot deadlock. The **direction of an adjustment comes from its type, not from the sign of the number on the wire** — the client always sends a positive quantity, because "remove two" and "add minus two" are two readings of one field and a sign error becomes a stock error. A count's expected quantity is **snapshotted at posting**, not when the count was opened, so the variance a manager acts on is measured against the belief that actually held at that moment; and a line whose counted quantity is null was **not counted**, which is not the same as counted as zero. |
| 8 December 2026 | DEC-38 added, settled while Phase 9 built the notifications: the inbox is **per person** — the fact is one row in `notifications`, and each person who has to see it gets one row in `notification_recipients` with their own `read_at` and `dismissed_at`. Reading your own alerts is **not an administrative act**, so `notifications.view` is a right every role holds and `notifications.manage` stays with the Administrator alone; the contract had named `notifications.view` all along, and the catalogue had not caught up — the same seam DEC-34 recorded for Phase 8, closed by migration `0017`. The content is a **catalogue key**, never a sentence, so a notification can be shown in the member's own language; the generator's `dedupe_key` stops the same alert being raised every night; and the bell and the page read **one** endpoint, so they cannot disagree (F-86). The preferences are the `staff_members.notification_preferences` column, the endpoint takes **no member id**, and an absent key means **on**. |
| 8 December 2026 | DEC-39 added, settled while Phase 9 closed the last three gaps — the bank account, the appearance palette and the tender switch. A **bank account is soft-deleted**, because the bank details appear on an invoice and an invoice is paper that has already been handed to a customer; the row survives so the shop can still answer "which account did we print on that invoice?", and the **account number is a string**, because a leading zero dropped by an integer round-trip is an account that no longer exists. The number is in the response — the owner needs to read it back against the bank's paper — but **out of the audit row** and redacted from the logs. The **palette is an override**, not the palette: the design system's colours stay compiled into `globals.css`, because the build must not depend on a database to be legible, and what the server holds is the shop's difference from them; the token set is **closed** and a value must be a hex colour, so a broken screen cannot be stored. A **tender is switched off, never deleted**, because `sale_payments.payment_method_id` points at it and the receipt names it — the same hazard as DEC-35's tax rule — and the **last active tender cannot be switched off**, so the shop cannot lock itself out of its own till. The **read and the write are different rights**: the till reads the tenders on `sales.access`, the owner changes them on `settings.payment_settings`. |
| 9 December 2026 | **Wave 8 closed the loop, and DEC-33's own remedy was retired with it.** With all eleven gaps closed, the `UnavailablePanel` and its `common.notAvailableInThisBuild` message were **deleted** from the frontend and from both locales — a panel that says "not available in this build" on a screen that **is** available is a lie in the opposite direction, and a message that outlives its condition is a message that is always wrong. DEC-33 was not revisited; it was **obeyed**: every gap panel was replaced by a real screen that reads the server's answer, and what remained was a rule for the *next* gap rather than a description of the last one. The section the rule lives in — `docs/api-contracts.md` §19 — survives as the **gap register**, now a table of what each area serves and which wave closed it, so a future gap has somewhere to be recorded and a reader of the past can see how each one was answered. |
| 9 December 2026 | **DEC-40 added, settled by the Wave 8 live probe.** The probe found two real defects that the contract could not have: the `stock_status=low` filter and the dashboard's low-stock count both **omitted** any medicine that had never been stocked, because the join to the stock totals was inner and a medicine with no stock row had no row to join to — the shop's most urgent alert named the fewest medicines. The join is now an **outer** join with the figures coalesced to zero, and the filter and the count read **one** definition, so the list and the number beside it cannot disagree. And `PATCH /api/v1/tax-rules/{id}` **silently dropped** a `code` the client had sent, answering `200 OK` while the immutable code stayed as it was — a success that quietly declines to do what was asked. The request schemas now **forbid unknown fields**, so the same request is refused with `422` and the client learns the truth. Both fixes carry regression tests, and the rule behind the second is DEC-33 seen from the other side: **the server's answer must be the answer.** |
