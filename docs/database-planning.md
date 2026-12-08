# BunotiQ Pharmacy POS — Database Planning

**Version:** 1.0 · **Updated:** 8 December 2026

The data model for BunotiQ. It is derived from `docs/product-specifications.md`
§4 (domain model) and `docs/features-planning.md`, and it was the input to the
first Alembic migration (Phase 1).

**Status:** **implemented.** Every table in §2 is built and migrated; the
database is at head `0018_bank_and_appearance`. The live figures are
**74 tables · 998 columns · 174 foreign keys**.

---

## 1. Conventions

These apply to every table in §3. They are not repeated per table.

### Types

| Concern | Type | Rule |
|---|---|---|
| Money | `NUMERIC(14,2)` | Never `float`, in the database, Python or TypeScript |
| Rate / percent | `NUMERIC(7,4)` | Discounts, tax rates, reorder levels as ratios |
| Quantity | `NUMERIC(14,3)` | Fractional stock units supported (e.g. 500mg = 0.5 tablet) |
| Timestamp | `TIMESTAMPTZ` | Always UTC. `now()` at insert |
| Business date | `DATE` | `Asia/Dhaka` calendar day, never a timestamp |
| Short text | `VARCHAR(n)` | n chosen per column, never a blanket `TEXT` for codes |
| Long text | `TEXT` | Notes, clinical notes, remarks |
| Enum-ish | `VARCHAR(n)` + `CHECK` constraint | Stable lowercase codes, never free text |
| Boolean | `BOOLEAN` | Defaults explicit, never `NULL` |
| JSON | `JSONB` | Only where the shape is genuinely open (settings, sync payloads) |

### Column conventions

| Convention | Detail |
|---|---|
| Primary key | `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| Offline-created rows | The client supplies the UUID; the server accepts it (see §4) |
| Timestamps | `created_at`, `updated_at` — `updated_at` maintained by the app, not a trigger |
| Soft delete | `deleted_at TIMESTAMPTZ NULL` on catalogue tables only. Financial tables are never soft-deleted |
| Active flag | `is_active BOOLEAN NOT NULL DEFAULT true` on catalogue and staff tables |
| Audit trail | `created_by UUID NULL REFERENCES staff_members(id)` on tables a human creates |
| Actor on transactions | `actor_id UUID NULL` — the staff member whose action caused the row |
| Money snapshots | Every line that records a price also records the cost and rate used |
| Enumerations | Checked with a `CHECK (col IN (...))` constraint, listed in the column table |

### Naming

- Table names: plural, snake_case (`sale_items`, `stock_levels`).
- Column names: snake_case.
- Foreign keys: `<singular_table>_id` (`medicine_id`, `batch_id`, `location_id`).
- Join tables: `<left>_<right>` alphabetically (`role_permissions`, `staff_roles`).
- Status columns: `status`, holding a stable lowercase code.

### Immutability

Three tiers, enforced at the database level:

| Tier | Tables | Enforcement |
|---|---|---|
| **Append-only** | `stock_movements`, `audit_logs`, `security_events`, `sync_operations` | `REVOKE UPDATE, DELETE` from the app role; insert-only grants |
| **Immutable after posting** | `sales`, `sale_items`, `sale_payments`, `customer_transactions`, `cash_movements`, `stock_adjustments`, `purchases`, `expenses`, `income_entries`, `financial_transactions` | Application rule; a `status` change to `voided`/`cancelled` is a new row in the reversal ledger, never an edit |
| **Mutable** | `medicines`, `customers`, `staff_members`, `roles`, settings | Ordinary `UPDATE`, audited |

The three stock documents each have a **second tier of their own**, because a
stock document is written twice: once as a draft and once as a fact.

| Tier | Tables | Enforcement |
|---|---|---|
| **Append-only** | `stock_adjustment_items`, `stock_transfer_items`, `stock_count_items` | The `bunotiq_stock_line_frozen()` trigger rejects any `UPDATE`/`DELETE` on a line whose parent has left the draft state |
| **Frozen once it leaves draft** | `stock_adjustments`, `stock_transfers`, `stock_counts` | The `bunotiq_stock_document_immutable()` trigger fires on the state the row is **leaving**, so the draft may be edited and the posted document may not |

A draft adjustment, transfer or count is editable — an operator must be able
to fix a mistyped batch. The moment it is posted, dispatched or received, the
header and every line are frozen by the database, not by the application. The
stock facts themselves live only in `stock_movements`, which is append-only
in every tier.

> Corrections are **reversals or new transactions**, never edits. A mistake in a
> posted sale is a `sale_return`, not an `UPDATE sales SET subtotal = ...`. A
> mistake in a posted expense is a cancellation that writes a reversing cash
> movement and a reversing ledger row — the row stays, so the correction is
> visible rather than silent.

### Indexing strategy

- Every foreign key gets a B-tree index.
- Every `status` column used in a list filter gets a partial or composite index.
- `created_at DESC` on every transaction header for reverse-chronological lists.
- `search` on `medicines` uses a trigram GIN index (`pg_trgm`) over name,
  generic name, SKU and brand name — the POS search box.
- Barcode lookup is a unique B-tree on `medicine_barcodes.barcode`.
- Partial unique indexes for `soft-delete` tables: `UNIQUE (x) WHERE deleted_at IS NULL`.

### Concurrency

- `stock_levels` carries a `version INTEGER` for optimistic concurrency, bumped
  on every write.
- Checkout uses `SELECT ... FOR UPDATE` on the `stock_levels` rows, or an
  atomic conditional update whose affected-row count is checked.
- `number_sequences` is allocated with `SELECT ... FOR UPDATE` inside the
  checkout transaction, so two terminals never mint the same invoice number.

### Reference number generation

All business numbers are minted server-side from `number_sequences`. The
offline client never generates one.

| Document | Format | Example |
|---|---|---|
| Sale invoice | `{PREFIX}{YYMM}-{NNNN}` | `PH2601-0001` |
| Purchase | `PUR-{YYYY}-{NNNN}` | `PUR-2026-0001` |
| Purchase order | `PO-{YYYY}-{NNNN}` | `PO-2026-0001` |
| Goods receipt | `GRN-{YYYY}-{NNNN}` | `GRN-2026-0001` |
| Payment | `PAY-{YYYY}-{NNNN}` | `PAY-2026-0001` |
| Expense | `EXP-{YYYY}-{NNNN}` | `EXP-2026-0001` |
| Income | `INC-{YYYY}-{NNNN}` | `INC-2026-0001` |
| Sales return | `RET-{YYYY}-{NNNN}` | `RET-2026-0001` |
| Purchase return | `PR-{YYYY}-{NNNN}` | `PR-2026-0001` |
| Quotation | `QUO-{YYYY}-{NNNN}` | `QUO-2026-0001` |
| Stock adjustment | `ADJ-{YYYY}-{NNNN}` | `ADJ-2026-0001` |
| Stock transfer | `TRF-{YYYY}-{NNNN}` | `TRF-2026-0001` |
| Stock count | `CNT-{YYYY}-{NNNN}` | `CNT-2026-0001` |
| Prescription | `RX-{YYYY}-{NNNN}` | `RX-2026-0001` |
| Customer | `CUS-{NNNN}` | `CUS-0001` |
| Supplier | `SUP-{NNNN}` | `SUP-0001` |
| Medicine SKU | `MED-{NNNN}` | `MED-0001` |
| Financial ledger | `TXN-{YYYY}-{NNNN}` | `TXN-2026-0001` |
| Customer ledger | `CTX-{YYYY}-{NNNN}` | `CTX-2026-0001` |

`TXN-` is the **financial** ledger only. The customer ledger uses `CTX-`.

Batch numbers (`BAT-…`) are manufacturer-assigned strings, unique per
(medicine, supplier), never globally.

### Idempotency

`idempotency_key VARCHAR(128)` appears on every mutation that accepts an
`Idempotency-Key` header, with a `UNIQUE` constraint scoped to the operation
type. A repeat submission returns the original result rather than creating a
second record.

---

## 2. Table inventory

**72 tables in 11 groups** — the 58 named in spec §4, plus 14 the features
require. Every table is listed here; §3 details each one. The additions are
marked ▲ and each is justified in its own section.

**Built:** **all 72.** The last pair — `bank_accounts` and
`appearance_settings` — arrived with migration
`0018_bank_and_appearance.py` in Phase 9 Wave 7. The live figures at head
`0018_bank_and_appearance` are
**74 tables · 998 columns · 174 foreign keys** — the two beyond this
contract's 72 are `audit_chain_state`, an internal table from migration
`0011`, and `alembic_version`, which is Alembic's own bookkeeping.

| # | Group | Table | Purpose | Key relationships |
|---|---|---|---|---|
| 1 | Config | `pharmacy_profile` | Single-row pharmacy identity, logo, contact | — |
| 2 | Config | `business_settings` | Single-row business identity, currency, timezone, invoice prefix | — |
| 3 | Config | `tax_rules` | Tax rates, types, inclusive/exclusive | — |
| 4 | Config | `payment_methods` | Tender types the pharmacy accepts | — |
| 5 | Config | `number_sequences` | Server-side business number allocator | — |
| 6 | Config | `locations` | Stock locations (single-location in v1) | — |
| 7 | Config | `bank_accounts` ▲ | The shop's own banking details, as printed on an invoice | — |
| 8 | Config | `appearance_settings` ▲ | Single-row colour palette override on the compiled design system | — |
| 9 | Access | `staff_members` | Staff accounts, profile, status | → `staff_roles` |
| 10 | Access | `roles` | Role definitions | → `role_permissions` |
| 11 | Access | `permissions` | The canonical permission catalogue | → `role_permissions` |
| 12 | Access | `staff_roles` | Staff-to-role assignment | `staff_members` ↔ `roles` |
| 13 | Access | `role_permissions` | Role-to-permission grant | `roles` ↔ `permissions` |
| 14 | Access | `staff_sessions` | Opaque server-side sessions | → `staff_members` |
| 15 | Access | `login_attempts` | Every login attempt, outcome, IP | → `staff_members` |
| 16 | Access | `staff_2fa` | TOTP enrolment secrets | → `staff_members` |
| 17 | Catalogue | `categories` | Medicine categories | — |
| 18 | Catalogue | `brands` | Product brands | — |
| 19 | Catalogue | `units` | Units of measure | — |
| 20 | Catalogue | `medicine_forms` | Dosage forms (Capsule, Tablet…) | — |
| 21 | Catalogue | `manufacturers` | Manufacturing companies | — |
| 22 | Catalogue | `medicines` | The medicine master record | → `categories`, `brands`, `units`, `medicine_forms`, `manufacturers` |
| 23 | Catalogue | `medicine_barcodes` | Multiple barcodes per medicine | → `medicines` |
| 24 | Catalogue | `medicine_unit_conversions` ▲ | Per-medicine unit conversion factors | → `medicines`, `units` |
| 25 | Purchasing | `suppliers` | Supplier master | — |
| 26 | Purchasing | `purchase_orders` | PO header | → `suppliers` |
| 27 | Purchasing | `purchase_order_items` | PO lines | → `purchase_orders`, `medicines` |
| 28 | Purchasing | `purchases` | Purchase invoice header | → `suppliers`, `purchase_orders` |
| 29 | Purchasing | `purchase_items` | Purchase lines | → `purchases`, `medicines` |
| 30 | Purchasing | `goods_receipts` | GRN header | → `purchase_orders`, `purchases`, `suppliers` |
| 31 | Purchasing | `goods_receipt_items` | GRN lines; **posting creates batches** | → `goods_receipts`, `medicines`, `medicine_batches` |
| 32 | Purchasing | `purchase_returns` | Purchase return header | → `purchases`, `suppliers` |
| 33 | Purchasing | `purchase_return_items` | Purchase return lines | → `purchase_returns`, `medicine_batches` |
| 34 | Stock | `medicine_batches` | Batch: numbers, dates, cost, price, MRP | → `medicines`, `manufacturers` |
| 35 | Stock | `stock_levels` | Current projection per (batch, location) | → `medicine_batches`, `locations` |
| 36 | Stock | `stock_movements` | Append-only ledger of every stock change | → `medicine_batches`, `locations` |
| 37 | Stock | `stock_adjustments` | Adjustment header | → `locations` |
| 38 | Stock | `stock_adjustment_items` ▲ | Adjustment lines | → `stock_adjustments`, `medicine_batches` |
| 39 | Stock | `stock_transfers` | Transfer header | → `locations` |
| 40 | Stock | `stock_transfer_items` ▲ | Transfer lines | → `stock_transfers`, `medicine_batches` |
| 41 | Stock | `stock_counts` | Physical count header | → `locations` |
| 42 | Stock | `stock_count_items` ▲ | Count lines | → `stock_counts`, `medicine_batches` |
| 43 | Customers | `customer_groups` | Discount groups | — |
| 44 | Customers | `customers` | Customer master | → `customer_groups` |
| 45 | Customers | `customer_transactions` | Append-only customer ledger | → `customers`, `sales` |
| 46 | Sales | `sales` | Sale header | → `customers`, `locations`, `staff_members` |
| 47 | Sales | `sale_items` | Sale lines with full snapshots | → `sales`, `medicines`, `medicine_batches` |
| 48 | Sales | `sale_payments` | Payment tenders | → `sales`, `payment_methods` |
| 49 | Sales | `sale_returns` | Sales return header | → `sales` |
| 50 | Sales | `sale_return_items` ▲ | Sales return lines | → `sale_returns`, `sale_items` |
| 51 | Sales | `quotations` | Quotation header | → `customers` |
| 52 | Sales | `quotation_items` ▲ | Quotation lines | → `quotations`, `medicines` |
| 53 | Prescriptions | `prescriptions` | Prescription record | → `customers`, `staff_members` |
| 54 | Prescriptions | `prescription_items` | Prescribed medicines | → `prescriptions`, `medicines` |
| 55 | Prescriptions | `dispensings` | Dispensing header, tied to a sale | → `prescriptions`, `sales` |
| 56 | Prescriptions | `dispensing_items` ▲ | Dispensed lines | → `dispensings`, `medicine_batches` |
| 57 | Finance | `cash_registers` | Register definitions | → `locations` |
| 58 | Finance | `cash_register_sessions` | Open/closed register session | → `cash_registers`, `staff_members` |
| 59 | Finance | `cash_movements` ▲ | Every cash in/out | → `cash_register_sessions` |
| 60 | Finance | `expenses` | Expense entries | — |
| 61 | Finance | `income_entries` ▲ | Other income entries | — |
| 62 | Finance | `financial_transactions` | Traceable register over source records | → polymorphic by `code` |
| 63 | Notifications | `notifications` | Generated notifications | — |
| 64 | Notifications | `notification_recipients` | Per-recipient delivery state | → `notifications`, `staff_members` |
| 65 | Devices & audit | `devices` | Registered POS terminals | — |
| 66 | Devices & audit | `sync_operations` | Server record of processed outbox operations | → `devices` |
| 67 | Devices & audit | `sync_cursors` | Per (device, resource) pull position | → `devices` |
| 68 | Devices & audit | `device_data_scopes` ▲ | What a device may pull | → `devices`, `staff_members` |
| 69 | Devices & audit | `audit_logs` | Append-only audit trail | → `staff_members` |
| 70 | Devices & audit | `security_events` | Auth/security event log | → `staff_members` |
| 71 | Prescriptions | `prescription_attachments` ▲ | Attachment metadata. Bytes live outside the web root | → `prescriptions` |
| 72 | Access | `staff_password_resets` ▲ | One-time password-reset tokens. A token is stored as a hash and expires | → `staff_members` |

### The fourteen additions to the spec's table list

Spec §4 lists 58 tables. The features require fourteen more. Each is listed with
its reason, so a reviewer can reject any of them.

| # | Table | Why the spec's 58 are not enough |
|---|---|---|
| ▲24 | `medicine_unit_conversions` | F-27 requires unit conversions **per medicine, never global**. With no table for them a conversion would have to live on `medicines` as a single column, which cannot express "this medicine sells in strips but is bought in boxes, by a factor of 10" |
| ▲38 | `stock_adjustment_items` | F-35 requires **batch-specific** adjustments with per-line `quantity_before`/`quantity_after`. Without a line table, one adjustment could only ever touch one batch |
| ▲40 | `stock_transfer_items` | F-36 requires batch-specific transfers with an in-transit bucket. The header alone cannot hold which batches moved |
| ▲42 | `stock_count_items` | F-37 requires per-batch counted vs expected quantities. The header alone cannot hold a count |
| ▲50 | `sale_return_items` | F-70 and ACC-7 require the refund to be computed **from the original lines**, and restock to be approved per item. Without a line table a return could only be whole-sale |
| ▲52 | `quotation_items` | DEC-14 makes a quotation a priced draft — a header with no lines cannot be priced |
| ▲56 | `dispensing_items` | F-51 and ACC-12 require per-line dispensed quantity, batch and price. The header alone cannot record what was dispensed |
| ▲59 | `cash_movements` | F-64 requires every cash sale to post a movement **inside the checkout transaction**. Without a movement table there is no drawer to reconcile |
| ▲61 | `income_entries` | F-67 requires other income as a source (`sales`, `services`, `refunds`, `other`), distinct from sales and expenses |
| ▲68 | `device_data_scopes` | F-105 and F-110 require pull to be **scoped by permissions** and clinical data never cached offline. That enforcement point needs a table |
| ▲71 | `prescription_attachments` | F-53 requires prescription files stored **outside the public web root** and served through an authorising endpoint with access logged. The file bytes are on disk; only the metadata is relational |
| ▲72 | `staff_password_resets` | The password reset is a **token**, not a flag on the staff row. A one-time token has to be stored with its hash, its expiry and its use, and it must be consumed — a boolean column on `staff_members` cannot say which reset a staff member used, or when |
| ▲7 | `bank_accounts` | The shop's banking details are printed on an **invoice**, and an invoice is paper that has already been handed to a customer. They cannot live as columns on `business_settings`, because a shop may hold **several** accounts — a current account and a savings account — and exactly one of them is the one an invoice prints. A delete must be a **soft** one, so the table needs `deleted_at` and the row must outlive the account. See DEC-39 |
| ▲8 | `appearance_settings` | The palette is an **override** on the design system's compiled-in colours, not a replacement for them, and it is a **map** of CSS custom properties to hex values rather than a column per colour — the token list is the design system's, and a field per colour would mean a contract change for every new colour it grows. It is a single row, seeded by the migration with an empty map |

### Not modelled as tables

These are real concepts in the domain but deliberately **not** tables:

| Concept | Where it lives | Why |
|---|---|---|
| Cart | Client only | Transient UI state; never a server entity until checkout |
| Held / parked sale | Client only (Redux + IndexedDB) | A held sale is not a sale until committed |
| Rounding rule | `business_settings.rounding_rule` | One configured rule, applied once |
| Tax type per line | `sale_items.tax_rate_snapshot` + `tax_rule_id` | The snapshot is authoritative; the rule may change later |
| Sale `payment_status` | Derived | Computed from `SUM(sale_payments.amount)` — never edited |
| Customer `current_balance` | Derived | Computed from `customer_transactions` — never edited |
| Batch expiry status | Computed | Derived from `expiry_date` — never stored |
| Document attachments | Filesystem + `prescription_attachments` | File bytes live outside the web root; only metadata in PostgreSQL |
| Prescription attachments | `prescription_attachments` (§3.11.7) | File bytes live outside the web root; only metadata in PostgreSQL |

---

## 3. Table detail

Each table gets a **columns** table with the column name, type, constraints and
purpose, followed by **relationships**, **indexes** and **notes** where the
table needs them.

Attribute legend used throughout:

| Attribute | Meaning |
|---|---|
| `PK` | Primary key |
| `FK` | Foreign key |
| `UQ` | Unique |
| `NN` | Not null |
| `IDX` | Indexed |
| `AUD` | Append-only |
| `IMM` | Immutable once posted |
| `REQ` | Required by the domain, validated server-side |

---

### 3.1 Config

Configuration that the pharmacy owns and an administrator edits. Small tables,
read on nearly every request, never hard-deleted.

#### 3.1.1 `pharmacy_profile`

Single-row table holding the identity that appears on receipts and invoices.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `pharmacy_name` | `VARCHAR(200)` | NN, REQ | Legal or trading name printed on the receipt |
| `trade_name` | `VARCHAR(200)` | NULL | Alternative display name, if any |
| `address_line1` | `VARCHAR(200)` | NULL | Street address |
| `address_line2` | `VARCHAR(200)` | NULL | Second address line |
| `area` | `VARCHAR(120)` | NULL | Area or neighbourhood |
| `city` | `VARCHAR(120)` | NULL | City |
| `postal_code` | `VARCHAR(20)` | NULL | Postal code |
| `country_code` | `CHAR(2)` | NN, DEFAULT `'BD'` | ISO country code |
| `phone` | `VARCHAR(30)` | NULL | Primary contact number |
| `email` | `VARCHAR(255)` | NULL | Contact email |
| `license_number` | `VARCHAR(100)` | NULL | Pharmacy licence number |
| `logo_url` | `VARCHAR(500)` | NULL | Logo path served outside the public root |
| `owner_name` | `VARCHAR(200)` | NULL | Proprietor name for the receipt footer |
| `owner_signature_url` | `VARCHAR(500)` | NULL | Pharmacist signature image path |
| `nid_number` | `VARCHAR(50)` | NULL | Owner identity number — never exposed in list responses |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (pharmacy_name)` — only one profile row is permitted.
**Notes:** Exactly one row, seeded by the migration. `nid_number` is PII and is
excluded from every default response schema.

#### 3.1.2 `business_settings`

Single-row table for business identity, currency, timezone and invoice format.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `business_name` | `VARCHAR(200)` | NN | Registered business name |
| `business_type` | `VARCHAR(60)` | NULL | e.g. `pharmacy`, `drug_store` |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | ISO currency. Only `BDT` in v1 |
| `currency_symbol` | `VARCHAR(10)` | NN, DEFAULT `'৳'` | Display symbol |
| `timezone` | `VARCHAR(64)` | NN, DEFAULT `'Asia/Dhaka'` | Business timezone. All `DATE` values use it |
| `locale` | `VARCHAR(10)` | NN, DEFAULT `'en'` | Default UI locale |
| `invoice_prefix` | `VARCHAR(10)` | NN, DEFAULT `'PH'` | Sale invoice prefix, e.g. `PH2601-0001` |
| `invoice_number_format` | `VARCHAR(40)` | NN, DEFAULT `'{PREFIX}{YYMM}-{NNNN}'` | Pattern for sale numbers |
| `fiscal_year_start_month` | `SMALLINT` | NN, DEFAULT `1` | Month that opens the financial year |
| `rounding_rule` | `VARCHAR(20)` | NN, DEFAULT `'nearest_0.01'` | Applied **once**, after invoice discount |
| `rounding_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Difference created by rounding, recorded per sale |
| `default_credit_limit` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Fallback per-customer credit ceiling |
| `allow_negative_stock` | `BOOLEAN` | NN, DEFAULT `false` | Stays `false`. DEC-1 chose bounded allowance, which prevents overselling without ever permitting negative stock |
| `receipt_footer` | `TEXT` | NULL | Free-text footer line on receipts |
| `receipt_terms` | `TEXT` | NULL | Return / exchange terms printed on receipts |
| `low_stock_alert_enabled` | `BOOLEAN` | NN, DEFAULT `true` | Drives the low-stock worker |
| `expiry_alert_days` | `INTEGER` | NN, DEFAULT `90` | Near-expiry window for notifications |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (business_name)`.
**Notes:** `allow_negative_stock` exists so the *decision* is recorded, but the
database-level `CHECK (quantity_on_hand >= 0)` still fires. Flipping it to
`true` requires an authorised policy and a migration, not a settings edit.

#### 3.1.3 `tax_rules`

Tax configuration resolved at pricing time. Resolved **server-side only**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ, IDX | Short tax code, e.g. `VAT`, `EXEMPT` |
| `name` | `VARCHAR(120)` | NN | Display name for settings screens |
| `rate` | `NUMERIC(7,4)` | NN, REQ | Tax rate as a ratio. `0.1500` = 15% |
| `tax_type` | `VARCHAR(20)` | NN, DEFAULT `'sales'` | `sales` \| `exempt` \| `purchase` |
| `tax_included_in_price` | `BOOLEAN` | NN, DEFAULT `false` | `true` when the shelf price already contains the tax |
| `applies_to_medicine_category_id` | `UUID` | NULL, FK → `categories.id` | Optional category scope |
| `is_default` | `BOOLEAN` | NN, DEFAULT `false` | Default rate when no other rule matches |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `effective_from` | `DATE` | NULL | Start of validity |
| `effective_to` | `DATE` | NULL | End of validity. NULL = open-ended |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Author of the rule |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (rate >= 0 AND rate <= 1)`; `CHECK (tax_type IN ('sales','exempt','purchase'))`;
`CHECK (effective_to IS NULL OR effective_to >= effective_from)`.
**Indexes:** `IDX (is_active, tax_type)`; partial `UQ (code) WHERE is_active`.
**Notes:** Tax resolves from this table server-side; the POS's old hardcoded
`TAX_RATE = 0.1` is gone. The default rate must be confirmed with the pilot
pharmacy (DEC-7) — the seed must not assume 10%. The table is **read and
written** through `/api/v1/tax-rules` (see `docs/api-contracts.md` §12.2): a
rule is **deactivated**, never deleted, and its `code` is immutable.

#### 3.1.4 `payment_methods`

The tenders the pharmacy accepts. A method used on a posted sale is never
deleted, only deactivated.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | `cash`, `card`, `mobile_banking`, `bank_transfer`, `store_credit` |
| `name` | `VARCHAR(80)` | NN | Display name |
| `is_cash` | `BOOLEAN` | NN, DEFAULT `false` | Cash methods post a `cash_movement` |
| `is_credit` | `BOOLEAN` | NN, DEFAULT `false` | Store-credit tender, bounded by customer balance |
| `requires_reference` | `BOOLEAN` | NN, DEFAULT `false` | Reference number mandatory (card auth code, MFS txn ID) |
| `is_online` | `BOOLEAN` | NN, DEFAULT `false` | Whether the tender settles electronically |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order in the payment stage |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (NOT (is_cash AND is_credit))` — a tender is either cash or credit, never both.
**Indexes:** `UQ (code)`.
**Notes:** `"Online"` and `"Mixed"` appear in existing frontend transaction data
but are **not** configured methods. `"Mixed"` is a *derived display value* for a
sale with more than one tender — it has no row here and must not be seeded.

#### 3.1.5 `number_sequences`

Server-side allocator for every business number. Allocated inside the
transaction that creates the document.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `sequence_key` | `VARCHAR(60)` | NN, UQ, IDX | Sequence name, e.g. `sale`, `purchase`, `prescription` |
| `prefix` | `VARCHAR(20)` | NN | Literal prefix, e.g. `PUR-` |
| `period_format` | `VARCHAR(20)` | NN | `year` (`{YYYY}`) or `yearmonth` (`{YYMM}`) |
| `current_value` | `BIGINT` | NN, DEFAULT `0` | Last number issued in the current period |
| `period_key` | `VARCHAR(10)` | NN, DEFAULT `''` | Current period, e.g. `2026` or `2601`. Reset to `''` to start a new period |
| `next_value` | `BIGINT` | NN, DEFAULT `1` | Next number to issue |
| `padding_width` | `SMALLINT` | NN, DEFAULT `4` | Zero-padding width for `{NNNN}` |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Whether the sequence issues numbers |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (next_value > 0)`; `CHECK (padding_width BETWEEN 1 AND 12)`.
**Indexes:** `UQ (sequence_key)`.
**Notes:** Allocation uses `SELECT ... FOR UPDATE` on the row. Two terminals
never mint the same invoice number. The offline client never mints a number at
all — it receives one after sync.

#### 3.1.6 `locations`

Stock locations. The schema supports many; the UI ships single-location
(DEC-11).

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(20)` | NN, UQ | Short code, e.g. `MAIN` |
| `name` | `VARCHAR(120)` | NN | Location name |
| `type` | `VARCHAR(20)` | NN, DEFAULT `'store'` | `store` \| `warehouse` |
| `address` | `TEXT` | NULL | Physical address |
| `is_default` | `BOOLEAN` | NN, DEFAULT `false` | The location the POS uses by default |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (code)`; partial `UQ (is_default) WHERE is_default`.
**Notes:** One location is seeded as the default. `stock_levels` is unique per
`(batch_id, location_id)`, so adding a second location later requires a stock
distribution, not just a new row.

#### 3.1.7 `bank_accounts` ▲

The shop's own banking details — the account customers pay into, and the
account printed on an invoice. A shop may hold several; exactly **one** of
them is **the** account an invoice prints.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `bank_name` | `VARCHAR(120)` | NN, REQ | The bank's name |
| `account_name` | `VARCHAR(200)` | NN, REQ | The name the account is held in |
| `account_number` | `VARCHAR(64)` | NN, REQ | The account number. **A string** — it may carry leading zeros |
| `routing_number` | `VARCHAR(32)` | NULL | The Bangladesh routing identifier. Optional: a shop may be paid into a wallet |
| `branch` | `VARCHAR(120)` | NULL | The branch the account is held at |
| `is_default` | `BOOLEAN` | NN, DEFAULT `false` | The account an invoice prints |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `deleted_at` | `TIMESTAMPTZ` | NULL | When the account was retired. **The row survives** |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** partial `UQ (is_default) WHERE is_default AND is_active AND
deleted_at IS NULL`; `(is_active, deleted_at)`.
**Notes:** The table starts **empty** and the service never seeds a row — the
shop's banking details are the owner's to type in, and a seeded account
number would put a stranger's bank details on a pharmacy's invoice. The
partial unique index makes the same promise the service does: one default at
a time, among the accounts that are still live, and a retired or deactivated
account releases the default. **A delete is a soft delete**, because the bank
details appear on an invoice and an invoice is paper that has already been
handed to a customer (DEC-39).

#### 3.1.8 `appearance_settings` ▲

Single-row table holding the shop's colour palette **override**. The design
system's colours are compiled into `frontend/src/app/globals.css` and stay
there — the build must not depend on a database to be legible. What this row
holds is what the shop has **changed**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `palette` | `JSONB` | NN, DEFAULT `'{}'` | The override: CSS custom property name → hex colour |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (id)` — the table is a singleton.
**Notes:** The row is **seeded by the migration** with an empty palette, which
is the state every shop starts in: the shop uses the application's own
colours. The palette is a **map**, not a column per colour, because the token
list is the design system's and a field per colour would mean a contract
change for every new colour the design system grows. The token set is closed
and a value must be a hex colour — both are refused at the edge rather than
stored, because a custom property set to a non-colour renders nothing at all
and the screen falls back to whatever the browser decides.

---

### 3.2 Access

Authentication, sessions and the role/permission model. Every protected
endpoint resolves permissions from this group server-side.

#### 3.2.1 `staff_members`

Staff accounts. A disabled member keeps their history but cannot authenticate.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `staff_code` | `VARCHAR(20)` | NN, UQ, IDX | Human-readable staff number |
| `full_name` | `VARCHAR(200)` | NN | Display name on receipts and audit |
| `email` | `VARCHAR(255)` | NN, UQ, IDX | Login identifier |
| `username` | `VARCHAR(80)` | NULL, UQ | Alternate login identifier if configured |
| `phone` | `VARCHAR(30)` | NULL | Contact number |
| `password_hash` | `VARCHAR(255)` | NN | Argon2id hash. Never returned by any endpoint |
| `password_changed_at` | `TIMESTAMPTZ` | NULL | Last change. Used to revoke sessions |
| `must_change_password` | `BOOLEAN` | NN, DEFAULT `false` | Forces a reset at next login |
| `language` | `VARCHAR(10)` | NN, DEFAULT `'en'` | `en` \| `bn`. Follows the member to another device |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'active'` | `active` \| `inactive` \| `disabled` |
| `is_owner` | `BOOLEAN` | NN, DEFAULT `false` | The bootstrap owner. Cannot be demoted away entirely |
| `two_factor_enabled` | `BOOLEAN` | NN, DEFAULT `false` | Mirrors `staff_2fa` for cheap reads |
| `notification_preferences` | `JSONB` | NN, DEFAULT `'{}'` | Per-member notification toggles (F-88) |
| `last_login_at` | `TIMESTAMPTZ` | NULL | Last successful login |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Who created the account |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete. NULL for a live account |

**Constraints:** `CHECK (status IN ('active','inactive','disabled'))`; `CHECK (language IN ('en','bn'))`.
**Indexes:** `UQ (email) WHERE deleted_at IS NULL`; `UQ (username) WHERE deleted_at IS NULL AND username IS NOT NULL`; `IDX (status)`.
**Notes:** `password_hash` never leaves the server. The bootstrap owner account
is created through a runtime bootstrap flow — **no hardcoded password in source
control** (F-84).

#### 3.2.2 `roles`

Role definitions. Five roles ship: `administrator`, `pharmacist`, `cashier`,
`inventory-clerk`, `manager`.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `role_key` | `VARCHAR(50)` | NN, UQ, IDX | Kebab-case key, e.g. `inventory-clerk` |
| `name` | `VARCHAR(120)` | NN | Display name |
| `description` | `TEXT` | NULL | What the role is for |
| `is_system` | `BOOLEAN` | NN, DEFAULT `false` | System roles cannot be deleted |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (role_key)`.
**Notes:** `role_key` is the kebab-case id the server sends and the frontend
sends back. The
**display label is a message-catalogue string, not a database value** — the
label changes with the UI language, the key does not.

#### 3.2.3 `permissions`

The canonical permission catalogue. Seeded from
`backend/app/core/permissions.py`.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `permission_key` | `VARCHAR(80)` | NN, UQ, IDX | e.g. `sales.discount.apply` |
| `group_key` | `VARCHAR(50)` | NN, IDX | Group, e.g. `sales`, `prescriptions` |
| `label` | `VARCHAR(120)` | NN | English label for the settings screen |
| `description` | `TEXT` | NULL | What the permission allows |
| `is_sensitive` | `BOOLEAN` | NN, DEFAULT `false` | Sensitive permissions are audited on grant and revoke |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Indexes:** `UQ (permission_key)`; `IDX (group_key)`.
**Notes:** The catalogue is **70 permissions in 15 groups** after the corrections
in spec §6, the Phase 5 sync permissions, the Phase 8 audit-integrity,
device-revocation and session-binding permissions and Wave 6's
`notifications.view`: inventory 9, sales 10,
purchases 5, customers 5, finance 5, reports 7, settings 6, prescriptions 6,
sync 4, dashboard 1, stock 4, devices 3, audit_logs 2, notifications 2 and
help 1 — 70 in all. The authoritative count is whatever the catalogue
file contains at seed time; **the Administrator role must be seeded with every
permission in this table** — it is, all 70 of them. A typo in
`permission_key` creates a silently unreachable permission, so the seed
validates every key against the catalogue file and fails the migration on a
mismatch.

**The four sync permissions.** `sync.push`, `sync.pull`, `sync.view_conflicts`
and `sync.resolve_conflicts`. Reading a conflict and resolving one are
separate rights, because resolving may discard an operation the server has
already seen.

#### 3.2.4 `staff_roles`

Join table assigning roles to staff members.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `staff_member_id` | `UUID` | NN, FK → `staff_members.id` | The staff member |
| `role_id` | `UUID` | NN, FK → `roles.id` | The role |
| `assigned_by` | `UUID` | NULL, FK → `staff_members.id` | Who granted it |
| `assigned_at` | `TIMESTAMPTZ` | NN | Grant time |

**Indexes:** `UQ (staff_member_id, role_id)`; `IDX (role_id)`.
**Notes:** Changing a role revokes the member's sessions (F-03).

#### 3.2.5 `role_permissions`

Join table granting permissions to roles.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `role_id` | `UUID` | NN, FK → `roles.id` | The role |
| `permission_id` | `UUID` | NN, FK → `permissions.id` | The permission |
| `granted_by` | `UUID` | NULL, FK → `staff_members.id` | Who granted it |
| `granted_at` | `TIMESTAMPTZ` | NN | Grant time |

**Indexes:** `UQ (role_id, permission_id)`; `IDX (permission_id)`.
**Notes:** A toggle takes effect on the **next request**, not after re-login
(F-83). Every grant and revoke writes an `audit_logs` row.

#### 3.2.6 `staff_sessions`

Opaque server-side sessions. The stored value is a **hash**, never the raw
token.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `staff_member_id` | `UUID` | NN, FK → `staff_members.id` | Session owner |
| `token_hash` | `VARCHAR(128)` | NN, UQ, IDX | SHA-256 hash of the session token |
| `issued_at` | `TIMESTAMPTZ` | NN | Issue time |
| `last_seen_at` | `TIMESTAMPTZ` | NN | Last activity. Drives the inactivity timeout |
| `expires_at` | `TIMESTAMPTZ` | NN | Absolute expiry |
| `rotated_from_id` | `UUID` | NULL, FK → `staff_sessions.id` | Previous session, for rotation lineage |
| `ip_address` | `INET` | NULL | Client IP. Personal data |
| `user_agent` | `TEXT` | NULL | Client user agent. Personal data |
| `device_id` | `UUID` | NULL, FK → `devices.id` | The registered terminal, if any |
| `revoked_at` | `TIMESTAMPTZ` | NULL | Revocation time. NULL = live session |
| `revoked_reason` | `VARCHAR(80)` | NULL | `logout`, `role_change`, `password_change`, `disabled`, `admin_revoked` |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (expires_at > issued_at)`.
**Indexes:** `UQ (token_hash)`; `IDX (staff_member_id)`; `IDX (expires_at)` for the cleanup worker.
**Notes:** The session id **rotates on login and on privilege change**. Inactivity
timeout default 30 minutes (server-side, not a cookie lifetime). Logout deletes
the row — clearing a cookie is not logout.

#### 3.2.7 `login_attempts`

Every login attempt, successful or not. Feeds rate limiting and the security
log.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `staff_member_id` | `UUID` | NULL, FK → `staff_members.id` | NULL for an unknown identifier |
| `identifier` | `VARCHAR(255)` | NN | The email or username that was submitted |
| `outcome` | `VARCHAR(20)` | NN | `success` \| `invalid_credentials` \| `locked` \| `unknown_user` \| `two_factor_required` \| `inactive` |
| `ip_address` | `INET` | NULL | Client IP |
| `user_agent` | `TEXT` | NULL | Client user agent |
| `device_id` | `UUID` | NULL, FK → `devices.id` | Terminal |
| `attempted_at` | `TIMESTAMPTZ` | NN | Attempt time |

**Constraints:** `CHECK (outcome IN ('success','invalid_credentials','locked','unknown_user','two_factor_required','inactive'))`.
**Indexes:** `IDX (identifier, attempted_at DESC)`; `IDX (ip_address, attempted_at DESC)`.
**Notes:** The response for a wrong password and an unknown user is **identical**
— the distinction here is for the owner, not the attacker. Rate limit 5
attempts by default; backoff, never a permanent lockout that locks the owner
out of a local install.

#### 3.2.8 `staff_2fa`

TOTP enrolment. The secret is stored encrypted at rest.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `staff_member_id` | `UUID` | NN, FK → `staff_members.id` | Enrolment owner |
| `secret_encrypted` | `TEXT` | NN | Encrypted TOTP secret |
| `algorithm` | `VARCHAR(20)` | NN, DEFAULT `'SHA1'` | TOTP algorithm |
| `digits` | `SMALLINT` | NN, DEFAULT `6` | Code length |
| `period_seconds` | `SMALLINT` | NN, DEFAULT `30` | Time step |
| `is_enabled` | `BOOLEAN` | NN, DEFAULT `false` | Activated after a successful verify |
| `recovery_codes_hash` | `TEXT` | NULL | Hashed single-use recovery codes |
| `confirmed_at` | `TIMESTAMPTZ` | NULL | When enrolment was verified |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (staff_member_id)`.
**Notes:** 2FA is **disabled by default** and toggled per member from settings
(F-06). `secret_encrypted` never appears in a response schema.

---

### 3.3 Catalogue

The medicine master and its reference data. These are the lookup tables the
POS search touches on every keystroke.

#### 3.3.1 `categories`

Medicine categories. The frontend currently lists 6 of the 10 seeded
categories in its dropdown — the API must serve all of them.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short code, e.g. `ANALGESIC` |
| `name` | `VARCHAR(120)` | NN, IDX | Display name |
| `parent_id` | `UUID` | NULL, FK → `categories.id` | Optional parent for a hierarchy |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `description` | `TEXT` | NULL | Notes |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (code)`; `IDX (name)`; `IDX (parent_id)`.
**Notes:** 10 categories are seeded. Rows are soft-deleted, never dropped —
historical sale lines snapshot the category name.

#### 3.3.2 `brands`

Product brands.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short brand code |
| `name` | `VARCHAR(120)` | NN, IDX | Display name |
| `country` | `VARCHAR(80)` | NULL | Brand origin country |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (code)`; `IDX (name)`.
**Notes:** 6 brands are seeded. The POS search matches on brand name, so the
name is indexed.

#### 3.3.3 `units`

Units of measure.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short unit code, e.g. `PCS`, `BOX` |
| `name` | `VARCHAR(80)` | NN | Display name, e.g. `Piece` |
| `base_unit` | `BOOLEAN` | NN, DEFAULT `false` | Whether this is the countable base unit |
| `is_packaging` | `BOOLEAN` | NN, DEFAULT `false` | Packaging unit, e.g. `Box`, `Strip` |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (code)`; `IDX (name)`.
**Notes:** 8 units are seeded. Conversions are **per medicine**, never global —
see `medicine_unit_conversions`.

#### 3.3.4 `medicine_forms`

Dosage forms — Tablet, Capsule, Syrup, Injection, Ointment.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short form code, e.g. `TAB` |
| `name` | `VARCHAR(80)` | NN | Display name |
| `is_unit_dispensed` | `BOOLEAN` | NN, DEFAULT `true` | Whether the form is dispensed as countable units |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (code)`; `IDX (name)`.
**Notes:** **This table exists to break the naming collision.** `generic_name`
(INN, "Amoxicillin") and `form_id` (dosage form, "Capsule") are different
things and must not share a field name. The POS currently binds `generic` to
the dosage form; the inventory page binds it to the INN name (F-29).

#### 3.3.5 `manufacturers`

Manufacturing companies.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short manufacturer code |
| `name` | `VARCHAR(200)` | NN, IDX | Display name |
| `country` | `VARCHAR(80)` | NULL | Country of manufacture |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (code)`; `IDX (name)`.
**Notes:** A batch references its manufacturer — the same medicine may be
supplied by different manufacturers with different batch numbers.

#### 3.3.6 `medicines`

The medicine master record. The centre of the catalogue.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `medicine_code` | `VARCHAR(30)` | NN, UQ, IDX | SKU, e.g. `MED-0001`. Server-minted |
| `name` | `VARCHAR(250)` | NN, IDX | Brand/trade name as printed on the pack |
| `generic_name` | `VARCHAR(250)` | NULL, IDX | **The INN name** — "Amoxicillin". Never the dosage form |
| `strength` | `VARCHAR(60)` | NULL | e.g. `500mg`, `5mg/ml` |
| `form_id` | `UUID` | NULL, FK → `medicine_forms.id` | **The dosage form** — "Capsule". Never the INN name |
| `brand_id` | `UUID` | NULL, FK → `brands.id` | Brand |
| `category_id` | `UUID` | NULL, FK → `categories.id` | Category |
| `manufacturer_id` | `UUID` | NULL, FK → `manufacturers.id` | Default manufacturer |
| `base_unit_id` | `UUID` | NN, FK → `units.id` | The countable base unit |
| `sale_unit_id` | `UUID` | NN, FK → `units.id` | The unit sold at the counter |
| `pack_size` | `NUMERIC(14,3)` | NN, DEFAULT `1` | How many base units per sale unit |
| `requires_prescription` | `BOOLEAN` | NN, DEFAULT `false` | Gate: cannot be sold without an attached prescription |
| `is_controlled` | `BOOLEAN` | NN, DEFAULT `false` | Controlled substance flag |
| `is_narcotic` | `BOOLEAN` | NN, DEFAULT `false` | Narcotic flag |
| `reorder_level` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Threshold for the low-stock alert |
| `default_purchase_price` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Fallback unit cost when a batch has none |
| `default_selling_price` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Fallback unit price when a batch has none |
| `default_mrp` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Maximum retail price |
| `tax_rule_id` | `UUID` | NULL, FK → `tax_rules.id` | Default tax rule for this medicine |
| `search_text` | `TSVECTOR` | NULL, GIN | Generated search vector for name, generic, SKU, brand |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Constraints:** `CHECK (pack_size > 0)`; `CHECK (default_purchase_price >= 0)`;
`CHECK (default_selling_price >= 0)`; `CHECK (reorder_level >= 0)`.
**Indexes:** `UQ (medicine_code) WHERE deleted_at IS NULL`; `IDX (name)`; `IDX (generic_name)`;
`IDX (category_id)`; `IDX (brand_id)`; `IDX (is_active)`; `GIN (search_text)`.
**Notes:** The POS search must match **name, generic name, SKU, barcode, brand
and category** (F-10). Today it matches three fields and not the barcode, while
the UI tells the cashier *"A USB barcode scanner sends the code straight into
this field."* The trigram/GIN index covers the text side; the barcode side is
an exact unique lookup on `medicine_barcodes`.

#### 3.3.7 `medicine_barcodes`

Multiple barcodes per medicine. A barcode is **unique server-wide**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `barcode` | `VARCHAR(100)` | NN, UQ, IDX | The barcode value. Unique across all medicines |
| `barcode_type` | `VARCHAR(20)` | NN, DEFAULT `'ean13'` | `ean13` \| `ean8` \| `upc_a` \| `code128` \| `qr` |
| `is_primary` | `BOOLEAN` | NN, DEFAULT `false` | The barcode printed on the pack |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (barcode) WHERE deleted_at IS NULL`; `IDX (medicine_id)`.
**Notes:** The frontend's barcode SVG is **decorative** — FNV-1a + LCG bars
that cannot be scanned (F-39). The server stores the real value; the UI must
render the stored value or generate a genuinely scannable code.

#### 3.3.8 `medicine_unit_conversions`

Conversion factors between units, **per medicine**. Never a global table.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `from_unit_id` | `UUID` | NN, FK → `units.id` | The unit being converted from |
| `to_unit_id` | `UUID` | NN, FK → `units.id` | The unit being converted to |
| `factor` | `NUMERIC(14,3)` | NN | How many `to_unit` per one `from_unit` |
| `is_purchase_unit` | `BOOLEAN` | NN, DEFAULT `false` | The unit suppliers sell in |
| `is_sale_unit` | `BOOLEAN` | NN, DEFAULT `false` | The unit the counter sells in |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (factor > 0)`; `CHECK (from_unit_id <> to_unit_id)`.
**Indexes:** `UQ (medicine_id, from_unit_id, to_unit_id)`; `IDX (medicine_id)`.
**Notes:** Cart validation rejects a line whose unit has no defined conversion
for that medicine (spec §5.8).

---

### 3.4 Purchasing

Suppliers, purchase orders, purchases, goods receipts and purchase returns.
Goods receipt posting is what **creates the batches**.

#### 3.4.1 `suppliers`

Supplier master.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `supplier_code` | `VARCHAR(30)` | NN, UQ, IDX | `SUP-{NNNN}`. Server-minted |
| `name` | `VARCHAR(200)` | NN, IDX | Trading name |
| `legal_name` | `VARCHAR(200)` | NULL | Registered name |
| `contact_person` | `VARCHAR(200)` | NULL | Named contact |
| `phone` | `VARCHAR(30)` | NULL | Contact number |
| `email` | `VARCHAR(255)` | NULL | Contact email |
| `address` | `TEXT` | NULL | Address |
| `license_number` | `VARCHAR(100)` | NULL | Trade licence |
| `payment_terms_days` | `INTEGER` | NN, DEFAULT `0` | Net payment days |
| `credit_limit` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Maximum outstanding payable |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Indexes:** `UQ (supplier_code) WHERE deleted_at IS NULL`; `IDX (name)`.
**Notes:** Batch numbers are unique per **(medicine, supplier)** — a supplier
reference therefore lives on the batch, not here.

#### 3.4.2 `purchase_orders`

PO header. Lifecycle `draft` → `pending_approval` → `approved` → `in_transit`
→ `received` → `cancelled`.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `po_number` | `VARCHAR(30)` | NN, UQ, IDX | `PO-{YYYY}-{NNNN}`. Server-minted |
| `supplier_id` | `UUID` | NN, FK → `suppliers.id` | The supplier |
| `location_id` | `UUID` | NN, FK → `locations.id` | Delivery location |
| `status` | `VARCHAR(30)` | NN, DEFAULT `'draft'`, IDX | The lifecycle state |
| `order_date` | `DATE` | NN | Business date of the order |
| `expected_delivery_date` | `DATE` | NULL | Expected arrival |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of line subtotals |
| `tax_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax amount |
| `total_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Grand total |
| `notes` | `TEXT` | NULL | Free-text notes |
| `approved_by` | `UUID` | NULL, FK → `staff_members.id` | Approver |
| `approved_at` | `TIMESTAMPTZ` | NULL | Approval time |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('draft','pending_approval','approved','in_transit','received','cancelled'))`.
**Indexes:** `UQ (po_number)`; `IDX (supplier_id)`; `IDX (status)`; `IDX (created_at DESC)`.
**Notes:** Only an **approved** PO may be received against (F-41). Approval is
permission-gated on `purchases.approveOrders` and writes an audit row.

#### 3.4.3 `purchase_order_items`

PO lines. Editable while the PO is a draft.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `purchase_order_id` | `UUID` | NN, FK → `purchase_orders.id` | Parent PO |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine ordered |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity ordered |
| `unit_id` | `UUID` | NN, FK → `units.id` | Purchase unit |
| `unit_cost` | `NUMERIC(14,2)` | NN | Cost per unit |
| `discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Line discount rate |
| `tax_rate` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Tax rate applied |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax amount |
| `line_total` | `NUMERIC(14,2)` | NN | `quantity × unit_cost` after discount, plus tax |
| `received_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity already received against this line |
| `notes` | `TEXT` | NULL | Line notes |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_cost >= 0)`;
`CHECK (received_quantity >= 0 AND received_quantity <= quantity)`.
**Indexes:** `IDX (purchase_order_id)`; `IDX (medicine_id)`.
**Notes:** The PO modal currently has **no line-item grid at all**, which makes
the Amount column and the GRN comparison unimplementable (F-42).

#### 3.4.4 `purchases`

Purchase invoice header. Payment status and goods-receipt status are
**independent axes**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `purchase_number` | `VARCHAR(30)` | NN, UQ, IDX | `PUR-{YYYY}-{NNNN}`. Server-minted |
| `supplier_id` | `UUID` | NN, FK → `suppliers.id` | The supplier |
| `purchase_order_id` | `UUID` | NULL, FK → `purchase_orders.id` | The PO this purchase settles |
| `location_id` | `UUID` | NN, FK → `locations.id` | Receiving location |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'draft'`, IDX | `draft` \| `posted` \| `partially_paid` \| `paid` \| `cancelled` |
| `payment_status` | `VARCHAR(20)` | NN, DEFAULT `'unpaid'`, IDX | `unpaid` \| `partial` \| `paid` \| `refunded` — **derived** from payments |
| `goods_receipt_status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `partial` \| `received` — **derived** from GRNs |
| `invoice_number` | `VARCHAR(60)` | NULL, IDX | The supplier's own invoice number |
| `invoice_date` | `DATE` | NULL | The supplier's invoice date |
| `purchase_date` | `DATE` | NN | Business date of the purchase |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of line subtotals |
| `discount_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Invoice-level discount |
| `tax_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax amount |
| `rounding_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Rounding difference |
| `total_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Grand total |
| `paid_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Amount paid so far |
| `balance_due` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Outstanding payable |
| `notes` | `TEXT` | NULL | Notes |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `posted_at` | `TIMESTAMPTZ` | NULL | When the purchase was posted |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('draft','posted','partially_paid','paid','cancelled'))`;
`CHECK (payment_status IN ('unpaid','partial','paid','refunded'))`;
`CHECK (goods_receipt_status IN ('pending','partial','received'))`;
`CHECK (total_amount >= 0)`; `CHECK (balance_due >= 0)`.
**Indexes:** `UQ (purchase_number)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`;
`IDX (supplier_id)`; `IDX (status)`;
`IDX (payment_status)`; `IDX (created_at DESC)`.
**Notes:** **"Partial payment with Received goods is a valid combination"** — the
two status axes are separate columns precisely so this state is representable
(F-45). The GRN table's `"PO #"` column currently holds `PUR-` values; the
label is a frontend bug, and the schema keeps `purchase_order_id` and
`purchase_number` distinct so the mistake cannot be made in the data.

#### 3.4.5 `purchase_items`

Purchase lines.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `purchase_id` | `UUID` | NN, FK → `purchases.id` | Parent purchase |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_number` | `VARCHAR(80)` | NULL | The batch the supplier shipped |
| `expiry_date` | `DATE` | NULL | The expiry the supplier declared |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity purchased |
| `received_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity actually received |
| `unit_id` | `UUID` | NN, FK → `units.id` | Purchase unit |
| `unit_cost` | `NUMERIC(14,2)` | NN | Cost per unit |
| `selling_price` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Price to list the batch at |
| `mrp` | `NUMERIC(14,2)` | NN, DEFAULT `0` | MRP to record on the batch |
| `discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Line discount rate |
| `discount_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Line discount amount |
| `tax_rate` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Tax rate applied |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax amount |
| `line_total` | `NUMERIC(14,2)` | NN | Line total |
| `medicine_name_snapshot` | `VARCHAR(250)` | NN | Name as it appeared at purchase time |
| `notes` | `TEXT` | NULL | Line notes |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_cost >= 0)`.
**Indexes:** `IDX (purchase_id)`; `IDX (medicine_id)`.
**Notes:** `medicine_name_snapshot` keeps the printed purchase record readable
after the medicine is renamed.

#### 3.4.6 `goods_receipts`

GRN header. Posting a GRN **creates the `medicine_batches` rows**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `grn_number` | `VARCHAR(30)` | NN, UQ, IDX | `GRN-{YYYY}-{NNNN}`. Server-minted |
| `purchase_order_id` | `UUID` | NULL, FK → `purchase_orders.id` | The PO received against |
| `purchase_id` | `UUID` | NULL, FK → `purchases.id` | The purchase invoice |
| `supplier_id` | `UUID` | NN, FK → `suppliers.id` | The supplier |
| `location_id` | `UUID` | NN, FK → `locations.id` | Receiving location |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'draft'`, IDX | `draft` \| `posted` \| `cancelled` |
| `receipt_date` | `DATE` | NN | Business date of receipt |
| `supplier_delivery_note_number` | `VARCHAR(60)` | NULL | The supplier's delivery note reference |
| `total_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Sum of received quantities |
| `total_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of received value |
| `notes` | `TEXT` | NULL | Notes |
| `posted_at` | `TIMESTAMPTZ` | NULL | When the GRN was posted |
| `posted_by` | `UUID` | NULL, FK → `staff_members.id` | Who posted it |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('draft','posted','cancelled'))`.
**Indexes:** `UQ (grn_number)`; `IDX (purchase_order_id)`; `IDX (purchase_id)`; `IDX (status)`.
**Notes:** Posting is transactional — it inserts the GRN items, the
`medicine_batches`, the `stock_levels` rows and the `stock_movements`
together, or none of them.

#### 3.4.7 `goods_receipt_items`

GRN lines. Each posted line produces exactly one batch.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `goods_receipt_id` | `UUID` | NN, FK → `goods_receipts.id` | Parent GRN |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine received |
| `purchase_item_id` | `UUID` | NULL, FK → `purchase_items.id` | The purchase line matched |
| `batch_number` | `VARCHAR(80)` | NN | The batch number on the pack |
| `manufacture_date` | `DATE` | NULL | Manufacture date |
| `expiry_date` | `DATE` | NN | Expiry date. Drives FEFO ordering |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity received |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit received in |
| `unit_cost` | `NUMERIC(14,2)` | NN | Cost per unit, becomes the batch cost |
| `selling_price` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Batch selling price |
| `mrp` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Batch MRP |
| `manufactured_batch_id` | `UUID` | NULL, FK → `medicine_batches.id` | The batch created on posting |
| `rejection_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity rejected on receipt |
| `notes` | `TEXT` | NULL | Line notes |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_cost >= 0)`;
`CHECK (expiry_date > manufacture_date)` when `manufacture_date` is present.
**Indexes:** `IDX (goods_receipt_id)`; `IDX (medicine_id)`; `IDX (manufactured_batch_id)`.
**Notes:** `manufactured_batch_id` is the link proving that posting created the
batch (ACC-13). `expiry_date` is required — a batch with no expiry cannot be
sold safely.

#### 3.4.8 `purchase_returns`

Purchase return header. Credit is **not issued until approved**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `return_number` | `VARCHAR(30)` | NN, UQ, IDX | `PR-{YYYY}-{NNNN}`. Server-minted |
| `purchase_id` | `UUID` | NN, FK → `purchases.id` | The purchase being returned against |
| `supplier_id` | `UUID` | NN, FK → `suppliers.id` | The supplier |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `approved` \| `rejected` \| `completed` |
| `return_date` | `DATE` | NN | Business date |
| `reason_code` | `VARCHAR(40)` | NN | Controlled reason. One of five |
| `reason_note` | `TEXT` | NULL | Additional detail |
| `total_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Value being returned |
| `credit_note_number` | `VARCHAR(60)` | NULL | The supplier's credit note reference |
| `credit_issued_at` | `TIMESTAMPTZ` | NULL | When credit was actually issued |
| `approved_by` | `UUID` | NULL, FK → `staff_members.id` | Approver |
| `approved_at` | `TIMESTAMPTZ` | NULL | Approval time |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('pending','approved','rejected','completed'))`.
**Indexes:** `UQ (return_number)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`;
`IDX (purchase_id)`; `IDX (status)`.
**Notes:** The five controlled reasons are `expired`, `damaged`, `wrong_item`,
`quality_issue`, `over_stock`. They are a controlled list in the schema, not
free text.

#### 3.4.9 `purchase_return_items`

Purchase return lines. Tied to a specific batch.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `purchase_return_id` | `UUID` | NN, FK → `purchase_returns.id` | Parent return |
| `purchase_item_id` | `UUID` | NULL, FK → `purchase_items.id` | The purchase line |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch returned |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity returned |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `unit_cost` | `NUMERIC(14,2)` | NN | Cost per unit snapshot |
| `line_total` | `NUMERIC(14,2)` | NN | Line value |
| `restock_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity going back into sellable stock |
| `disposition` | `VARCHAR(20)` | NN, DEFAULT `'supplier'` | `supplier` \| `restock` \| `quarantine` \| `dispose` |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (restock_quantity >= 0 AND restock_quantity <= quantity)`.
**Indexes:** `IDX (purchase_return_id)`; `IDX (batch_id)`.
**Notes:** Restocking only happens on an approved return, and posts a
`stock_movements` row of type `purchase_return`.

---

### 3.5 Stock

The core of the pharmacy domain. `stock_levels` is the current projection;
`stock_movements` is the append-only ledger that explains it. The two must
always reconcile.

#### 3.5.1 `medicine_batches`

The batch. A specific physical quantity of one medicine with its own expiry.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `supplier_id` | `UUID` | NULL, FK → `suppliers.id` | The supplier this batch came from |
| `manufacturer_id` | `UUID` | NULL, FK → `manufacturers.id` | The manufacturer |
| `batch_number` | `VARCHAR(80)` | NN, IDX | Manufacturer-assigned batch number |
| `manufacture_date` | `DATE` | NULL | Manufacture date |
| `expiry_date` | `DATE` | NN, IDX | Expiry date. **Drives FEFO** |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'active'`, IDX | `active` \| `expired` \| `recalled` \| `quarantined` |
| `unit_cost` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cost per unit. The COGS basis for this batch |
| `selling_price` | `NUMERIC(14,2)` | NN, DEFAULT `0` | The unit price at the counter for this batch |
| `mrp` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Maximum retail price |
| `purchase_id` | `UUID` | NULL, FK → `purchases.id` | The purchase that created it |
| `goods_receipt_item_id` | `UUID` | NULL, FK → `goods_receipt_items.id` | The GRN line that created it |
| `notes` | `TEXT` | NULL | Notes |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('active','expired','recalled','quarantined'))`;
`CHECK (expiry_date > manufacture_date)` when `manufacture_date` is present;
`CHECK (unit_cost >= 0)`; `CHECK (selling_price >= 0)`.
**Indexes:** `UQ (medicine_id, supplier_id, batch_number)` — batch numbers are
unique per **(medicine, supplier)**, never globally; `IDX (medicine_id, expiry_date)` for FEFO;
`IDX (expiry_date) WHERE status = 'active'` for the expiry report;
`IDX (batch_number)` for search.
**Notes:** **Expiry status is computed from `expiry_date`, never stored.** The
`status` column carries only the manually-set states (`recalled`,
`quarantined`) plus `expired` as a cached marker written by a nightly job.
A batch is sellable only when `status = 'active'` **and** `expiry_date >
today (Asia/Dhaka)`. Only `active` is sellable; expired, quarantined and
recalled batches are never offered in the batch picker.

#### 3.5.2 `stock_levels`

Current stock projection per (batch, location). Unique on that pair.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch |
| `location_id` | `UUID` | NN, FK → `locations.id` | The location |
| `quantity_on_hand` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Physical quantity held |
| `quantity_reserved` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity committed but not yet deducted |
| `quantity_available` | `NUMERIC(14,3)` | NN, DEFAULT `0` | `on_hand − reserved`. The sellable figure |
| `version` | `INTEGER` | NN, DEFAULT `1` | Optimistic concurrency token. Bumped on every write |
| `last_movement_id` | `UUID` | NULL, FK → `stock_movements.id` | The movement that last changed this row |
| `last_counted_at` | `TIMESTAMPTZ` | NULL | Last physical count |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** **`CHECK (quantity_on_hand >= 0)`** — negative stock is
prevented at the **database** level (F-34); `CHECK (quantity_reserved >= 0)`;
`CHECK (quantity_available >= 0)`.
**Indexes:** `UQ (batch_id, location_id)`; `IDX (location_id)`; `IDX (quantity_available)`.
**Notes:** Checkout locks these rows `FOR UPDATE`, or applies an atomic
conditional `UPDATE ... WHERE quantity_available >= :n` and checks the
affected-row count. The Stock Levels page currently shows a Reserved column
the POS ignores (F-32) — the column exists here and the POS must honour it.

#### 3.5.3 `stock_movements`

The append-only stock ledger. Every receipt, sale, return, adjustment and
transfer creates one. **Never edited** — a mistake is a reversing movement.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `movement_type` | `VARCHAR(30)` | NN, IDX | `sale` \| `sale_return` \| `purchase_receipt` \| `purchase_return` \| `adjustment_addition` \| `adjustment_subtraction` \| `adjustment_expiry` \| `adjustment_damage` \| `adjustment_restock` \| `transfer_out` \| `transfer_in` \| `stock_count` \| `opening_balance` \| `expiry_writeoff` |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch affected |
| `location_id` | `UUID` | NN, FK → `locations.id` | The location affected |
| `quantity_delta` | `NUMERIC(14,3)` | NN | Signed change. Negative for an outflow |
| `quantity_before` | `NUMERIC(14,3)` | NN | On-hand before the movement |
| `quantity_after` | `NUMERIC(14,3)` | NN | On-hand after the movement |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cost at the time of the movement. The COGS basis |
| `reference_type` | `VARCHAR(30)` | NN, IDX | `sale` \| `purchase` \| `goods_receipt` \| `purchase_return` \| `stock_adjustment` \| `stock_transfer` \| `stock_count` \| `manual` |
| `reference_id` | `UUID` | NULL, IDX | The source document row |
| `reference_number` | `VARCHAR(30)` | NULL | The source document's number, for display |
| `occurred_at` | `TIMESTAMPTZ` | NN, IDX | When the movement happened |
| `actor_id` | `UUID` | NULL, FK → `staff_members.id` | Who or what caused it |
| `device_id` | `UUID` | NULL, FK → `devices.id` | The terminal |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Prevents a duplicate movement on retry |
| `notes` | `TEXT` | NULL | Explanation, e.g. a reason code detail |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity_delta <> 0)`; `CHECK (quantity_after = quantity_before + quantity_delta)`.
**Indexes:** `IDX (batch_id, occurred_at DESC)`; `IDX (reference_type, reference_id)`;
`IDX (movement_type, occurred_at DESC)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`.
**Notes:** **Append-only at the application and database level.** The app role
holds `INSERT` and `SELECT` on this table and no `UPDATE`/`DELETE`. A nightly
reconciliation job compares `SUM(quantity_delta)` against `stock_levels` and
alerts on divergence.

#### 3.5.4 `stock_adjustments`

Adjustment header. Batch-specific, with a mandatory reason.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `adjustment_number` | `VARCHAR(30)` | NN, UQ, IDX | `ADJ-{YYYY}-{NNNN}`. Server-minted |
| `location_id` | `UUID` | NN, FK → `locations.id` | The location adjusted |
| `adjustment_type` | `VARCHAR(30)` | NN, IDX | `addition` \| `subtraction` \| `expiry` \| `damage` \| `restock` |
| `reason_code` | `VARCHAR(40)` | NN | Mandatory controlled reason |
| `reason_note` | `TEXT` | NULL | Additional detail |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'posted'`, IDX | `draft` \| `posted` \| `cancelled` |
| `business_date` | `DATE` | NN | Business date of the adjustment |
| `total_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Net quantity change |
| `total_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Value of the change |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Who adjusted |
| `approved_by` | `UUID` | NULL, FK → `staff_members.id` | Approver, if the workflow needs one |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (adjustment_type IN ('addition','subtraction','expiry','damage','restock'))`;
`CHECK (status IN ('draft','posted','cancelled'))`.
**Indexes:** `UQ (adjustment_number)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`;
`IDX (adjustment_type)`; `IDX (location_id, created_at DESC)`.
**Notes:** All five types are offered — `addition` and `restock` increase the
stock, `subtraction`, `expiry` and `damage` decrease it, and the **direction
comes from the type, never from the sign of the number on the wire**: the
quantity a client sends is always positive (F-35). The
`quantity_before`/`quantity_after` on each line are **recomputed server-side**,
never accepted from the client. The header is written in `draft` and posted
within the same transaction, so the client never sees a draft — the
`posted` transition is the last thing that happens, because the trigger
freezes the figures the moment the row leaves `draft`.

#### 3.5.5 `stock_adjustment_items`

Adjustment lines. Batch-specific.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `stock_adjustment_id` | `UUID` | NN, FK → `stock_adjustments.id` | Parent adjustment |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch adjusted |
| `quantity` | `NUMERIC(14,3)` | NN | Magnitude of the change |
| `quantity_before` | `NUMERIC(14,3)` | NN | On-hand before. Server-recomputed |
| `quantity_after` | `NUMERIC(14,3)` | NN | On-hand after. Server-recomputed |
| `unit_cost` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cost used for the value figure |
| `total_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | `quantity × unit_cost` |
| `reason_note` | `TEXT` | NULL | Line-specific detail |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity <> 0)`; `CHECK (quantity_after >= 0)`.
**Indexes:** `IDX (stock_adjustment_id)`; `IDX (batch_id)`.
**Notes:** `quantity_after` must satisfy the `stock_levels` `CHECK`, so an
adjustment that would drive stock negative is rejected by the database — the
service refuses it too, with a message naming the shortfall. The lines are
**append-only**: once the adjustment is posted, the
`bunotiq_stock_line_frozen()` trigger rejects any `UPDATE` or `DELETE` on them.

#### 3.5.6 `stock_transfers`

Transfer header between locations.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `transfer_number` | `VARCHAR(30)` | NN, UQ, IDX | `TRF-{YYYY}-{NNNN}`. Server-minted |
| `from_location_id` | `UUID` | NN, FK → `locations.id` | Source location |
| `to_location_id` | `UUID` | NN, FK → `locations.id` | Destination location |
| `status` | `VARCHAR(30)` | NN, DEFAULT `'draft'`, IDX | `draft` \| `dispatched` \| `in_transit` \| `received` \| `cancelled` |
| `transfer_date` | `DATE` | NN | Business date |
| `dispatched_at` | `TIMESTAMPTZ` | NULL | When dispatched. Outgoing movement written here |
| `received_at` | `TIMESTAMPTZ` | NULL | When received. Incoming movement written here |
| `total_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Total units moved |
| `total_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Total value moved |
| `notes` | `TEXT` | NULL | Notes |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (from_location_id <> to_location_id)`;
`CHECK (status IN ('draft','dispatched','in_transit','received','cancelled'))`.
**Indexes:** `UQ (transfer_number)`; `IDX (status)`; `IDX (from_location_id)`; `IDX (to_location_id)`.
**Notes:** The **source must not go negative at creation** — enforced by the
`stock_levels` check constraint when the outgoing movement is written. In-transit
is a distinct bucket: at dispatch the quantity leaves the source's on-hand and
sits in transit until receipt moves it into the destination.

#### 3.5.7 `stock_transfer_items`

Transfer lines. Batch-specific.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `stock_transfer_id` | `UUID` | NN, FK → `stock_transfers.id` | Parent transfer |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch moved |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity moved |
| `quantity_received` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity actually received |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `unit_cost` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cost snapshot for the transfer value |
| `line_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Line value |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (quantity_received >= 0 AND quantity_received <= quantity)`.
**Indexes:** `IDX (stock_transfer_id)`; `IDX (batch_id)`.
**Notes:** The line names a **real `batch_id`**, not free text: the client
picks the medicine first and then one of *that medicine's* batches, because
stock moves on a batch at a location, never on a medicine in the abstract. The
lines are writable only while the transfer is in a state that permits editing;
the `bunotiq_stock_line_frozen()` trigger rejects an `UPDATE` or `DELETE` once
the parent has left `draft`.

#### 3.5.8 `stock_counts`

Physical stock count header.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `count_number` | `VARCHAR(30)` | NN, UQ, IDX | `CNT-{YYYY}-{NNNN}`. Server-minted |
| `location_id` | `UUID` | NN, FK → `locations.id` | The location counted |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'draft'`, IDX | `draft` \| `counting` \| `posted` \| `cancelled` |
| `count_date` | `DATE` | NN | Business date of the count |
| `counted_by` | `UUID` | NULL, FK → `staff_members.id` | Who counted |
| `posted_by` | `UUID` | NULL, FK → `staff_members.id` | Who posted the count |
| `posted_at` | `TIMESTAMPTZ` | NULL | Posting time |
| `total_variance_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Net quantity variance |
| `total_variance_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Net value variance |
| `notes` | `TEXT` | NULL | Notes |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('draft','counting','posted','cancelled'))`.
**Indexes:** `UQ (count_number)`; `IDX (location_id, count_date DESC)`; `IDX (status)`.
**Notes:** A posted count produces **adjustment movements** — one
`stock_movements` row of type `stock_count` per varying line. The
`expected_quantity` is **snapshotted at posting time**, not when the count
was opened: the system's quantity is read under a row lock at the moment the
count becomes a fact, so a sale between opening and posting cannot make the
variance a lie. A line with `counted_quantity IS NULL` was **not counted** and
posts no movement at all.

#### 3.5.9 `stock_count_items`

Count lines. One per batch counted.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `stock_count_id` | `UUID` | NN, FK → `stock_counts.id` | Parent count |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch counted |
| `expected_quantity` | `NUMERIC(14,3)` | NN | System quantity at count time |
| `counted_quantity` | `NUMERIC(14,3)` | NULL | What was physically counted. NULL = not counted |
| `variance_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | `counted − expected` |
| `unit_cost` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cost snapshot for the variance value |
| `variance_value` | `NUMERIC(14,2)` | NN, DEFAULT `0` | `variance_quantity × unit_cost` |
| `note` | `TEXT` | NULL | Per-line note, e.g. a damaged pack |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (expected_quantity >= 0)`;
`CHECK (counted_quantity IS NULL OR counted_quantity >= 0)`.
**Indexes:** `IDX (stock_count_id)`; `IDX (batch_id)`.
**Notes:** `counted_quantity IS NULL` distinguishes "not counted" from "counted
as zero" — a distinction that matters when posting.

---

### 3.6 Customers

Customer master, discount groups and the customer ledger.

#### 3.6.1 `customer_groups`

Discount groups. Both discount fields are **enforced server-side**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short group code, e.g. `SENIOR` |
| `name` | `VARCHAR(120)` | NN, IDX | Display name |
| `discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Automatic discount applied at line level, before tax |
| `max_discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | The ceiling. A manager may exceed it; a cashier may not |
| `credit_limit` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Maximum store-credit balance for the group |
| `is_default` | `BOOLEAN` | NN, DEFAULT `false` | The default group for new customers |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (discount_percent >= 0 AND discount_percent <= 100)`;
`CHECK (max_discount_percent >= 0 AND max_discount_percent <= 100)`;
`CHECK (max_discount_percent >= discount_percent)`;
`CHECK (credit_limit >= 0)`.
**Indexes:** `UQ (code)`; `IDX (name)`; partial `UQ (is_default) WHERE is_default`.
**Notes:** Six groups are seeded. The customer list page and the reports page
currently disagree on the spelling — `"Senior"` vs `"Senior Citizen"`. There
must be **one** group; the spelling lives in the message catalogue, not in the
data (F-57).

#### 3.6.2 `customers`

Customer master.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `customer_code` | `VARCHAR(30)` | NN, UQ, IDX | `CUS-{NNNN}`. Server-minted |
| `name` | `VARCHAR(200)` | NN, IDX | Display name |
| `customer_type` | `VARCHAR(20)` | NN, DEFAULT `'customer'`, IDX | `walk_in` \| `customer` \| `patient` |
| `customer_group_id` | `UUID` | NULL, FK → `customer_groups.id` | The discount group |
| `phone` | `VARCHAR(30)` | NULL, IDX | Contact number |
| `email` | `VARCHAR(255)` | NULL | Contact email |
| `address` | `TEXT` | NULL | Address |
| `date_of_birth` | `DATE` | NULL | Collected only if a legal need is documented (DEC-8) |
| `gender` | `VARCHAR(20)` | NULL | `male` \| `female` \| `other` \| `unspecified`. Same condition as DOB |
| `credit_limit` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Overrides the group limit when set |
| `notes` | `TEXT` | NULL | Notes |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |
| `deleted_at` | `TIMESTAMPTZ` | NULL | Soft delete |

**Constraints:** `CHECK (customer_type IN ('walk_in','customer','patient'))`;
`CHECK (credit_limit >= 0)`.
**Indexes:** `UQ (customer_code) WHERE deleted_at IS NULL`; `IDX (name)`;
`IDX (phone)`; `IDX (customer_group_id)`.
**Notes:** **One walk-in customer is seeded and the POS defaults to it — a new
row is never created per sale** (F-56). `current_balance` is **not a column**:
it is derived from `customer_transactions` and never edited (F-58). Total
purchases is likewise derived, computed in the list response (F-60).

#### 3.6.3 `customer_transactions`

The append-only customer ledger. `current_balance` is derived from it.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `transaction_number` | `VARCHAR(30)` | NN, UQ, IDX | `CTX-{YYYY}-{NNNN}`. Server-minted |
| `customer_id` | `UUID` | NN, FK → `customers.id` | The customer |
| `transaction_type` | `VARCHAR(30)` | NN, IDX | `sale` \| `sale_return` \| `payment` \| `credit_adjustment` \| `opening_balance` \| `writeoff` |
| `debit_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Amount owed by the customer |
| `credit_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Amount paid or credited back |
| `balance_after` | `NUMERIC(14,2)` | NN | Running balance after this entry. For display and auditing |
| `reference_type` | `VARCHAR(30)` | NN | `sale` \| `sale_return` \| `payment` \| `manual` |
| `reference_id` | `UUID` | NULL, IDX | The source document row |
| `reference_number` | `VARCHAR(30)` | NULL | The source document's number |
| `business_date` | `DATE` | NN | Business date |
| `occurred_at` | `TIMESTAMPTZ` | NN | When it happened |
| `notes` | `TEXT` | NULL | Notes |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (debit_amount >= 0 AND credit_amount >= 0)`;
`CHECK (NOT (debit_amount = 0 AND credit_amount = 0))`.
**Indexes:** `UQ (transaction_number)`; `IDX (customer_id, occurred_at DESC)`;
`IDX (reference_type, reference_id)`; `IDX (transaction_type)`.
**Notes:** **Append-only.** The `CTX-` prefix is the customer ledger; the
financial ledger uses `TXN-`. The frontend currently reuses `TXN-` for both —
that collision is why the prefixes are separated here.

---

### 3.7 Sales

The counter workflow's data. `sales` is the header, `sale_items` are the
lines with full snapshots, `sale_payments` are the tenders.

#### 3.7.1 `sales`

Sale header. Immutable once posted.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `sale_number` | `VARCHAR(30)` | NN, UQ, IDX | `PH2601-0001`. Server-minted from `number_sequences` |
| `local_sale_id` | `UUID` | NULL, UQ, IDX | The offline client's UUID. Unique, nullable |
| `customer_id` | `UUID` | NULL, FK → `customers.id` | The customer. NULL for a walk-in |
| `location_id` | `UUID` | NN, FK → `locations.id` | The selling location |
| `cash_register_session_id` | `UUID` | NULL, FK → `cash_register_sessions.id` | The open register session |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `posted` \| `partially_returned` \| `returned` \| `voided` |
| `payment_status` | `VARCHAR(20)` | NN, DEFAULT `'unpaid'`, IDX | `unpaid` \| `partial` \| `paid` \| `refunded` — **derived** from payments |
| `source` | `VARCHAR(10)` | NN, DEFAULT `'online'` | `online` \| `offline` |
| `device_id` | `UUID` | NULL, FK → `devices.id` | The terminal |
| `client_created_at` | `TIMESTAMPTZ` | NULL | When the client created the sale. Null for online sales |
| `subtotal` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of line totals before tax and invoice discount |
| `line_discount_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of line-level discounts |
| `invoice_discount_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Invoice-level discount, applied after tax |
| `tax_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Total tax |
| `rounding_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | The single rounding adjustment |
| `grand_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | The amount due |
| `paid_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of accepted payments |
| `change_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Change given. Computed server-side |
| `balance_due` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Outstanding amount |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | Currency snapshot |
| `prescription_id` | `UUID` | NULL, FK → `prescriptions.id` | Attached prescription, if any |
| `customer_note` | `TEXT` | NULL | Note printed on the receipt |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | The checkout idempotency key |
| `posted_at` | `TIMESTAMPTZ` | NULL | When the sale was committed |
| `voided_at` | `TIMESTAMPTZ` | NULL | When the sale was voided |
| `void_reason` | `TEXT` | NULL | Why it was voided |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | The cashier |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('pending','posted','partially_returned','returned','voided'))`;
`CHECK (payment_status IN ('unpaid','partial','paid','refunded'))`;
`CHECK (source IN ('online','offline'))`; `CHECK (grand_total >= 0)`;
`CHECK (paid_amount >= 0)`.
**Indexes:** `UQ (sale_number)`; `UQ (local_sale_id) WHERE local_sale_id IS NOT NULL`;
`UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`;
`IDX (customer_id, created_at DESC)`; `IDX (status, created_at DESC)`;
`IDX (created_by, created_at DESC)`; `IDX (created_at DESC)`; `IDX (created_at)` for reporting.
**Notes:** **Money is never edited.** A posted sale is immutable; a correction is
a `sale_return` or a void with a reversing movement. `payment_status` is
derived from `SUM(sale_payments.amount)` — it is stored for query performance
and recomputed on every payment write, never accepted from a client. The
calculation order is fixed:
`unit price → line discount → tax base → tax → line total → invoice discount → rounding → grand total`.

#### 3.7.2 `sale_items`

Sale lines. Every line references a **specific batch** and carries full
snapshots.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `sale_id` | `UUID` | NN, FK → `sales.id` | Parent sale |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch sold |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity in `unit_id` |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit sold in |
| `unit_price` | `NUMERIC(14,2)` | NN | The price the cashier was shown |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | NN | The cost at sale time. **The COGS basis** |
| `discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | Line discount rate |
| `discount_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Line discount amount |
| `tax_rule_id` | `UUID` | NULL, FK → `tax_rules.id` | The rule applied |
| `tax_rate_snapshot` | `NUMERIC(7,4)` | NN, DEFAULT `0` | The rate applied |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax on this line |
| `line_total` | `NUMERIC(14,2)` | NN | `quantity × unit_price − discount + tax` |
| `medicine_name_snapshot` | `VARCHAR(250)` | NN | Name as shown on the receipt |
| `generic_name_snapshot` | `VARCHAR(250)` | NULL | INN name as shown |
| `batch_number_snapshot` | `VARCHAR(80)` | NN | Batch number as shown |
| `expiry_date_snapshot` | `DATE` | NN | Expiry as shown |
| `manufacturer_snapshot` | `VARCHAR(200)` | NULL | Manufacturer as shown |
| `unit_name_snapshot` | `VARCHAR(80)` | NN | Unit as shown |
| `is_prescription_item` | `BOOLEAN` | NN, DEFAULT `false` | Whether the line came from a prescription |
| `line_index` | `INTEGER` | NN, DEFAULT `0` | Original position in the cart |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_price >= 0)`;
`CHECK (discount_percent >= 0 AND discount_percent <= 100)`;
`CHECK (tax_rate_snapshot >= 0 AND tax_rate_snapshot <= 1)`.
**Indexes:** `IDX (sale_id)`; `IDX (medicine_id)`; `IDX (batch_id)`.
**Notes:** **Every sale line references a specific batch.** A sale of
"Paracetamol" is a sale of "Paracetamol 500mg, batch B-2214, expires 2027-03".
The snapshots guarantee a later price change never alters a historical invoice
or its COGS (ACC-9). `unit_cost_snapshot` is what the profit-and-loss report
reads — historical COGS is **never** derived from a current purchase price.

#### 3.7.3 `sale_payments`

Payment tenders. Multiple per sale.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `sale_id` | `UUID` | NN, FK → `sales.id` | Parent sale |
| `payment_method_id` | `UUID` | NN, FK → `payment_methods.id` | The tender type |
| `amount` | `NUMERIC(14,2)` | NN | Amount tendered. May exceed the total (change) |
| `applied_amount` | `NUMERIC(14,2)` | NN | Amount applied to the sale. `amount` minus change |
| `change_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Change attributable to this tender |
| `reference_number` | `VARCHAR(120)` | NULL | Card auth code, MFS transaction ID |
| `is_store_credit` | `BOOLEAN` | NN, DEFAULT `false` | Whether this tender consumed customer credit |
| `credit_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | The portion paid from store credit |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'captured'`, IDX | `captured` \| `pending` \| `failed` \| `reversed` |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `processed_at` | `TIMESTAMPTZ` | NN | When the payment was processed |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | The cashier |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (amount > 0)`; `CHECK (applied_amount >= 0)`;
`CHECK (status IN ('captured','pending','failed','reversed'))`.
**Indexes:** `IDX (sale_id)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`; `IDX (payment_method_id)`.
**Notes:** **Change is computed server-side** from `sum(payments) − grand_total`.
Store credit is a supported tender, **bounded by the customer's balance** — the
checkout validates it against the outstanding balance. Overpayment beyond change
follows an explicit policy (reject, or record as customer credit); it is never
silently absorbed.

#### 3.7.4 `sale_returns`

Sales return header.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `return_number` | `VARCHAR(30)` | NN, UQ, IDX | `RET-{YYYY}-{NNNN}`. Server-minted |
| `sale_id` | `UUID` | NN, FK → `sales.id` | The sale being returned against |
| `customer_id` | `UUID` | NULL, FK → `customers.id` | The customer |
| `location_id` | `UUID` | NN, FK → `locations.id` | The returning location |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `approved` \| `rejected` \| `completed` |
| `return_date` | `DATE` | NN | Business date |
| `reason_code` | `VARCHAR(40)` | NN | Controlled reason |
| `reason_note` | `TEXT` | NULL | Additional detail |
| `subtotal` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Value returned before tax |
| `tax_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax reversed |
| `discount_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Discount reversed |
| `total_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Total value returned |
| `refund_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Amount refunded |
| `refund_method_id` | `UUID` | NULL, FK → `payment_methods.id` | How the refund was made |
| `restock_approved` | `BOOLEAN` | NN, DEFAULT `false` | Whether stock goes back in |
| `approved_by` | `UUID` | NULL, FK → `staff_members.id` | Approver |
| `approved_at` | `TIMESTAMPTZ` | NULL | Approval time |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('pending','approved','rejected','completed'))`;
`CHECK (refund_amount >= 0)`; `CHECK (total_amount >= 0)`.
**Indexes:** `UQ (return_number)`; `UQ (idempotency_key) WHERE idempotency_key IS NOT NULL`;
`IDX (sale_id)`; `IDX (status)`; `IDX (created_at DESC)`.
**Notes:** The frontend renders `"Approved"` and `"Pending"` for sales returns —
a display vocabulary that differs from the purchase-return set (spec §16 gap
15). The stored values are lowercase codes; the label is a catalogue entry.
Refund policy (DEC-18): refund to the original method or credit — **never cash
unless approved**.

#### 3.7.5 `sale_return_items`

Sales return lines. The refund is computed from the original lines.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `sale_return_id` | `UUID` | NN, FK → `sale_returns.id` | Parent return |
| `sale_item_id` | `UUID` | NN, FK → `sale_items.id` | The original line |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity returned |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `unit_price` | `NUMERIC(14,2)` | NN | Original unit price snapshot |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | NN | Original cost snapshot |
| `discount_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Original discount share |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Original tax share |
| `line_total` | `NUMERIC(14,2)` | NN | Value of the returned portion |
| `restock_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity returning to sellable stock |
| `disposition` | `VARCHAR(20)` | NN, DEFAULT `'return_to_stock'` | `return_to_stock` \| `quarantine` \| `dispose` |
| `reason_note` | `TEXT` | NULL | Line-specific detail |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`;
`CHECK (restock_quantity >= 0 AND restock_quantity <= quantity)`.
**Indexes:** `IDX (sale_return_id)`; `IDX (sale_item_id)`.
**Notes:** **A stock movement is created only when the item is approved
restockable** (ACC-7). An unapproved return changes the money but not the stock.

#### 3.7.6 `quotations`

Quotation header. A quotation is a **priced draft, not a reservation**
(DEC-14).

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `quotation_number` | `VARCHAR(30)` | NN, UQ, IDX | `QUO-{YYYY}-{NNNN}`. Server-minted |
| `customer_id` | `UUID` | NULL, FK → `customers.id` | The customer |
| `location_id` | `UUID` | NN, FK → `locations.id` | The location |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'draft'`, IDX | `draft` \| `sent` \| `accepted` \| `rejected` \| `expired` \| `converted` |
| `quotation_date` | `DATE` | NN | Business date |
| `valid_until` | `DATE` | NULL | Expiry of the quote |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Sum of line subtotals |
| `discount_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Discount |
| `tax_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax |
| `grand_total` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Total |
| `converted_sale_id` | `UUID` | NULL, FK → `sales.id` | The sale it became |
| `notes` | `TEXT` | NULL | Notes |
| `terms` | `TEXT` | NULL | Terms printed on the quote |
| `rejection_reason` | `TEXT` | NULL | Why the customer declined. Not part of the quoted terms, so it has its own column rather than being written into `notes` |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Author |
| `sent_at` | `TIMESTAMPTZ` | NULL | When the quote was sent to the customer |
| `responded_at` | `TIMESTAMPTZ` | NULL | When the customer answered |
| `converted_at` | `TIMESTAMPTZ` | NULL | When the quote became a sale |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('draft','sent','accepted','rejected','expired','converted'))`;
`CHECK (subtotal >= 0)`; `CHECK (discount_total >= 0)`; `CHECK (tax_total >= 0)`;
`CHECK (grand_total >= 0)`.
**Indexes:** `UQ (quotation_number)`; `IDX (customer_id)`; `IDX (status, quotation_date)`.
**Guards:** `trg_quotations_immutable` — a **restricted** trigger, not the blanket
append-only guard. A quotation's status moves, so `UPDATE` is permitted; what is
refused is everything else. The money freezes the moment the row leaves `draft`;
only the documented transitions are allowed (`draft → sent` / `rejected` /
`expired`, `sent → accepted` / `rejected` / `expired`, `accepted → converted`);
a no-op `UPDATE` is refused; `DELETE` is refused; and `sent_at`, `responded_at`
and `converted_at` are exempt because they are written by the very transition
that sets them.
**Notes:** A quotation **reserves no stock**. There is no `quantity_reserved`
effect from a quotation.

#### 3.7.7 `quotation_items`

Quotation lines.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `quotation_id` | `UUID` | NN, FK → `quotations.id` | Parent quotation |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine quoted |
| `batch_id` | `UUID` | NULL, FK → `medicine_batches.id` | The batch quoted, if specified |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity quoted |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `unit_price` | `NUMERIC(14,2)` | NN | The quoted price |
| `discount_percent` | `NUMERIC(7,4)` | NN, DEFAULT `0` | The discount, as a **percentage number** — `10.0000` is 10% |
| `discount_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Discount amount |
| `tax_rate` | `NUMERIC(7,4)` | NN, DEFAULT `0` | The rate, as a **ratio** — `0.1500` is 15%. A snapshot of the rule at quote time |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax amount |
| `line_total` | `NUMERIC(14,2)` | NN | Line total |
| `medicine_name_snapshot` | `VARCHAR(250)` | NN | Name as quoted. A later rename does not rewrite the quote |
| `available_quantity` | `NUMERIC(14,3)` | NULL, DEFAULT `0` | Stock snapshot at quote time. Informational only |
| `notes` | `TEXT` | NULL | Line notes |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_price >= 0)`;
`CHECK (discount_percent >= 0 AND discount_percent <= 100)`;
`CHECK (discount_amount >= 0)`; `CHECK (tax_rate >= 0 AND tax_rate <= 1)`;
`CHECK (tax_amount >= 0)`; `CHECK (line_total >= 0)`.
**Indexes:** `IDX (quotation_id)`; `IDX (medicine_id)`; `IDX (batch_id)`.
**Guards:** `trg_quotation_items_append_only` — a **parent-aware** guard. The
lines are frozen once the quotation leaves `draft`; while it is a draft they may
still change, because editing a draft replaces its lines wholesale. The parent
is read with `SELECT … FOR UPDATE` inside the trigger, and the read happens
**before** the `DELETE` refusal — refusing the delete first would make a draft
uneditable.
**Notes:** `available_quantity` is a **display snapshot**, not a reservation and
not a live figure. A quotation never reserves stock.

---

### 3.8 Prescriptions

Prescription records, their lines, and dispensing. Dispensing is tied to a
sale and updates the prescription status in the same transaction.

#### 3.8.1 `prescriptions`

Prescription header. Carries PHI — access is permission-gated.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `prescription_number` | `VARCHAR(30)` | NN, UQ, IDX | `RX-{YYYY}-{NNNN}`. Server-minted |
| `customer_id` | `UUID` | NULL, FK → `customers.id` | The patient |
| `patient_name` | `VARCHAR(200)` | NN, IDX | Patient name as written on the prescription |
| `patient_age` | `INTEGER` | NULL | Collected only if a legal need is documented (DEC-8) |
| `patient_gender` | `VARCHAR(20)` | NULL | Same condition as age |
| `patient_contact` | `VARCHAR(30)` | NULL | Patient contact number |
| `doctor_name` | `VARCHAR(200)` | NULL | Prescribing doctor |
| `doctor_registration_no` | `VARCHAR(100)` | NULL | Doctor registration number |
| `hospital_or_clinic` | `VARCHAR(200)` | NULL | Where the prescription came from |
| `issue_date` | `DATE` | NN, IDX | Date the prescription was issued |
| `validity_days` | `INTEGER` | NN, DEFAULT `30` | Validity window. Configurable (DEC-17) |
| `valid_until` | `DATE` | NN, IDX | `issue_date + validity_days` |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'received'`, IDX | `received` \| `partially_dispensed` \| `dispensed` \| `cancelled` \| `expired` |
| `priority` | `VARCHAR(20)` | NN, DEFAULT `'normal'` | `normal` \| `urgent` |
| `notes` | `TEXT` | NULL | Non-clinical notes |
| `clinical_notes` | `TEXT` | NULL | **Clinical notes. Read only with `prescriptions.clinical_notes.view`** |
| `diagnosed_condition` | `TEXT` | NULL | Diagnosis, if recorded |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | The pharmacist who recorded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('received','partially_dispensed','dispensed','cancelled','expired'))`;
`CHECK (priority IN ('normal','urgent'))`; `CHECK (validity_days > 0)`;
`CHECK (valid_until >= issue_date)`.
**Indexes:** `UQ (prescription_number)`; `IDX (patient_name)`; `IDX (customer_id)`;
`IDX (status, issue_date DESC)`; `IDX (valid_until) WHERE status IN ('received','partially_dispensed')`.
**Notes:** **Expiry runs as a scheduled job, not a lazy read-time check**, and
writes a System-attributed history entry (F-50). `clinical_notes` is a
separate column, checked with its **own** permission — a Cashier must not
read clinical notes, patient age or gender by default (F-08, ACC-8). These
fields are excluded from list responses entirely.

#### 3.8.2 `prescription_items`

Prescribed medicines. The add modal today asks only for a **count of
medicines**, so it cannot record which were prescribed (F-49).

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `prescription_id` | `UUID` | NN, FK → `prescriptions.id` | Parent prescription |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The prescribed medicine |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity prescribed |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `dosage` | `VARCHAR(120)` | NULL | e.g. `1 tablet` |
| `frequency` | `VARCHAR(120)` | NULL | e.g. `twice daily` |
| `duration` | `VARCHAR(120)` | NULL | e.g. `7 days` |
| `instructions` | `TEXT` | NULL | Full instruction text printed on the prescription |
| `dispensed_quantity` | `NUMERIC(14,3)` | NN, DEFAULT `0` | Quantity dispensed so far |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `partially_dispensed` \| `dispensed` \| `cancelled` |
| `notes` | `TEXT` | NULL | Line notes |
| `sort_order` | `INTEGER` | NN, DEFAULT `0` | Display order on the print layout |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (quantity > 0)`;
`CHECK (dispensed_quantity >= 0 AND dispensed_quantity <= quantity)`;
`CHECK (status IN ('pending','partially_dispensed','dispensed','cancelled'))`.
**Indexes:** `IDX (prescription_id)`; `IDX (medicine_id)`.
**Notes:** `dispensed_quantity` is the authority for a partial dispense — the
remainder stays pending and only the dispensed portion deducts stock (ACC-12).

#### 3.8.3 `dispensings`

Dispensing header. Always tied to a sale.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `prescription_id` | `UUID` | NN, FK → `prescriptions.id` | The prescription |
| `sale_id` | `UUID` | NN, FK → `sales.id` | The sale that settled it |
| `dispensed_by` | `UUID` | NN, FK → `staff_members.id` | The pharmacist |
| `dispensed_at` | `TIMESTAMPTZ` | NN | When it happened |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'completed'`, IDX | `completed` \| `reversed` |
| `note` | `TEXT` | NULL | Notes |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (status IN ('completed','reversed'))`.
**Indexes:** `IDX (prescription_id)`; `IDX (sale_id)`; `IDX (dispensed_at DESC)`.
**Notes:** The prescription's status and per-item status update **in the same
transaction** as the sale (spec §5.7). The dispense modal today has no price,
no payment, no batch selection and no stock effect (F-51) — the schema makes
all four non-optional.

#### 3.8.4 `dispensing_items`

Dispensed lines. Each names the batch actually dispensed from.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `dispensing_id` | `UUID` | NN, FK → `dispensings.id` | Parent dispensing |
| `prescription_item_id` | `UUID` | NN, FK → `prescription_items.id` | The prescribed line |
| `medicine_id` | `UUID` | NN, FK → `medicines.id` | The medicine |
| `batch_id` | `UUID` | NN, FK → `medicine_batches.id` | The batch dispensed from |
| `sale_item_id` | `UUID` | NULL, FK → `sale_items.id` | The corresponding sale line |
| `quantity` | `NUMERIC(14,3)` | NN | Quantity dispensed |
| `unit_id` | `UUID` | NN, FK → `units.id` | The unit |
| `unit_price` | `NUMERIC(14,2)` | NN | The price charged |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | NN | Cost at dispense time |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax on this line |
| `line_total` | `NUMERIC(14,2)` | NN | Line total |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (quantity > 0)`; `CHECK (unit_price >= 0)`.
**Indexes:** `IDX (dispensing_id)`; `IDX (prescription_item_id)`; `IDX (batch_id)`.
**Notes:** A **partial dispense is a first-class outcome**: the row records
only what left the shelf, and the prescription item's `dispensed_quantity`
reflects the remainder still owed.

---

### 3.9 Finance

The cash register, cash movements, expenses, other income and the
cross-module financial ledger.

#### 3.9.1 `cash_registers`

Register definitions.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `code` | `VARCHAR(30)` | NN, UQ | Short code, e.g. `TILL-01` |
| `name` | `VARCHAR(120)` | NN | Display name |
| `location_id` | `UUID` | NN, FK → `locations.id` | Where the register sits |
| `is_active` | `BOOLEAN` | NN, DEFAULT `true` | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (code)`; `IDX (location_id)`.
**Notes:** One register, session-scoped (DEC-15). The schema permits more for
future multi-terminal use. There is no `is_default` — the register list carries
the *open session* instead, because a register's own status is a property of
its session.

#### 3.9.2 `cash_register_sessions`

An open or closed register session.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `cash_register_id` | `UUID` | NN, FK → `cash_registers.id` | The register |
| `opened_by` | `UUID` | NN, FK → `staff_members.id` | The staff member who opened it |
| `closed_by` | `UUID` | NULL, FK → `staff_members.id` | Who closed it |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'open'`, IDX | `open` \| `closed` \| `reviewed` |
| `opened_at` | `TIMESTAMPTZ` | NN | Open time |
| `closed_at` | `TIMESTAMPTZ` | NULL | Close time |
| `opening_float` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cash counted in at open |
| `closing_counted` | `NUMERIC(14,2)` | NULL | Cash counted at close |
| `expected_cash` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Computed expected cash at close |
| `variance_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | `closing_counted − expected_cash` |
| `variance_note` | `TEXT` | NULL | Explanation of the variance |
| `total_sales_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cash sales in the session |
| `total_cash_in` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cash movements in |
| `total_cash_out` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Cash movements out |
| `reviewed_by` | `UUID` | NULL, FK → `staff_members.id` | Who reviewed the variance |
| `reviewed_at` | `TIMESTAMPTZ` | NULL | Review time |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('open','closed','reviewed'))`;
`CHECK (opening_float >= 0)`.
**Indexes:** `IDX (cash_register_id)`; `IDX (status)`; `IDX (opened_at)`.
**Notes:** The close endpoint computes expected vs counted cash and records the
variance (F-65). **One open session per register** is enforced in the service
layer, not by a partial unique index: a second open attempt on the same
register is `409 register.session_already_open` (DEC-15). `expected_cash` and
`variance_amount` are never null — they are `0.00` before the drawer has
moved.

#### 3.9.3 `cash_movements`

Every cash movement in and out of a register session.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `cash_register_session_id` | `UUID` | NN, FK → `cash_register_sessions.id` | The session |
| `movement_type` | `VARCHAR(30)` | NN, IDX | `sale` \| `sale_refund` \| `expense` \| `withdrawal` \| `deposit` \| `opening_float` \| `closing_adjustment` |
| `amount` | `NUMERIC(14,2)` | NN | The amount. Always positive — the sign is the direction |
| `direction` | `VARCHAR(10)` | NN | `in` \| `out`. Derived from the sign, stored for clarity |
| `description` | `VARCHAR(250)` | NN | e.g. `"Sale - PH2601-0001"` |
| `reference_type` | `VARCHAR(30)` | NULL | `sale` \| `sale_return` \| `expense` \| `income` \| `manual` |
| `reference_id` | `UUID` | NULL | The source document row |
| `reference_number` | `VARCHAR(30)` | NULL | The source document's number |
| `occurred_at` | `TIMESTAMPTZ` | NN, IDX | When it happened |
| `balance_after` | `NUMERIC(14,2)` | NN | Running drawer balance |
| `created_by` | `UUID` | NULL, FK → `staff_members.id` | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (movement_type IN ('sale','sale_refund','expense','withdrawal','deposit','opening_float','closing_adjustment'))`;
`CHECK (direction IN ('in','out'))`; `CHECK (amount <> 0)`.
**Indexes:** `IDX (cash_register_session_id)`; `IDX (movement_type)`;
`IDX (occurred_at)`; `IDX (reference_type, reference_id)`.
**Notes:** **Every cash sale posts one movement, written inside the checkout
transaction**, with description `"Sale - {invoice_number}"` (F-64).
**`Expense` and `Withdrawal` are distinct movement types** — a withdrawal is
money taken out by the owner, an expense is money spent (F-66). The `amount` is
always positive and the direction carries the sign, so no row can hold a
negative amount and a mismatched direction.

#### 3.9.4 `expenses`

Expense entries.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `expense_number` | `VARCHAR(30)` | NN, UQ | `EXP-{YYYY}-{NNNN}`. Server-minted |
| `expense_date` | `DATE` | NN, IDX | Business date |
| `category` | `VARCHAR(60)` | NN | `rent` \| `utilities` \| `salary` \| `transport` \| `maintenance` \| `supplies` \| `other` |
| `description` | `VARCHAR(250)` | NN | What the expense was for |
| `payment_method_id` | `UUID` | NN, FK → `payment_methods.id` | How it was paid |
| `amount` | `NUMERIC(14,2)` | NN | The amount |
| `tax_amount` | `NUMERIC(14,2)` | NN, DEFAULT `0` | Tax paid, if any. Feeds the tax report |
| `vendor_name` | `VARCHAR(200)` | NULL | Who was paid |
| `receipt_number` | `VARCHAR(60)` | NULL | Receipt or voucher reference |
| `cash_register_session_id` | `UUID` | NULL, FK → `cash_register_sessions.id` | The session it affected, if cash |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'posted'` | `draft` \| `posted` \| `cancelled` |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `notes` | `TEXT` | NULL | Free-text note |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (amount > 0)`; `CHECK (tax_amount >= 0)`;
`CHECK (status IN ('draft','posted','cancelled'))`;
`CHECK (category IN ('rent','utilities','salary','transport','maintenance','supplies','other'))`.
**Indexes:** `UQ (expense_number)`; `UQ (idempotency_key) WHERE NOT NULL`;
`IDX (category, expense_date)`; `IDX (expense_date)`.
**Notes:** A cash expense also writes a `cash_movements` row of type `expense`,
in the same transaction. The category vocabulary is closed at the database
level, not only in the API — an unknown category cannot reach the ledger. A
**posted** expense's amount and tax cannot be edited: the correction is a
cancellation, which moves the row to `cancelled` and writes reversing cash and
ledger rows.

#### 3.9.5 `income_entries`

Other income.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `income_number` | `VARCHAR(30)` | NN, UQ | `INC-{YYYY}-{NNNN}`. Server-minted |
| `income_date` | `DATE` | NN, IDX | Business date |
| `source` | `VARCHAR(20)` | NN | `sales` \| `services` \| `refunds` \| `other` |
| `description` | `VARCHAR(250)` | NN | What the income was for |
| `amount` | `NUMERIC(14,2)` | NN | The amount |
| `payment_method_id` | `UUID` | NULL, FK → `payment_methods.id` | How it was received |
| `reference_type` | `VARCHAR(30)` | NULL | The source document |
| `reference_id` | `UUID` | NULL | The source document row |
| `cash_register_session_id` | `UUID` | NULL, FK → `cash_register_sessions.id` | The session it affected, if cash |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'posted'` | `draft` \| `posted` \| `cancelled` |
| `idempotency_key` | `VARCHAR(128)` | NULL, UQ | Duplicate protection |
| `notes` | `TEXT` | NULL | Free-text note |
| `created_by` | `UUID` | NN, FK → `staff_members.id` | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (source IN ('sales','services','refunds','other'))`;
`CHECK (amount > 0)`; `CHECK (status IN ('draft','posted','cancelled'))`.
**Indexes:** `UQ (income_number)`; `UQ (idempotency_key) WHERE NOT NULL`;
`IDX (source, income_date)`; `IDX (income_date)`.
**Notes:** The Income page's `"Other"` aggregate is currently `Refunds + Other`
— that is **documented here as the intended definition**, not left accidental
(F-67). A **cash** income entry writes a `deposit` cash movement, so the money
that arrived is in the drawer and in the ledger. Like an expense, a
cancellation keeps the row and writes reversing cash and ledger rows.

#### 3.9.6 `financial_transactions`

A **traceable register over** the source records, not a replacement for them.
The `code` column is the cross-module join key.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `transaction_code` | `VARCHAR(30)` | NN, UQ | `TXN-{YYYY}-{NNNN}`. The cross-module join key |
| `transaction_type` | `VARCHAR(30)` | NN | `sale` \| `sale_return` \| `purchase` \| `purchase_return` \| `expense` \| `income` \| `payment` \| `refund` \| `credit` \| `adjustment` |
| `direction` | `VARCHAR(10)` | NN | `in` \| `out`. Money in or money out |
| `transaction_date` | `DATE` | NN, IDX | Business date |
| `amount` | `NUMERIC(14,2)` | NN | The amount |
| `currency_code` | `CHAR(3)` | NN, DEFAULT `'BDT'` | Currency snapshot |
| `source_type` | `VARCHAR(30)` | NN | `sale` \| `purchase` \| `expense` \| `income` \| `customer_transaction` \| `cash_movement` |
| `source_id` | `UUID` | NN | The source record's id |
| `source_number` | `VARCHAR(30)` | NULL | The source record's number, for display |
| `party_type` | `VARCHAR(20)` | NULL | `customer` \| `supplier` \| `cash_register` \| `none` |
| `party_id` | `UUID` | NULL | The counterparty |
| `payment_method_id` | `UUID` | NULL, FK → `payment_methods.id` | The tender |
| `cash_register_session_id` | `UUID` | NULL, FK → `cash_register_sessions.id` | The session |
| `description` | `VARCHAR(250)` | NULL | Summary line |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (direction IN ('in','out'))`; `CHECK (amount <> 0)`.
**Indexes:** `UQ (transaction_code)`; `IDX (source_type, source_id)`;
`IDX (transaction_type, transaction_date DESC)`; `IDX (transaction_date DESC)`;
`IDX (party_type, party_id)`.
**Notes:** This is a **register over** the source tables, not a replacement for
them. The source record remains authoritative for its own amounts; this table
provides the unified financial view the reports read. `TXN-` is the
**financial** ledger only — the customer ledger uses `CTX-`.

---

### 3.10 Notifications

Generated alerts and their per-recipient delivery state.

#### 3.10.1 `notifications`

A generated notification.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `notification_type` | `VARCHAR(30)` | NN, IDX | `low_stock` \| `expiry` \| `sale` \| `purchase` \| `system` |
| `severity` | `VARCHAR(20)` | NN, DEFAULT `'info'`, IDX | `info` \| `warning` \| `critical` |
| `title` | `VARCHAR(200)` | NN | Short title. **A key, not a display string** |
| `message_key` | `VARCHAR(120)` | NN | Message-catalogue key |
| `message_params` | `JSONB` | NN, DEFAULT `'{}'` | Parameters for the message |
| `reference_type` | `VARCHAR(30)` | NULL, IDX | What the notification is about |
| `reference_id` | `UUID` | NULL, IDX | The referenced row |
| `entity_type` | `VARCHAR(30)` | NULL | e.g. `medicine`, `batch` |
| `entity_id` | `UUID` | NULL, IDX | The referenced entity |
| `dedupe_key` | `VARCHAR(200)` | NULL, UQ | Prevents the same alert repeating |
| `is_dismissible` | `BOOLEAN` | NN, DEFAULT `true` | Whether staff can dismiss it |
| `expires_at` | `TIMESTAMPTZ` | NULL | When the notification stops applying |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (notification_type IN ('low_stock','expiry','sale','purchase','system'))`;
`CHECK (severity IN ('info','warning','critical'))`.
**Indexes:** `UQ (dedupe_key) WHERE dedupe_key IS NOT NULL`; `IDX (notification_type, created_at DESC)`;
`IDX (severity)`; `IDX (reference_type, reference_id)`.
**Notes:** `title` and `message_key` are **catalogue keys**, not display
strings — the frontend renders them through the message catalogue (F-111).
`dedupe_key` stops the low-stock worker re-raising the same alert every night.

#### 3.10.2 `notification_recipients`

Per-recipient delivery state.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `notification_id` | `UUID` | NN, FK → `notifications.id` | The notification |
| `staff_member_id` | `UUID` | NN, FK → `staff_members.id` | The recipient |
| `delivered_at` | `TIMESTAMPTZ` | NN | When it was delivered |
| `read_at` | `TIMESTAMPTZ` | NULL | When it was read. NULL = unread |
| `dismissed_at` | `TIMESTAMPTZ` | NULL | When it was dismissed |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Indexes:** `UQ (notification_id, staff_member_id)`;
`IDX (staff_member_id, read_at, dismissed_at)`.
**Notes:** The topbar bell and the Notifications page currently read **two
different hardcoded arrays** — they must read one source (F-86). This table
is that source. Filtering by recipient on read updates `read_at` only.

---

### 3.11 Devices & audit

Device trust, the sync protocol's server side, and the append-only audit
trail.

#### 3.11.1 `devices`

Registered POS terminals.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `device_name` | `VARCHAR(120)` | NN | Human-readable terminal name |
| `device_type` | `VARCHAR(30)` | NN, DEFAULT `'pos'` | `pos` \| `tablet` \| `printer` \| `other` |
| `device_key_hash` | `VARCHAR(255)` | NN, UQ | Hash of the device credential. **Never a browser fingerprint** |
| `serial_number` | `VARCHAR(80)` | NULL | Hardware serial, for the owner's records |
| `registered_by` | `UUID` | NN, FK → `staff_members.id` | Who registered it |
| `approved_by` | `UUID` | NULL, FK → `staff_members.id` | Who approved it |
| `approved_at` | `TIMESTAMPTZ` | NULL | Approval time |
| `status` | `VARCHAR(20)` | NN, DEFAULT `'pending'`, IDX | `pending` \| `active` \| `revoked` |
| `is_offline_enabled` | `BOOLEAN` | NN, DEFAULT `false` | Whether the device may operate offline |
| `last_seen_at` | `TIMESTAMPTZ` | NULL | Last contact |
| `last_sync_at` | `TIMESTAMPTZ` | NULL | Last successful sync |
| `revocation_reason` | `TEXT` | NULL | Why it was revoked |
| `revoked_at` | `TIMESTAMPTZ` | NULL | Revocation time |
| `revoked_by` | `UUID` | NULL, FK → `staff_members.id` | Who revoked it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Constraints:** `CHECK (status IN ('pending','active','revoked'))`.
**Indexes:** `UQ (device_key_hash)`; `IDX (status)`; `IDX (registered_by)`.
**Notes:** **Only registered, approved devices may operate offline.** Device
identity is a **hashed credential, never a browser fingerprint** — fingerprints
are spoofable and unstable. A revoked device is denied sync immediately, is
audited, and is instructed to purge its local cache.

#### 3.11.2 `sync_operations`

The server's record of processed outbox operations.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `device_id` | `UUID` | NN, FK → `devices.id` | The submitting device |
| `operation_id` | `UUID` | NN, UQ, IDX | The client-generated operation id |
| `operation_type` | `VARCHAR(40)` | NN, IDX | `sale.create` \| `customer.upsert` \| `stock.snapshot` |
| `schema_version` | `INTEGER` | NN, DEFAULT `1` | Client payload schema version |
| `idempotency_key` | `VARCHAR(128)` | NN, UQ, IDX | Generated once, reused on every retry |
| `payload_hash` | `VARCHAR(128)` | NN | SHA-256 of the payload. Detects an altered retry |
| `payload` | `JSONB` | NULL | The immutable payload, as received |
| `result_status` | `VARCHAR(30)` | NN, IDX | `accepted` \| `already_processed` \| `rejected` \| `conflict` |
| `result_body` | `JSONB` | NULL | The response returned to the client |
| `error_code` | `VARCHAR(80)` | NULL | Machine-readable rejection code |
| `error_params` | `JSONB` | NULL | Error parameters |
| `client_created_at` | `TIMESTAMPTZ` | NN | When the client created the operation |
| `processed_at` | `TIMESTAMPTZ` | NN | When the server processed it |
| `duration_ms` | `INTEGER` | NULL | Processing time |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (result_status IN ('accepted','already_processed','rejected','conflict'))`.
**Indexes:** `UQ (operation_id) WHERE result_status <> 'conflict'` (partial);
`UQ (idempotency_key) WHERE result_status <> 'conflict'` (partial);
`IDX (device_id, processed_at DESC)`;
`IDX (result_status)`.
**Notes:** Each operation is processed in **its own transaction** — one failure
does not block the batch. **A duplicate returns the previous result** instead
of reprocessing. An operation whose `payload_hash` differs is a **conflict**
— never auto-resolved, routed to a manager. This table is append-only.

**Why the unique indexes are partial.** The append-only rule and the "exactly
one row per operation" rule collide: a conflict is an **event about** an
operation — the client altered a payload after creating it — and it has to be
*recorded*, so the same operation may need several rows. The unique indexes
therefore exclude the conflict rows: an operation may have **several** conflict
rows but exactly **one** row for the outcome that actually decided its fate.
The lookup that finds an existing operation excludes conflict rows for the same
reason, so a conflict never masks the operation's real outcome.

#### 3.11.3 `sync_cursors`

Per (device, resource type) pull position.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `device_id` | `UUID` | NN, FK → `devices.id` | The device |
| `resource_type` | `VARCHAR(40)` | NN | `medicines` \| `batches` \| `stock` \| `customers` \| `settings` \| `permissions` |
| `last_version` | `BIGINT` | NN, DEFAULT `0` | The highest version pulled for this resource |
| `last_pulled_at` | `TIMESTAMPTZ` | NULL | When it was last pulled |
| `updated_at` | `TIMESTAMPTZ` | NN | Last update |

**Indexes:** `UQ (device_id, resource_type)`.
**Notes:** The client records the new cursor **only after a successful apply**.
Pull is scoped by the caller's permissions — a cashier's device never pulls
clinical notes it may not read.

#### 3.11.4 `device_data_scopes`

What a device is permitted to pull.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `device_id` | `UUID` | NN, FK → `devices.id` | The device |
| `resource_type` | `VARCHAR(40)` | NN | The resource scoped |
| `scope_level` | `VARCHAR(20)` | NN, DEFAULT `'full'` | `full` \| `minimal` \| `none` |
| `staff_member_id` | `UUID` | NULL, FK → `staff_members.id` | The bound staff member, if any |
| `include_phi` | `BOOLEAN` | NN, DEFAULT `false` | Whether PHI may be pulled |
| `granted_by` | `UUID` | NULL, FK → `staff_members.id` | Who granted the scope |
| `granted_at` | `TIMESTAMPTZ` | NN | Grant time |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (scope_level IN ('full','minimal','none'))`;
**`CHECK (NOT include_phi)`** unless the device is bound to a role holding
`prescriptions.clinical_notes.view`.
**Indexes:** `UQ (device_id, resource_type, staff_member_id)`.
**Notes:** Clinical notes, attachments and prescription images are **never
cached offline** in v1 (F-110). `include_phi` defaults to `false` and is the
enforcement point for that rule.

#### 3.11.5 `audit_logs`

Append-only audit trail. Written for every financial, stock, prescription and
permission action.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `actor_id` | `UUID` | NULL, FK → `staff_members.id` | Who acted. NULL for a system action |
| `actor_role` | `VARCHAR(50)` | NULL | The role at the time of the action |
| `action` | `VARCHAR(80)` | NN, IDX | e.g. `sale.posted`, `role.permission_granted`, `batch.override` |
| `entity_type` | `VARCHAR(40)` | NN, IDX | The kind of entity acted on |
| `entity_id` | `UUID` | NULL, IDX | The entity acted on |
| `before_data` | `JSONB` | NULL | The state before |
| `after_data` | `JSONB` | NULL | The state after |
| `reason` | `TEXT` | NULL | The stated reason, e.g. a batch override |
| `ip_address` | `INET` | NULL | Client IP |
| `user_agent` | `TEXT` | NULL | Client user agent |
| `device_id` | `UUID` | NULL, FK → `devices.id` | The terminal |
| `correlation_id` | `VARCHAR(64)` | NULL, IDX | Ties related log lines together |
| `occurred_at` | `TIMESTAMPTZ` | NN, IDX | When the action happened |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Indexes:** `IDX (actor_id, occurred_at DESC)`; `IDX (entity_type, entity_id, occurred_at DESC)`;
`IDX (action, occurred_at DESC)`; `IDX (occurred_at DESC)`.
**Notes:** **Append-only at the application and database level** (F-127). No
`UPDATE`, no `DELETE`. A batch override writes a row with the actor, the batch
chosen, the batch skipped and the reason (F-13).

#### 3.11.6 `security_events`

Authentication and security event log.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `event_type` | `VARCHAR(40)` | NN, IDX | `login_success` \| `login_failed` \| `logout` \| `session_revoked` \| `password_changed` \| `password_reset` \| `permission_changed` \| `two_factor_enabled` \| `two_factor_failed` \| `device_registered` \| `device_approved` \| `device_revoked` \| `rate_limit_hit` |
| `staff_member_id` | `UUID` | NULL, FK → `staff_members.id` | The subject |
| `actor_id` | `UUID` | NULL, FK → `staff_members.id` | Who triggered it, when different |
| `severity` | `VARCHAR(20)` | NN, DEFAULT `'info'`, IDX | `info` \| `warning` \| `critical` |
| `identifier` | `VARCHAR(255)` | NULL | The identifier submitted, for a failed login |
| `ip_address` | `INET` | NULL | Client IP |
| `user_agent` | `TEXT` | NULL | Client user agent |
| `device_id` | `UUID` | NULL, FK → `devices.id` | The terminal |
| `metadata` | `JSONB` | NN, DEFAULT `'{}'` | Event-specific detail |
| `occurred_at` | `TIMESTAMPTZ` | NN, IDX | When it happened |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (severity IN ('info','warning','critical'))`.
**Indexes:** `IDX (event_type, occurred_at DESC)`; `IDX (staff_member_id, occurred_at DESC)`;
`IDX (ip_address, occurred_at DESC)`.
**Notes:** Append-only. Separate from `audit_logs` because security events
carry a different retention and alerting rule — a security event should page
someone; an audit row is evidence.

#### 3.11.7 `prescription_attachments`

Extension table. Prescription file metadata. The file bytes live **outside the
public web root**.

| Column | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | `UUID` | PK | Row identity |
| `prescription_id` | `UUID` | NN, FK → `prescriptions.id` | The prescription |
| `file_name` | `VARCHAR(255)` | NN | The original filename. **Never used as a path** |
| `stored_path` | `VARCHAR(500)` | NN | The generated path outside the web root |
| `content_type` | `VARCHAR(120)` | NN | Validated MIME type |
| `file_size` | `INTEGER` | NN | Size in bytes |
| `file_hash` | `VARCHAR(128)` | NN | SHA-256 of the content, for integrity |
| `description` | `VARCHAR(250)` | NULL | Description |
| `uploaded_by` | `UUID` | NN, FK → `staff_members.id` | Who uploaded it |
| `created_at` | `TIMESTAMPTZ` | NN | Insert time |

**Constraints:** `CHECK (file_size > 0)`; `CHECK (file_size <= 10485760)` — 10 MB limit.
**Indexes:** `IDX (prescription_id)`.
**Notes:** Files are served **through an authorising endpoint**, and every
access is logged (F-53). Upload validates content type, extension, size and
filename. Attachments are **never cached offline**.

---

## 4. Offline and sync support

The four tables in §3.11 plus the client-side outbox. This section records the
constraints the schema imposes on the offline path.

### 4.1 Client UUIDs accepted by the server

For any row a client may create offline, the server accepts the client-supplied
UUID rather than minting one:

| Table | Column | Rule |
|---|---|---|
| `sales` | `local_sale_id` | `UNIQUE` — the primary duplicate guard for an offline sale |
| `sync_operations` | `operation_id` | `UNIQUE` — a duplicate push returns the previous result |

Every other table's `id` is server-minted. An offline client does not create
medicines, customers or payments offline — only sales, and customers may be
looked up but not created offline in v1.

### 4.2 Idempotency key placement

| Operation | Table | Column |
|---|---|---|
| Sale creation | `sales` | `idempotency_key` |
| Payment | `sale_payments` | `idempotency_key` |
| Stock adjustment | `stock_adjustments` | `idempotency_key` |
| Stock transfer | `stock_transfers` | `idempotency_key` |
| Stock count posting | `stock_counts` | `idempotency_key` |
| Purchase | `purchases` | `idempotency_key` |
| Purchase return | `purchase_returns` | `idempotency_key` |
| Sale return | `sale_returns` | `idempotency_key` |
| Expense | `expenses` | `idempotency_key` |
| Income | `income_entries` | `idempotency_key` |
| Prescription | `prescriptions` | `idempotency_key` |
| Stock movement | `stock_movements` | `idempotency_key` |
| Sync operation | `sync_operations` | `idempotency_key` |

Each is `UNIQUE` where not null. A repeat submission returns the original
record rather than creating a second one.

### 4.3 Provisional receipts

An offline sale prints a **provisional** receipt with a **local** reference.
It never carries a server invoice number.

| State | Where the reference lives |
|---|---|
| Before sync | `local_sale_id` in the client's IndexedDB `local_sales` store |
| After sync | `sale_number` in `sales.sale_number` |
| Both retained | The client keeps both references; the trail from provisional to final is auditable |

The UI never shows a plain "success" for a locally stored sale.

### 4.4 Stock conflict policy

The policy is implemented **server-side**, and the allocation is recorded, so
the server knows what the device was entitled to sell.

| Policy | Schema effect |
|---|---|
| Strict | Offline checkout blocked for items that cannot be safely reserved. No schema change; the server refuses the operation |
| Bounded allowance | A limited quantity per terminal reserved server-side before disconnection. Recorded as a `stock_levels.quantity_reserved` allocation, visible in the Stock Levels page |
| Pending with review | Accept locally, reconcile later. `sync_operations.result_status = 'conflict'` and the operation stays visible for staff |

**A conflict is never auto-resolved** — it is routed to a manager. Negative
stock is impossible without an explicitly authorised policy.

> **DEC-1 — decided: bounded allowance.** A limited quantity per registered
> device is reserved server-side before disconnect, and the allocation is
> recorded in `stock_levels.quantity_reserved`. The size of the allowance is a
> configured setting, not a constant. The schema effect above is therefore the
> one in force. See spec §12 and `docs/decisions.md`.

---

## 5. Cross-cutting invariants and how the schema enforces them

| # | Invariant | Enforcement |
|---|---|---|
| 1 | **Exactly-once** | `UNIQUE` idempotency keys on every mutation; `UNIQUE (local_sale_id)`; `sync_operations` returns the previous result on a duplicate |
| 2 | **Immutable intent** | Snapshots on every transaction line: `unit_price`, `unit_cost_snapshot`, `tax_rate_snapshot`, `discount_percent`, and the medicine/batch/expiry names |
| 3 | **No silent loss** | `stock_movements` is append-only; `audit_logs` is append-only; `notification_recipients` keeps `read_at`/`dismissed_at`; a failed sync operation stays visible in `sync_operations` |
| 4 | **Server pricing authority** | `sales` and `sale_items` totals are computed server-side; no column accepts a client total unchecked; the validate endpoint recomputes before the sale is written |
| 5 | **Negative stock impossible** | `CHECK (quantity_on_hand >= 0)` on `stock_levels` |
| 6 | **Batch traceability** | `sale_items.batch_id` is `NOT NULL`; a sale is always of a specific batch with an expiry |
| 7 | **Expiry is computed** | `medicine_batches.status` carries only manually-set states; `expiry_date` is the sole truth for expiry |
| 8 | **Rounding applied once** | `business_settings.rounding_rule` + `sales.rounding_amount` + `purchases.rounding_amount` record the single adjustment |
| 9 | **PHI protected** | `prescriptions.clinical_notes`, `patient_age`, `patient_gender` are excluded from list responses; `prescription_attachments` served through an authorising endpoint with access logging; `device_data_scopes.include_phi` defaults `false` |
| 10 | **Money precision** | `NUMERIC` everywhere. No `float`, no `double precision` in any money column |
| 11 | **Time discipline** | `TIMESTAMPTZ` in UTC for events; `DATE` for business days; `Asia/Dhaka` from `business_settings.timezone` |
| 12 | **Audit completeness** | `audit_logs` written for every financial, stock, prescription and permission action; append-only at the database level |
| 13 | **Reference numbers are server-minted** | `number_sequences` allocated under `FOR UPDATE`; the offline client never mints one |
| 14 | **Two independent status axes** | `purchases.payment_status` and `purchases.goods_receipt_status` are separate columns, so "partial payment with goods received" is representable |
| 15 | **One stock write, one transaction** | Every adjustment, transfer and count posting writes its ledger rows, its `stock_levels` rows and its document rows in **one** transaction, with `FOR UPDATE` locks taken in a deterministic order so two concurrent writes cannot interleave |
| 16 | **The ledger is the truth** | `stock_movements` carries `quantity_before`, `quantity_delta` and `quantity_after`, and `CHECK (quantity_after = quantity_before + quantity_delta)` makes the three agree. The stock documents record the same figures on their lines; the ledger is what reconciles |

---

## 6. Seed data

Seeds are **versioned and idempotent**. Nothing fake is seeded as if it were
production data — no fake medicines, suppliers, customers, prescriptions or
sales (spec §14).

| Seed | Contents | Notes |
|---|---|---|
| Pharmacy profile | One placeholder row | The pharmacy's own details |
| Business settings | One row | Currency BDT, timezone Asia/Dhaka, locale `en` |
| Location | One default location | `is_default = true` |
| Units | 8 units | Piece, Tablet, Capsule, Bottle, Strip, Box, Tube, Sachet |
| Categories | 10 categories | The full list, not the truncated 6 |
| Brands | 6 brands | The full list |
| Medicine forms | The canonical dosage-form list | Capsule, Tablet, Syrup, Suspension, Injection, Ointment, Cream, Drops |
| Manufacturers | The canonical list | |
| Payment methods | Cash, Card, Mobile Payments, Bank Transfer, Store Credit | Per DEC-10. **Not** "Online" or "Mixed" |
| Tax rules | **None until DEC-7's rate is confirmed** | The *treatment* is decided — tax resolves from this table server-side, and the rate is configuration, never a constant. The *rate* is provisional pending the pilot pharmacy. The table is created and left empty; an empty table resolves to zero tax, which is a valid tested configuration |
| Customer groups | 6 groups | One default. **One** spelling of "Senior" |
| Walk-in customer | One row | `customer_type = 'walk_in'`, `is_default` walk-in for the POS |
| Roles | 5 system roles | `administrator`, `pharmacist`, `cashier`, `inventory-clerk`, `manager` |
| Permissions | The full catalogue from `app/core/permissions.py` | The seed validates every key against the module and fails the migration on a mismatch |
| Role permissions | The Administrator gets **every** permission | All 70, as the seed does |
| Number sequences | One row per document type | All formats in §1, including `ADJ-`, `TRF-` and `CNT-` |
| Appearance settings | One row, **empty palette** | The shop uses the application's own colours — the state every shop starts in. The row is **seeded** because a missing row is a corrupted installation, and the service fails loudly rather than painting a pharmacy's screens with a palette nobody chose |
| Bank accounts | **None** | The shop's banking details are the owner's to type in. A seeded account number would put a stranger's bank details on a pharmacy's invoice. An empty table is a valid answer |
| Owner account | Created through a **runtime bootstrap flow** | **No hardcoded password in source control** |

**Two seed rules that are easy to get wrong and are enforced by the migration:**

1. The Administrator role is seeded with **all** permissions in the
   `permissions` table — all 70 of them, including every `settings.*`
   permission.
2. The permission catalogue includes the 6 Prescriptions permissions and the 14
   missing ones. `prescriptions.clinical_notes.view` is a separate grant —
   the Cashier role must not receive it.

---

## 7. Open items this plan does not settle

**Phase 0 is complete.** DEC-1 … DEC-18 are resolved — see spec §12 for the
rules and `docs/decisions.md` for the reasoning. The Phase 0 decisions that
bear on this schema are therefore settled and are noted inline above.

Two remain **provisional**, pending the pilot pharmacy:

| # | Item | Status | What it gates |
|---|---|---|---|
| 1 | Number of POS terminals (DEC-2) | Provisional — assumed one at pilot | Only the *size* of the DEC-1 allowance. No schema effect — `stock_levels.quantity_reserved` already supports the bounded-allowance policy |
| 2 | Tax rate (DEC-7) | Provisional — the *treatment* is decided, the *rate* is not | The `tax_rules` seed only. `tax_rules` is created and left empty until the rate is confirmed; an empty table resolves to zero tax |

The items below are **not** Phase 0 decisions — they are implementation choices
that belong to the phase that builds them:

| # | Item | Why it is open | Where it is decided |
|---|---|---|---|
| 3 | Prescription attachment storage | Backend filesystem vs object storage | Phase 6; `prescription_attachments.stored_path` |
| 4 | Approval workflow depth | Does a purchase need a second approver? | Phase 6; `purchase_orders.approved_by` is single for now |
| 5 | Discount ceiling for a Manager above the group cap | DEC-6 decides the *authority*; the numeric maximum is a business setting | Phase 4; unset until the pilot sets it |

### Where the settled decisions land in this schema

| Decision | Effect on this plan |
|---|---|
| DEC-1 — bounded allowance | `stock_levels.quantity_reserved` carries the server-side allocation (§3.5.2, §4.4) |
| DEC-4 — credit at the till | `sale_payments.is_store_credit`; `customer_transactions` posts the balance (§3.6.3, §3.7.3) |
| DEC-5 — FEFO override authority | `audit_logs` action `batch.override`, written in the checkout transaction (§3.11.5) |
| DEC-6 — discount authority | `customer_groups.max_discount_percent` is the Cashier ceiling; the Manager's ceiling is a business setting (§3.6.1) |
| DEC-8 — patient data | `prescriptions.patient_age` / `patient_gender` stay NULL until a need is documented; `customers.date_of_birth` is not exposed (§3.6.2, §3.8.1) |
| DEC-9 — clinical notes access | `prescriptions.clinical_notes` is excluded from list responses; `device_data_scopes.include_phi` defaults `false` (§3.8.1, §3.11.4) |
| DEC-10 — payment methods | Five rows seeded; **not** "Online" or "Mixed" (§6) |
| DEC-11 — multi-location | `locations` table exists; one row seeded (§3.1.6) |
| DEC-13 — catalogue sourcing | Reference data seeded, business data absent (§6) |
| DEC-14 — quotation vs invoice | `quotations` reserves no stock and posts nothing to the ledger (§3.7.6) |
| DEC-15 — one register, session-scoped | One open session per register (§3.9.2) |
| DEC-16 — receipt numbering | `number_sequences` seeded per document type; `TXN-` is the financial ledger only, `CTX-` the customer ledger (§1, §3.7.1, §3.6.3) |
| DEC-17 — prescription validity | `prescriptions.validity_days` default `30`, stored per prescription (§3.8.1) |
| DEC-18 — refund policy | `sale_returns.refund_method_id`; cash refunds require approval (§3.7.4) |
| DEC-37 — one stock write | `stock_movements` carries the before/delta/after triple; the three documents' lines carry the same figures; the documents freeze once posted (§1, §3.5.4–§3.5.9, §5) |

---

## 8. Implementation order

The schema is built in phases that mirror the roadmap. Each phase ends with a
migration that runs cleanly on an empty database and on the previous version.

| Phase | Tables | Gate |
|---|---|---|
| **1 — Foundation** | `number_sequences`, `locations`, `business_settings`, `pharmacy_profile`, plus `audit_logs` | Migration runs; health and readiness endpoints pass |
| **2 — Auth & access** | `staff_members`, `roles`, `permissions`, `staff_roles`, `role_permissions`, `staff_sessions`, `login_attempts`, `staff_2fa`, `security_events`, `devices` | Server-enforced RBAC; session tests green |
| **3 — Catalogue & inventory** | `categories`, `brands`, `units`, `medicine_forms`, `manufacturers`, `medicines`, `medicine_barcodes`, `medicine_unit_conversions`, `medicine_batches`, `stock_levels`, `stock_movements`, `tax_rules`, `payment_methods` | Inventory pages backed by real data; the FEFO query is correct |
| **4 — POS slice** | `customers`, `customer_groups`, `customer_transactions`, `sales`, `sale_items`, `sale_payments`, `cash_registers`, `cash_register_sessions`, `cash_movements` | **The gate** — scan to receipt; concurrency, idempotency and rollback tests green |
| **5 — Offline** | `sync_operations`, `sync_cursors`, `device_data_scopes` | Offline checkout proven on a registered device |
| **6 — Beyond POS** | `suppliers`, `purchase_orders`, `purchase_order_items`, `purchases`, `purchase_items`, `goods_receipts`, `goods_receipt_items`, `purchase_returns`, `purchase_return_items`, `prescriptions`, `prescription_items`, `dispensings`, `dispensing_items`, `prescription_attachments`, `sale_returns`, `sale_return_items`, `quotations`, `quotation_items` | Purchases, prescriptions and customers working |
| **7 — Finance** | `expenses`, `income_entries`, `financial_transactions` | Reports verified against manual examples |
| **8 — Hardening** | `notifications`, `notification_recipients` | Backup restored, checklist green, pilot-ready |
| **9 — Stock writes** | `stock_adjustments`, `stock_adjustment_items`, `stock_transfers`, `stock_transfer_items`, `stock_counts`, `stock_count_items` | The three stock writes are end-to-end against a real PostgreSQL |
| **10 — Shop's own configuration** | `bank_accounts`, `appearance_settings` | The shop's banking details and its palette override are read and written through the server |

**Every model must be imported in `backend/alembic/env.py`**, or autogenerate
silently misses it.

---

## 9. Index and constraint summary

Measured from a freshly migrated database at head `0018_bank_and_appearance` —
the 72 contract tables carry **291 indexes, 174 foreign keys, 893 check
constraints and 17 unique constraints**. (Two tables beyond this contract's
72 exist in the database: `audit_chain_state`, an internal table from
migration `0011`, and `alembic_version`, which is Alembic's own. The live
database therefore holds **293 indexes** and **893 check constraints**.)

The categories are:

| Kind | Count | Purpose |
|---|---|---|
| Primary keys | 72 | `id UUID` on every contract table |
| Foreign keys | 174 | Every FK is indexed; unindexed FKs slow joins and cascade checks |
| Unique constraints | 17 | Business codes, idempotency keys, natural keys |
| Named indexes (`ix_*`) | 152 | Reporting (`created_at DESC`, `business_date DESC`, category+date composites), search (GIN on `medicines.search_text`, the barcode exact lookup), partial (active/undeleted rows, open sessions, active batches by expiry, the one default bank account), and the append-only tables' partial uniqueness |
| Unique-constraint indexes (`uq_*`) | 67 | The backing index of a `UNIQUE` constraint, including the partial unique ones |
| Check constraints | 893 | Enumerations, non-negative amounts, positive quantities, date ordering, `include_phi` |

The index rows add up exactly: 152 named + 67 unique-constraint + 72
primary-key = **291** indexes on the 72 contract tables. Of the 152 named
indexes, **33 are partial** — the ones that scope to active, undeleted
or open rows — and **one is a GIN** index, on `medicines.search_text`.

**The check-constraint count is high because the rules are stated in the
schema.** A `NUMERIC(14,2)` money column carries several checks — not
null, not negative — and a status column carries an enumeration. The
count is a measure of how much of the domain the database itself
enforces, not a defect: the rule lives in the schema rather than in the
application, which is where the project wants it.

**The figures are measured, not declared.** They come from
`information_schema` and `pg_indexes` against a scratch database
migrated to head, never from the long-lived test database — which
carries residue from committed test writes and would answer with
something else. SQLAlchemy's *metadata* is a different number again
(it counts what the models declare, not what the migrations created),
and the two must not be confused.

**Every check constraint that encodes a domain rule is listed in its table's
notes.** The ones that matter most:

| Constraint | Table | Rule |
|---|---|---|
| `quantity_on_hand >= 0` | `stock_levels` | Negative stock impossible |
| `quantity_after = quantity_before + quantity_delta` | `stock_movements` | The ledger is arithmetically consistent |
| `receipt_quantity <= quantity` | `purchase_order_items` | Cannot receive more than ordered |
| `restock_quantity <= quantity` | `sale_return_items`, `purchase_return_items` | Cannot restock more than returned |
| `max_discount_percent >= discount_percent` | `customer_groups` | The cap is above the automatic discount |
| `rate BETWEEN 0 AND 1` | `tax_rules`, `sale_items.tax_rate_snapshot` | Rates are ratios |
| `NOT (is_cash AND is_credit)` | `payment_methods` | A tender is not both |
| `include_phi = false` unless permitted | `device_data_scopes` | Clinical data never syncs offline |
| `status IN (...)` | every status column | Stable lowercase codes only |

---

## 10. Relationship map

```
pharmacy_profile (1)          business_settings (1)
appearance_settings (1)       bank_accounts (many)
number_sequences (many)       locations (many)
tax_rules ──┬── medicines ────┤
             │                 │
             └── sale_items ──┤
payment_methods ── sale_payments
                             │
categories ─┐                │
brands ────┐│                │
units ─────┼── medicines ───┼── medicine_batches ─── stock_levels
forms ─────┤      │          │         │                   │
manufacturers ┘  │          │         │                   │
             medicine_barcodes        │              stock_movements (APPEND-ONLY)
             medicine_unit_conversions│
                                    │
suppliers ─── purchases ─── purchase_items
    │            │
    └── purchase_orders ─── purchase_order_items
             │
        goods_receipts ─── goods_receipt_items ──→ CREATES medicine_batches
             │
        purchase_returns ─── purchase_return_items

customers ─── customer_transactions (APPEND-ONLY)
    │
    └── sales ─── sale_items ─── sale_payments
                  │                 │
                  ├── sale_returns ─── sale_return_items
                  ├── quotations ─── quotation_items
                  └── dispensings ─── dispensing_items
                            │
                     prescriptions ─── prescription_items
                            │
                     prescription_attachments

cash_registers ─── cash_register_sessions ─── cash_movements
staff_members ─── staff_roles ─── roles ─── role_permissions ─── permissions
staff_members ─── staff_sessions / login_attempts / staff_2fa / security_events
staff_members ─── notifications ─── notification_recipients

devices ─── sync_operations / sync_cursors / device_data_scopes
audit_logs ─── (actor_id → staff_members)

stock_adjustments ─── stock_adjustment_items
stock_transfers ─── stock_transfer_items
stock_counts ─── stock_count_items
expenses / income_entries ─── financial_transactions (register over sources)
```

---

## 11. What this plan deliberately excludes

| Excluded | Reason |
|---|---|
| Cart and held-sale tables | Transient client state; a held sale is not a sale until committed |
| `sale.payment_status` as an editable field | Derived from `SUM(sale_payments.amount)`; stored for query speed, recomputed on write |
| `customers.current_balance` | Derived from `customer_transactions`; never edited |
| `medicine_batches.is_expired` | Expiry is computed from `expiry_date`; a nightly job only marks the cached `status` |
| Report tables and materialised views | Reports read the transaction tables directly. No view or cache is needed at pilot scale — Phase 7's seven reports are computed queries |
| A per-permission-role join | `role_permissions` is the join; a third table adds nothing |
| Attachment file bytes | Stored on disk outside the web root; only metadata is in PostgreSQL |
| A queue or event table | The spec forbids adding Redis/Celery for their own sake. Scheduled work lives in `app/workers/` |
| Multi-tenant tables | A single pharmacy. `locations` covers the one variation the spec allows |

---

## 12. Next step

Phase 1 of the roadmap. The order of work — **all done**:

1. ~~Populate `backend/requirements.txt` (currently empty).~~ **Done.**
2. ~~Rewrite `backend/app/config.py` — JWT-based config becomes opaque
   server-side sessions, and the committed secret is regenerated (F-124).~~
   **Done.**
3. ~~Create the Phase 1 models in `backend/app/models/` — `number_sequences`,
   `locations`, `business_settings`, `pharmacy_profile`, `audit_logs`.~~
   **Done**, except `audit_logs`: it foreign-keys `staff_members` and
   `devices`, so it moves to Phase 2 with the tables it references rather
   than shipping without them.
4. ~~**Import every new model in `backend/alembic/env.py`** — autogenerate
   silently misses models it cannot see.~~ **Done.**
5. ~~Generate and run the first Alembic migration against PostgreSQL 16.~~
   **Done** — `0001_initial_schema`.
6. ~~Write the idempotent seed for the Phase 1 tables plus the reference
   data.~~ **Done** — one pharmacy profile, one business settings row, one
   default location and eighteen number sequences, per §6.
7. ~~Prove the migration runs on a clean database **and** from the previous
   schema version.~~ **Done** — upgrade, downgrade to base and upgrade again
   run in CI against a `postgres:16` service container.

The checkout transaction in §5 of the spec is the shape the Phase 4 tables are
built for. Everything in the Sales and Stock groups is designed around it, and
it is the reason `stock_levels`, `stock_movements`, `sale_items` and
`number_sequences` are the four tables that must be right first.

### The companion documents

This plan is the **source of truth** for the schema. Two companion documents
describe it:

| Document | What it is | How it is kept in step |
|---|---|---|
| `docs/database-erd.html` | The interactive entity relationship diagram — 72 tables, 993 columns, 174 foreign keys | Hand-maintained; the figures are the contract's |
| `docs/data-dictionary.md` | Every column, typed, constrained and described | Hand-maintained |

> **There is no generator.** An earlier revision of this plan described a
> `docs/_extract_erd.py` → `docs/_build_erd.py` → `docs/_build_dict.py`
> pipeline. Those scripts are not in the repository, so the "never edit the
> generated files directly" rule no longer applies — **all three documents are
> edited by hand**, and the figures in them must be re-measured against a
> migrated database whenever the schema changes.

The API contract lives in `docs/api-contracts.md`, which is written by hand
and points back here for what a response contains.
