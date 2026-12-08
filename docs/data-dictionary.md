# BunotiQ Pharmacy POS — Data Dictionary

**Version:** 1.1 · **Updated:** 8 December 2026

Every column of every table: its type, whether it is nullable, the
constraints it carries, the stable codes it accepts, and what it is for.

**Status:** contract, with the implementation state recorded per group in
§1.1. **Every contracted table is now built and migrated.** Phases 1–7,
the Phase 8 audit-integrity work, and Phase 9's Waves 4, 5, 6 and 7 — the
stock documents, the quotations, the notifications, the bank accounts and
the appearance settings — are all in the database at head
`0018_bank_and_appearance`.

**Source of truth:** `docs/database-planning.md` §3. This file is
**hand-maintained** — the generator it once described is not in the
repository — so the figures in it must be re-measured against a migrated
database whenever the schema changes. The visual companion is
`docs/database-erd.html`.

---

## 1. Contents

**72 tables · 993 columns · 174 foreign keys** in 11 groups.

### 1.1 What is built

The figures above are the **contract**: every table the product needs.
Every contracted table is now built. This table says which migration
built each group.

| Group | Tables | Contracted | Built | Migration |
|---|---:|---:|---:|---|
| Config | 8 | 8 | **8** | `0001`; `bank_accounts` and `appearance_settings` are `0018` — Phase 9 Wave 7 |
| Access | 9 | 9 | **9** | `0002`, `0004` |
| Catalogue | 8 | 8 | **8** | `0003` |
| Purchasing | 9 | 9 | **9** | `0008` — Phase 6 |
| Stock | 9 | 9 | **9** | `0003`; the 6 adjustment/transfer/count tables are `0014` — Phase 9 Wave 4 |
| Customers | 3 | 3 | **3** | `0004` |
| Sales | 7 | 7 | **7** | `0005`; `quotations` and `quotation_items` are `0015` — Phase 9 Wave 5 |
| Prescriptions | 4 | 4 | **4** | `0008` — Phase 6 |
| Finance | 6 | 6 | **6** | `0005`, `0009` — Phase 7 |
| Notifications | 2 | 2 | **2** | `0016` — Phase 9 Wave 6 |
| Devices & audit | 7 | 7 | **7** | `0002`, `0007`, `0008` |
| **Total** | **72** | **72** | **72** | head `0018` |

**Every contracted table is now built.** The last pair — `bank_accounts`
and `appearance_settings` — arrived with migration
`0018_bank_and_appearance.py` in Phase 9 Wave 7.

The **built** figures, measured from a freshly migrated database at head
`0018_bank_and_appearance`, are **74 tables · 998 columns · 174 foreign
keys**. The two tables that are in the database but not in the contract's
72 are `audit_chain_state` — migration `0011`'s hash-chain anchor, which is
internal — and `alembic_version`, which is Alembic's own bookkeeping.

### 1.2 Groups

| Group | Tables | Columns | Foreign keys |
|---|---:|---:|---:|
| [Config](#config) | 8 | 104 | 2 |
| [Access](#access) | 9 | 82 | 14 |
| [Catalogue](#catalogue) | 8 | 89 | 13 |
| [Purchasing](#purchasing) | 9 | 155 | 35 |
| [Stock](#stock) | 9 | 122 | 32 |
| [Customers](#customers) | 3 | 42 | 4 |
| [Sales](#sales) | 7 | 144 | 33 |
| [Prescriptions](#prescriptions) | 4 | 58 | 14 |
| [Finance](#finance) | 6 | 88 | 15 |
| [Notifications](#notifications) | 2 | 21 | 2 |
| [Devices & audit](#devices-audit) | 7 | 88 | 10 |
| **Total** | **72** | **993** | **174** |

Per-group table index:

- **Config** — `pharmacy_profile`, `business_settings`, `tax_rules`, `payment_methods`, `number_sequences`, `locations`, `bank_accounts`, `appearance_settings`
- **Access** — `staff_members`, `roles`, `permissions`, `staff_roles`, `role_permissions`, `staff_sessions`, `login_attempts`, `staff_2fa`, `staff_password_resets`
- **Catalogue** — `categories`, `brands`, `units`, `medicine_forms`, `manufacturers`, `medicines`, `medicine_barcodes`, `medicine_unit_conversions`
- **Purchasing** — `suppliers`, `purchase_orders`, `purchase_order_items`, `purchases`, `purchase_items`, `goods_receipts`, `goods_receipt_items`, `purchase_returns`, `purchase_return_items`
- **Stock** — `medicine_batches`, `stock_levels`, `stock_movements`, `stock_adjustments`, `stock_adjustment_items`, `stock_transfers`, `stock_transfer_items`, `stock_counts`, `stock_count_items`
- **Customers** — `customer_groups`, `customers`, `customer_transactions`
- **Sales** — `sales`, `sale_items`, `sale_payments`, `sale_returns`, `sale_return_items`, `quotations`, `quotation_items`
- **Prescriptions** — `prescriptions`, `prescription_items`, `dispensings`, `dispensing_items`
- **Finance** — `cash_registers`, `cash_register_sessions`, `cash_movements`, `expenses`, `income_entries`, `financial_transactions`
- **Notifications** — `notifications`, `notification_recipients`
- **Devices & audit** — `devices`, `sync_operations`, `sync_cursors`, `device_data_scopes`, `audit_logs`, `security_events`, `prescription_attachments`

---

## 2. How to read this dictionary

### 2.1 Column table columns

| Column | Meaning |
|---|---|
| **Column** | The column name in the database |
| **Type** | The SQL type, exactly as it will be declared |
| **Null** | Whether the column accepts `NULL` |
| **Constraints** | Key, uniqueness, nullability, indexing, immutability, default |
| **Values** | The stable codes the column accepts, where it is an enumeration |
| **Purpose** | What the column is for, in one line |

### 2.2 Constraint vocabulary

| Token | Meaning |
|---|---|
| `PK` | Primary key |
| `UNIQUE` | Unique constraint, enforced by the database |
| `REFERENCES` | Foreign key to the named table and column |
| `NOT NULL` | The column must carry a value |
| `NULLABLE` | The column may be empty |
| `INDEXED` | Backed by a B-tree index |
| `APPEND-ONLY` | `UPDATE` and `DELETE` revoked from the application role |
| `IMMUTABLE ONCE POSTED` | Edits are refused; a correction is a reversal row |
| `REQUIRED` | Required by the domain, validated server-side |
| `DEFAULT` | The value the column carries when omitted |

### 2.3 Global rules that apply to every column

These are not repeated per table.

| Rule | Detail |
|---|---|
| Primary key | `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` on every table |
| Timestamps | `created_at`, `updated_at` — `TIMESTAMPTZ`, UTC, `now()` at insert |
| Money | `NUMERIC(14,2)` — never `float`, in the database, Python or TypeScript |
| Rates | `NUMERIC(7,4)` — ratios, so `0.1500` is 15% |
| Quantities | `NUMERIC(14,3)` — fractional stock units |
| Business dates | `DATE` — an `Asia/Dhaka` calendar day, never a timestamp |
| Enumerations | `VARCHAR(n)` plus `CHECK (col IN (...))` — stable lowercase codes |
| Booleans | `BOOLEAN NOT NULL` with an explicit default — never `NULL` |
| Soft delete | `deleted_at TIMESTAMPTZ NULL` on catalogue tables only. Financial tables are never soft-deleted |
| Offline rows | The client supplies the UUID for a row it created offline; the server accepts it |

---

## 3. Config

Configuration the pharmacy owns. Small tables, read on nearly every request, never hard-deleted.

Single-row table holding the identity that appears on receipts and invoices.

### 3.1 `pharmacy_profile`

18 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `pharmacy_name` | `VARCHAR(200)` | No | NOT NULL · REQUIRED |  | Legal or trading name printed on the receipt |
| `trade_name` | `VARCHAR(200)` | Yes | NULLABLE |  | Alternative display name, if any |
| `address_line1` | `VARCHAR(200)` | Yes | NULLABLE |  | Street address |
| `address_line2` | `VARCHAR(200)` | Yes | NULLABLE |  | Second address line |
| `area` | `VARCHAR(120)` | Yes | NULLABLE |  | Area or neighbourhood |
| `city` | `VARCHAR(120)` | Yes | NULLABLE |  | City |
| `postal_code` | `VARCHAR(20)` | Yes | NULLABLE |  | Postal code |
| `country_code` | `CHAR(2)` | No | NOT NULL · DEFAULT 'BD' |  | ISO country code |
| `phone` | `VARCHAR(30)` | Yes | NULLABLE |  | Primary contact number |
| `email` | `VARCHAR(255)` | Yes | NULLABLE |  | Contact email |
| `license_number` | `VARCHAR(100)` | Yes | NULLABLE |  | Pharmacy licence number |
| `logo_url` | `VARCHAR(500)` | Yes | NULLABLE |  | Logo path served outside the public root |
| `owner_name` | `VARCHAR(200)` | Yes | NULLABLE |  | Proprietor name for the receipt footer |
| `owner_signature_url` | `VARCHAR(500)` | Yes | NULLABLE |  | Pharmacist signature image path |
| `nid_number` | `VARCHAR(50)` | Yes | NULLABLE |  | Owner identity number — never exposed in list responses |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (pharmacy_name) — only one profile row is permitted.

**Notes:** Exactly one row, seeded by the migration. nid_number is PII and is excluded from every default response schema.

**Served by** `GET /api/v1/settings/pharmacy` and
`PATCH /api/v1/settings/pharmacy` (§12.3 of the API contract), under
`settings.general_settings`. The **response** schema
(`PharmacyProfileResponse`) names every column above **except
`nid_number`**, and the **request** schema (`PharmacyProfileUpdate`)
accepts every editable column **except `nid_number` and the two
timestamps** — the owner's national ID is not the shop's to type in from a
settings screen, and the row's own `id`, `created_at` and `updated_at`
are the server's.

The request schema is `extra="forbid"`, so an unknown field — a **typo**
like `licence_number` for `license_number`, or `nid_number` itself — is a
`422 validation.failed` at the edge rather than being silently dropped.
Pydantic ignores unknown fields by default, and a silently-dropped field
is the worst outcome available: the caller is told the change was applied
and it was not.

---

Single-row table for business identity, currency, timezone and invoice format.

### 3.2 `business_settings`

26 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `business_name` | `VARCHAR(200)` | No | NOT NULL |  | Registered business name |
| `business_type` | `VARCHAR(60)` | Yes | NULLABLE |  | e.g. pharmacy, drug_store |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | ISO currency. Only BDT in v1 |
| `currency_symbol` | `VARCHAR(10)` | No | NOT NULL · DEFAULT '৳' |  | Display symbol |
| `timezone` | `VARCHAR(64)` | No | NOT NULL · DEFAULT 'Asia/Dhaka' |  | Business timezone. All DATE values use it |
| `locale` | `VARCHAR(10)` | No | NOT NULL · DEFAULT 'en' |  | Default UI locale |
| `invoice_prefix` | `VARCHAR(10)` | No | NOT NULL · DEFAULT 'PH' |  | Sale invoice prefix, e.g. PH2601-0001 |
| `invoice_number_format` | `VARCHAR(40)` | No | NOT NULL · DEFAULT '{PREFIX}{YYMM}-{NNNN}' |  | Pattern for sale numbers |
| `fiscal_year_start_month` | `SMALLINT` | No | NOT NULL · DEFAULT 1 |  | Month that opens the financial year |
| `rounding_rule` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'nearest_0.01' |  | Applied once, after invoice discount |
| `rounding_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Difference created by rounding, recorded per sale |
| `default_credit_limit` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Fallback per-customer credit ceiling |
| `allow_negative_stock` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Stays false. DEC-1 chose bounded allowance, which prevents overselling without ever permitting negative stock |
| `receipt_footer` | `TEXT` | Yes | NULLABLE |  | Free-text footer line on receipts |
| `receipt_terms` | `TEXT` | Yes | NULLABLE |  | Return / exchange terms printed on receipts |
| `paper_size` | `VARCHAR(16)` | No | NOT NULL · DEFAULT 'thermal-80' · CHECK | `thermal-80` · `thermal-58` · `a4` · `letter` | The paper the receipt prints on. The CHECK means a bad value cannot be written by a migration, a console, or a hand-edited row |
| `receipt_show_logo` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Print the shop's logo on the receipt |
| `receipt_show_tax_breakdown` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Print the tax lines on the receipt |
| `receipt_show_discount_lines` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Print the discount lines on the receipt |
| `receipt_show_signature` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Print the pharmacist's signature on the receipt |
| `receipt_auto_print` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Print the receipt by itself when a sale is posted |
| `low_stock_alert_enabled` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Drives the low-stock worker |
| `expiry_alert_days` | `INTEGER` | No | NOT NULL · DEFAULT 90 |  | Near-expiry window for notifications |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (business_name).

**Notes:** allow_negative_stock exists so the *decision* is recorded, but the database-level CHECK (quantity_on_hand >= 0) still fires. Flipping it to true requires an authorised policy and a migration, not a settings edit.

**The receipt's paper and its contents live on this row**, not on a settings
screen of their own. One row, read by everything — a second copy of the
paper size somewhere else is a second copy that will disagree with the
printer. The server sends these six fields with the receipt payload, so
the client is never deciding what the paper looks like.

---

Tax configuration resolved at pricing time. Resolved **server-side only**.

### 3.3 `tax_rules`

14 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | Short tax code, e.g. VAT, EXEMPT |
| `name` | `VARCHAR(120)` | No | NOT NULL |  | Display name for settings screens |
| `rate` | `NUMERIC(7,4)` | No | NOT NULL · REQUIRED |  | Tax rate as a ratio. 0.1500 = 15% |
| `tax_type` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'sales' | `sales` · `exempt` · `purchase` |  |
| `tax_included_in_price` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | true when the shelf price already contains the tax |
| `applies_to_medicine_category_id` | `UUID` | Yes | REFERENCES `categories`(`id`) · NULLABLE |  | Optional category scope |
| `is_default` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Default rate when no other rule matches |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `effective_from` | `DATE` | Yes | NULLABLE |  | Start of validity |
| `effective_to` | `DATE` | Yes | NULLABLE |  | End of validity. NULL = open-ended |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Author of the rule |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (rate >= 0 AND rate <= 1); CHECK (tax_type IN ('sales','exempt','purchase')); CHECK (effective_to IS NULL OR effective_to >= effective_from).

**Indexes:** IDX (is_active, tax_type); partial UQ (code) WHERE is_active.

**References**

- → `applies_to_medicine_category_id` references `categories`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `medicines`.`tax_rule_id` references this table
- ← `sale_items`.`tax_rule_id` references this table

**Notes:** Tax resolves from this table server-side; the POS's old hardcoded `TAX_RATE = 0.1` is gone. The default rate must be confirmed with the pilot pharmacy (DEC-7) — the seed must not assume 10%. The table is **read and written** through `/api/v1/tax-rules` (see `docs/api-contracts.md` §12.2): a rule is **deactivated**, never deleted, and its `code` is immutable.

---

The tenders the pharmacy accepts. A method used on a posted sale is never deleted, only deactivated.

### 3.4 `payment_methods`

11 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | cash, card, mobile_banking, bank_transfer, store_credit |
| `name` | `VARCHAR(80)` | No | NOT NULL |  | Display name |
| `is_cash` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Cash methods post a cash_movement |
| `is_credit` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Store-credit tender, bounded by customer balance |
| `requires_reference` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Reference number mandatory (card auth code, MFS txn ID) |
| `is_online` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether the tender settles electronically |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order in the payment stage |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (NOT (is_cash AND is_credit)) — a tender is either cash or credit, never both.

**Indexes:** UQ (code).

**References**

- ← `expenses`.`payment_method_id` references this table
- ← `financial_transactions`.`payment_method_id` references this table
- ← `income_entries`.`payment_method_id` references this table
- ← `sale_payments`.`payment_method_id` references this table
- ← `sale_returns`.`refund_method_id` references this table

**Notes:** "Online" and "Mixed" appear in existing frontend transaction data but are not configured methods. "Mixed" is a *derived display value* for a sale with more than one tender — it has no row here and must not be seeded.

---

Server-side allocator for every business number. Allocated inside the transaction that creates the document.

### 3.5 `number_sequences`

11 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `sequence_key` | `VARCHAR(60)` | No | UNIQUE · NOT NULL · INDEXED |  | Sequence name, e.g. sale, purchase, prescription |
| `prefix` | `VARCHAR(20)` | No | NOT NULL |  | Literal prefix, e.g. PUR- |
| `period_format` | `VARCHAR(20)` | No | NOT NULL |  | year ({YYYY}) or yearmonth ({YYMM}) |
| `current_value` | `BIGINT` | No | NOT NULL · DEFAULT 0 |  | Last number issued in the current period |
| `period_key` | `VARCHAR(10)` | No | NOT NULL · DEFAULT '' |  | Current period, e.g. 2026 or 2601. Reset to '' to start a new period |
| `next_value` | `BIGINT` | No | NOT NULL · DEFAULT 1 |  | Next number to issue |
| `padding_width` | `SMALLINT` | No | NOT NULL · DEFAULT 4 |  | Zero-padding width for {NNNN} |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Whether the sequence issues numbers |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (next_value > 0); CHECK (padding_width BETWEEN 1 AND 12).

**Indexes:** UQ (sequence_key).

**Notes:** Allocation uses SELECT ... FOR UPDATE on the row. Two terminals never mint the same invoice number. The offline client never mints a number at all — it receives one after sync.

---

Stock locations. The schema supports many; the UI ships single-location (DEC-11).

### 3.6 `locations`

9 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(20)` | No | UNIQUE · NOT NULL |  | Short code, e.g. MAIN |
| `name` | `VARCHAR(120)` | No | NOT NULL |  | Location name |
| `type` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'store' | `store` · `warehouse` |  |
| `address` | `TEXT` | Yes | NULLABLE |  | Physical address |
| `is_default` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The location the POS uses by default |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (code); partial UQ (is_default) WHERE is_default.

**References**

- ← `cash_registers`.`location_id` references this table
- ← `goods_receipts`.`location_id` references this table
- ← `purchase_orders`.`location_id` references this table
- ← `purchases`.`location_id` references this table
- ← `quotations`.`location_id` references this table
- ← `sale_returns`.`location_id` references this table
- ← `sales`.`location_id` references this table
- ← `stock_adjustments`.`location_id` references this table
- ← `stock_counts`.`location_id` references this table
- ← `stock_levels`.`location_id` references this table
- ← `stock_movements`.`location_id` references this table
- ← `stock_transfers`.`from_location_id` references this table
- ← `stock_transfers`.`to_location_id` references this table

**Notes:** One location is seeded as the default. stock_levels is unique per (batch_id, location_id), so adding a second location later requires a stock distribution, not just a new row.

---

The shop's own banking details — the account customers pay into, and the account printed on an invoice.

### 3.7 `bank_accounts`

11 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `bank_name` | `VARCHAR(120)` | No | NOT NULL |  | The bank's name |
| `account_name` | `VARCHAR(200)` | No | NOT NULL |  | The name the account is held in |
| `account_number` | `VARCHAR(64)` | No | NOT NULL |  | The account number. **A string** — it may carry leading zeros, and a leading zero dropped by an integer round-trip is an account that no longer exists |
| `routing_number` | `VARCHAR(32)` | Yes | NULLABLE |  | The Bangladesh routing identifier. Optional: a shop may be paid into a wallet |
| `branch` | `VARCHAR(120)` | Yes | NULLABLE |  | The branch the account is held at |
| `is_default` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The account an invoice prints |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the account was retired. **The row survives** |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** partial UQ (is_default) WHERE is_default AND is_active AND deleted_at IS NULL; INDEX (is_active, deleted_at).

**Notes:** The table starts **empty** and the service never seeds a row — the shop's banking details are the owner's to type in, and a seeded account number would put a stranger's bank details on a pharmacy's invoice. An empty table is a valid answer. The partial unique index makes the same promise the service does: **one default at a time**, among the accounts that are still live, and a retired or deactivated account **releases** the default. **A delete is a soft delete** (`deleted_at` is set), because the bank details appear on an invoice and an invoice is paper that has already been handed to a customer — a hard delete would leave that paper pointing at an account that no longer exists (DEC-39). The **account number is redacted from the logs** (`REDACTED_KEYS` in `app/core/logging.py`) but is carried whole in the response, because the owner needs to read it back against the bank's own paper; it is **not** in the audit row.

---

Single-row table holding the shop's colour palette **override**.

### 3.8 `appearance_settings`

4 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK · UNIQUE |  | Row identity. The table is a singleton |
| `palette` | `JSONB` | No | NOT NULL · DEFAULT '{}' | CSS custom property name → hex colour | The override on top of the compiled-in palette |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Notes:** The row is **seeded by the migration** with an empty palette — the state every shop starts in, meaning the shop uses the application's own colours. The design system's colours are compiled into `frontend/src/app/globals.css` and **stay there**: the build must not depend on a database to be legible. What this row holds is what the shop has **changed**, and the frontend applies it as a CSS-variable override on the document. The palette is a **map**, not a column per colour, because the token list is the design system's and a field per colour would mean a contract change for every new colour it grows. The token set is **closed** and every value must be a hex colour — both are refused at the edge rather than stored, because a custom property set to a non-colour renders nothing at all and the screen falls back to whatever the browser decides.

---

## 4. Access

Authentication, sessions and the role/permission model. Every protected endpoint resolves permissions from this group server-side.

Staff accounts. A disabled member keeps their history but cannot authenticate.

### 4.1 `staff_members`

19 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_code` | `VARCHAR(20)` | No | UNIQUE · NOT NULL · INDEXED |  | Human-readable staff number |
| `full_name` | `VARCHAR(200)` | No | NOT NULL |  | Display name on receipts and audit |
| `email` | `VARCHAR(255)` | No | UNIQUE · NOT NULL · INDEXED |  | Login identifier |
| `username` | `VARCHAR(80)` | Yes | UNIQUE · NULLABLE |  | Alternate login identifier if configured |
| `phone` | `VARCHAR(30)` | Yes | NULLABLE |  | Contact number |
| `password_hash` | `VARCHAR(255)` | No | NOT NULL |  | Argon2id hash. Never returned by any endpoint |
| `password_changed_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Last change. Used to revoke sessions |
| `must_change_password` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Forces a reset at next login |
| `language` | `VARCHAR(10)` | No | NOT NULL · DEFAULT 'en' | `en` · `bn` | . Follows the member to another device |
| `status` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'active' | `active` · `inactive` · `disabled` |  |
| `is_owner` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The bootstrap owner. Cannot be demoted away entirely |
| `two_factor_enabled` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Mirrors staff_2fa for cheap reads |
| `notification_preferences` | `JSONB` | No | NOT NULL · DEFAULT '{}' |  | Per-member notification toggles (F-88) |
| `last_login_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Last successful login |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who created the account |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete. NULL for a live account |

**Constraints:** CHECK (status IN ('active','inactive','disabled')); CHECK (language IN ('en','bn')).

**Indexes:** UQ (email) WHERE deleted_at IS NULL; UQ (username) WHERE deleted_at IS NULL AND username IS NOT NULL; IDX (status).

**References**

- → `created_by` references `staff_members`(`id`)
- ← `audit_logs`.`actor_id` references this table
- ← `cash_movements`.`created_by` references this table
- ← `cash_register_sessions`.`closed_by` references this table
- ← `cash_register_sessions`.`opened_by` references this table
- ← `cash_register_sessions`.`reviewed_by` references this table
- ← `customer_transactions`.`created_by` references this table
- ← `customers`.`created_by` references this table
- ← `device_data_scopes`.`granted_by` references this table
- ← `device_data_scopes`.`staff_member_id` references this table
- ← `devices`.`approved_by` references this table
- ← `devices`.`registered_by` references this table
- ← `devices`.`revoked_by` references this table
- ← `dispensings`.`dispensed_by` references this table
- ← `expenses`.`created_by` references this table
- ← `goods_receipts`.`created_by` references this table
- ← `goods_receipts`.`posted_by` references this table
- ← `income_entries`.`created_by` references this table
- ← `login_attempts`.`staff_member_id` references this table
- ← `medicine_batches`.`created_by` references this table
- ← `medicines`.`created_by` references this table
- ← `notification_recipients`.`staff_member_id` references this table
- ← `prescription_attachments`.`uploaded_by` references this table
- ← `prescriptions`.`created_by` references this table
- ← `purchase_orders`.`approved_by` references this table
- ← `purchase_orders`.`created_by` references this table
- ← `purchase_returns`.`approved_by` references this table
- ← `purchase_returns`.`created_by` references this table
- ← `purchases`.`created_by` references this table
- ← `quotations`.`created_by` references this table
- ← `role_permissions`.`granted_by` references this table
- ← `sale_payments`.`created_by` references this table
- ← `sale_returns`.`approved_by` references this table
- ← `sale_returns`.`created_by` references this table
- ← `sales`.`created_by` references this table
- ← `security_events`.`actor_id` references this table
- ← `security_events`.`staff_member_id` references this table
- ← `staff_2fa`.`staff_member_id` references this table
- ← `staff_members`.`created_by` references this table
- ← `staff_roles`.`assigned_by` references this table
- ← `staff_roles`.`staff_member_id` references this table
- ← `staff_sessions`.`staff_member_id` references this table
- ← `stock_adjustments`.`approved_by` references this table
- ← `stock_adjustments`.`created_by` references this table
- ← `stock_counts`.`counted_by` references this table
- ← `stock_counts`.`posted_by` references this table
- ← `stock_movements`.`actor_id` references this table
- ← `stock_transfers`.`created_by` references this table
- ← `suppliers`.`created_by` references this table
- ← `tax_rules`.`created_by` references this table

**Notes:** password_hash never leaves the server. The bootstrap owner account is created through a runtime bootstrap flow — no hardcoded password in source control (F-84).

---

Role definitions. Five roles ship: `administrator`, `pharmacist`, `cashier`, `inventory-clerk`, `manager`.

### 4.2 `roles`

8 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `role_key` | `VARCHAR(50)` | No | UNIQUE · NOT NULL · INDEXED |  | Kebab-case key, e.g. inventory-clerk |
| `name` | `VARCHAR(120)` | No | NOT NULL |  | Display name |
| `description` | `TEXT` | Yes | NULLABLE |  | What the role is for |
| `is_system` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | System roles cannot be deleted |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (role_key).

**References**

- ← `role_permissions`.`role_id` references this table
- ← `staff_roles`.`role_id` references this table

**Notes:** role_key is the kebab-case id the server sends and the frontend sends back. The display label is a message-catalogue string, not a database value — the label changes with the UI language, the key does not.

---

The canonical permission catalogue. Seeded from `backend/app/core/permissions.py`, which is the only source of truth (DEC-34).

### 4.3 `permissions`

7 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `permission_key` | `VARCHAR(80)` | No | UNIQUE · NOT NULL · INDEXED |  | e.g. sales.discount.apply |
| `group_key` | `VARCHAR(50)` | No | NOT NULL · INDEXED |  | Group, e.g. sales, prescriptions |
| `label` | `VARCHAR(120)` | No | NOT NULL |  | English label for the settings screen |
| `description` | `TEXT` | Yes | NULLABLE |  | What the permission allows |
| `is_sensitive` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Sensitive permissions are audited on grant and revoke |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Indexes:** UQ (permission_key); IDX (group_key).

**References**

- ← `role_permissions`.`permission_id` references this table

**Notes:** The catalogue is **70 permissions in 15 groups** after the corrections in spec §6, the Phase 5 sync permissions, the Phase 8 audit-integrity, device-revocation and session-binding permissions and Wave 6's `notifications.view`: inventory 9, sales 10, purchases 5, customers 5, finance 5, reports 7, settings 6, prescriptions 6, sync 4, dashboard 1, stock 4, devices 3, audit_logs 2, notifications 2 and help 1 — 70 in all. The 15 groups are inventory, sales, purchases, customers, finance, reports, settings, prescriptions, sync, dashboard, stock, devices, audit_logs, notifications and help. The canonical catalogue is `backend/app/core/permissions.py`; the seed reads it, and the Administrator role is seeded with **every** permission in this table. A typo in permission_key creates a silently unreachable permission, so the seed validates every key against the catalogue and fails the migration on a mismatch.

**The four sync permissions.** `sync.push` (push the outbox), `sync.pull` (pull the changes), `sync.view_conflicts` (read the conflict list) and `sync.resolve_conflicts` (retry or discard a conflicted operation). The last two are **separate** on purpose: reading a conflict is a supervisor's job, and resolving one — which may discard an operation the server has already seen — is a stricter one.

---

Join table assigning roles to staff members.

### 4.4 `staff_roles`

5 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_member_id` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The staff member |
| `role_id` | `UUID` | No | REFERENCES `roles`(`id`) · NOT NULL |  | The role |
| `assigned_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who granted it |
| `assigned_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Grant time |

**Indexes:** UQ (staff_member_id, role_id); IDX (role_id).

**References**

- → `staff_member_id` references `staff_members`(`id`)
- → `role_id` references `roles`(`id`)
- → `assigned_by` references `staff_members`(`id`)

**Notes:** Changing a role revokes the member's sessions (F-03).

---

Join table granting permissions to roles.

### 4.5 `role_permissions`

5 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `role_id` | `UUID` | No | REFERENCES `roles`(`id`) · NOT NULL |  | The role |
| `permission_id` | `UUID` | No | REFERENCES `permissions`(`id`) · NOT NULL |  | The permission |
| `granted_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who granted it |
| `granted_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Grant time |

**Indexes:** UQ (role_id, permission_id); IDX (permission_id).

**References**

- → `role_id` references `roles`(`id`)
- → `permission_id` references `permissions`(`id`)
- → `granted_by` references `staff_members`(`id`)

**Notes:** A toggle takes effect on the next request, not after re-login (F-83). Every grant and revoke writes an audit_logs row.

---

Opaque server-side sessions. The stored value is a **hash**, never the raw token.

### 4.6 `staff_sessions`

13 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_member_id` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Session owner |
| `token_hash` | `VARCHAR(128)` | No | UNIQUE · NOT NULL · INDEXED |  | SHA-256 hash of the session token |
| `issued_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Issue time |
| `last_seen_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last activity. Drives the inactivity timeout |
| `expires_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Absolute expiry |
| `rotated_from_id` | `UUID` | Yes | REFERENCES `staff_sessions`(`id`) · NULLABLE |  | Previous session, for rotation lineage |
| `ip_address` | `INET` | Yes | NULLABLE |  | Client IP. Personal data |
| `user_agent` | `TEXT` | Yes | NULLABLE |  | Client user agent. Personal data |
| `device_id` | `UUID` | Yes | REFERENCES `devices`(`id`) · NULLABLE |  | The registered terminal this session is bound to, if any |
| `revoked_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Revocation time. NULL = live session |
| `revoked_reason` | `VARCHAR(80)` | Yes | NULLABLE |  | logout, role_change, password_change, disabled, admin_revoked, device_revoked |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (expires_at > issued_at).

**Indexes:** UQ (token_hash); IDX (staff_member_id); IDX (expires_at) for the cleanup worker.

**References**

- → `staff_member_id` references `staff_members`(`id`)
- → `rotated_from_id` references `staff_sessions`(`id`)
- → `device_id` references `devices`(`id`)
- ← `staff_sessions`.`rotated_from_id` references this table

**Notes:** The session id rotates on login and on privilege change. Inactivity timeout default 30 minutes (server-side, not a cookie lifetime). Logout deletes the row — clearing a cookie is not logout.

`device_id` is written on the **first sync through a device** and is kept
thereafter: a session bound to one terminal may not sync through another
(`403 sync.device_mismatch`). The binding is what makes a device revocation
meaningful — revoking a device revokes the live sessions bound to it, with
`revoked_reason = device_revoked`. Without the binding, a stolen terminal's
sessions were never the device's sessions, and the revocation swept nothing.
See api-contracts §2.11.5.

---

Every login attempt, successful or not. Feeds rate limiting and the security log.

### 4.7 `login_attempts`

8 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_member_id` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | NULL for an unknown identifier |
| `identifier` | `VARCHAR(255)` | No | NOT NULL |  | The email or username that was submitted |
| `outcome` | `VARCHAR(20)` | No | NOT NULL | `success` · `invalid_credentials` · `locked` · `unknown_user` · `two_factor_required` · `inactive` |  |
| `ip_address` | `INET` | Yes | NULLABLE |  | Client IP |
| `user_agent` | `TEXT` | Yes | NULLABLE |  | Client user agent |
| `device_id` | `UUID` | Yes | REFERENCES `devices`(`id`) · NULLABLE |  | Terminal |
| `attempted_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Attempt time |

**Constraints:** CHECK (outcome IN ('success','invalid_credentials','locked','unknown_user','two_factor_required','inactive')).

**Indexes:** IDX (identifier, attempted_at DESC); IDX (ip_address, attempted_at DESC).

**References**

- → `staff_member_id` references `staff_members`(`id`)
- → `device_id` references `devices`(`id`)

**Notes:** The response for a wrong password and an unknown user is identical — the distinction here is for the owner, not the attacker. Rate limit 5 attempts by default; backoff, never a permanent lockout that locks the owner out of a local install.

---

TOTP enrolment. The secret is stored encrypted at rest.

### 4.8 `staff_2fa`

11 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_member_id` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Enrolment owner |
| `secret_encrypted` | `TEXT` | No | NOT NULL |  | Encrypted TOTP secret |
| `algorithm` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'SHA1' |  | TOTP algorithm |
| `digits` | `SMALLINT` | No | NOT NULL · DEFAULT 6 |  | Code length |
| `period_seconds` | `SMALLINT` | No | NOT NULL · DEFAULT 30 |  | Time step |
| `is_enabled` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Activated after a successful verify |
| `recovery_codes_hash` | `TEXT` | Yes | NULLABLE |  | Hashed single-use recovery codes |
| `confirmed_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When enrolment was verified |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (staff_member_id).

**References**

- → `staff_member_id` references `staff_members`(`id`)

**Notes:** 2FA is disabled by default and toggled per member from settings (F-06). secret_encrypted never appears in a response schema.

---

Password reset tokens. The stored value is a **hash**, never the raw token.

### 4.9 `staff_password_resets`

6 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `staff_member_id` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The member resetting |
| `token_hash` | `VARCHAR(128)` | No | UNIQUE · NOT NULL · INDEXED |  | SHA-256 hash of the reset token |
| `expires_at` | `TIMESTAMPTZ` | No | NOT NULL |  | 30 minutes after issue |
| `used_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the token was spent. NULL = unused |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Indexes:** UQ (token_hash).

**References**

- → `staff_member_id` references `staff_members`(`id`)

**Notes:** The token is **single-use** — spending it sets `used_at` and
revokes every session the member holds. There is no SMTP in v1, so the raw
token is collected through the CLI (`python -m app.cli issue-reset-token`)
rather than emailed. `POST /auth/password/forgot` always answers `200`,
whether or not the account exists, so the endpoint cannot be used to
enumerate accounts (api-contracts §2.4).

---

## 5. Catalogue

Reference data and the medicine master. Read-heavy; soft-deleted rather than removed.

Medicine categories. The frontend currently lists 6 of the 10 seeded categories in its dropdown — the API must serve all of them.

### 5.1 `categories`

10 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short code, e.g. ANALGESIC |
| `name` | `VARCHAR(120)` | No | NOT NULL · INDEXED |  | Display name |
| `parent_id` | `UUID` | Yes | REFERENCES `categories`(`id`) · NULLABLE |  | Optional parent for a hierarchy |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `description` | `TEXT` | Yes | NULLABLE |  | Notes |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (code); IDX (name); IDX (parent_id).

**References**

- → `parent_id` references `categories`(`id`)
- ← `categories`.`parent_id` references this table
- ← `medicines`.`category_id` references this table
- ← `tax_rules`.`applies_to_medicine_category_id` references this table

**Notes:** 10 categories are seeded. Rows are soft-deleted, never dropped — historical sale lines snapshot the category name.

---

Product brands.

### 5.2 `brands`

8 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short brand code |
| `name` | `VARCHAR(120)` | No | NOT NULL · INDEXED |  | Display name |
| `country` | `VARCHAR(80)` | Yes | NULLABLE |  | Brand origin country |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (code); IDX (name).

**References**

- ← `medicines`.`brand_id` references this table

**Notes:** 6 brands are seeded. The POS search matches on brand name, so the name is indexed.

---

Units of measure.

### 5.3 `units`

10 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short unit code, e.g. PCS, BOX |
| `name` | `VARCHAR(80)` | No | NOT NULL |  | Display name, e.g. Piece |
| `base_unit` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether this is the countable base unit |
| `is_packaging` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Packaging unit, e.g. Box, Strip |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (code); IDX (name).

**References**

- ← `dispensing_items`.`unit_id` references this table
- ← `goods_receipt_items`.`unit_id` references this table
- ← `medicine_unit_conversions`.`from_unit_id` references this table
- ← `medicine_unit_conversions`.`to_unit_id` references this table
- ← `medicines`.`base_unit_id` references this table
- ← `medicines`.`sale_unit_id` references this table
- ← `prescription_items`.`unit_id` references this table
- ← `purchase_items`.`unit_id` references this table
- ← `purchase_order_items`.`unit_id` references this table
- ← `purchase_return_items`.`unit_id` references this table
- ← `quotation_items`.`unit_id` references this table
- ← `sale_items`.`unit_id` references this table
- ← `sale_return_items`.`unit_id` references this table
- ← `stock_transfer_items`.`unit_id` references this table

**Notes:** 8 units are seeded. Conversions are per medicine, never global — see medicine_unit_conversions.

---

Dosage forms — Tablet, Capsule, Syrup, Injection, Ointment.

### 5.4 `medicine_forms`

9 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short form code, e.g. TAB |
| `name` | `VARCHAR(80)` | No | NOT NULL |  | Display name |
| `is_unit_dispensed` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Whether the form is dispensed as countable units |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (code); IDX (name).

**References**

- ← `medicines`.`form_id` references this table

**Notes:** This table exists to break the naming collision. generic_name (INN, "Amoxicillin") and form_id (dosage form, "Capsule") are different things and must not share a field name. The POS currently binds generic to the dosage form; the inventory page binds it to the INN name (F-29).

---

Manufacturing companies.

### 5.5 `manufacturers`

8 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short manufacturer code |
| `name` | `VARCHAR(200)` | No | NOT NULL · INDEXED |  | Display name |
| `country` | `VARCHAR(80)` | Yes | NULLABLE |  | Country of manufacture |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (code); IDX (name).

**References**

- ← `medicine_batches`.`manufacturer_id` references this table
- ← `medicines`.`manufacturer_id` references this table

**Notes:** A batch references its manufacturer — the same medicine may be supplied by different manufacturers with different batch numbers.

---

The medicine master record. The centre of the catalogue.

### 5.6 `medicines`

26 columns · 8 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `medicine_code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | SKU, e.g. MED-0001. Server-minted |
| `name` | `VARCHAR(250)` | No | NOT NULL · INDEXED |  | Brand/trade name as printed on the pack |
| `generic_name` | `VARCHAR(250)` | Yes | NULLABLE · INDEXED |  | The INN name — "Amoxicillin". Never the dosage form |
| `strength` | `VARCHAR(60)` | Yes | NULLABLE |  | e.g. 500mg, 5mg/ml |
| `form_id` | `UUID` | Yes | REFERENCES `medicine_forms`(`id`) · NULLABLE |  | The dosage form — "Capsule". Never the INN name |
| `brand_id` | `UUID` | Yes | REFERENCES `brands`(`id`) · NULLABLE |  | Brand |
| `category_id` | `UUID` | Yes | REFERENCES `categories`(`id`) · NULLABLE |  | Category |
| `manufacturer_id` | `UUID` | Yes | REFERENCES `manufacturers`(`id`) · NULLABLE |  | Default manufacturer |
| `base_unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The countable base unit |
| `sale_unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit sold at the counter |
| `pack_size` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 1 |  | How many base units per sale unit |
| `requires_prescription` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Gate: cannot be sold without an attached prescription |
| `is_controlled` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Controlled substance flag |
| `is_narcotic` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Narcotic flag |
| `reorder_level` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Threshold for the low-stock alert. See the note below — this column **is** the definition of "low stock" |
| `default_purchase_price` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Fallback unit cost when a batch has none |
| `default_selling_price` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Fallback unit price when a batch has none |
| `default_mrp` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Maximum retail price |
| `tax_rule_id` | `UUID` | Yes | REFERENCES `tax_rules`(`id`) · NULLABLE |  | Default tax rule for this medicine |
| `search_text` | `TSVECTOR` | Yes | NULLABLE |  | Generated search vector for name, generic, SKU, brand |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Constraints:** CHECK (pack_size > 0); CHECK (default_purchase_price >= 0); CHECK (default_selling_price >= 0); CHECK (reorder_level >= 0).

**Indexes:** UQ (medicine_code) WHERE deleted_at IS NULL; IDX (name); IDX (generic_name); IDX (category_id); IDX (brand_id); IDX (is_active); GIN (search_text).

**References**

- → `form_id` references `medicine_forms`(`id`)
- → `brand_id` references `brands`(`id`)
- → `category_id` references `categories`(`id`)
- → `manufacturer_id` references `manufacturers`(`id`)
- → `base_unit_id` references `units`(`id`)
- → `sale_unit_id` references `units`(`id`)
- → `tax_rule_id` references `tax_rules`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `dispensing_items`.`medicine_id` references this table
- ← `goods_receipt_items`.`medicine_id` references this table
- ← `medicine_barcodes`.`medicine_id` references this table
- ← `medicine_batches`.`medicine_id` references this table
- ← `medicine_unit_conversions`.`medicine_id` references this table
- ← `prescription_items`.`medicine_id` references this table
- ← `purchase_items`.`medicine_id` references this table
- ← `purchase_order_items`.`medicine_id` references this table
- ← `purchase_return_items`.`medicine_id` references this table
- ← `quotation_items`.`medicine_id` references this table
- ← `sale_items`.`medicine_id` references this table
- ← `sale_return_items`.`medicine_id` references this table
- ← `stock_adjustment_items`.`medicine_id` references this table
- ← `stock_count_items`.`medicine_id` references this table
- ← `stock_transfer_items`.`medicine_id` references this table

**Notes:** The POS search must match name, generic name, SKU, barcode, brand and category (F-10). Today it matches three fields and not the barcode, while the UI tells the cashier *"A USB barcode scanner sends the code straight into this field."* The trigram/GIN index covers the text side; the barcode side is an exact unique lookup on medicine_barcodes.

**`reorder_level` is the definition of "low stock", and there is exactly one
definition of it.** The rule is:

```text
available <= reorder_level  OR  on_hand <= 0
```

where `available` and `on_hand` are the medicine's totals summed over
**every** batch and location — not one batch's figures. Both clauses are
needed: a medicine down to its reorder level needs reordering **now**,
and a medicine with nothing physically on hand needs reordering whatever
its reorder level says. The comparison is `<=`, not `<` — a medicine
sitting **exactly** at its reorder level is due to be reordered.

The rule is implemented **once**, in
`backend/app/services/stock_status_service.py`, and is read by the
dashboard's `low_stock_count`, by `GET /api/v1/medicines?stock_status=low`
and by `GET /api/v1/stock?stock_status=low` alike. A dashboard that says
"3" and a filter that returns 4 are the same defect wearing two
costumes, so there is one place the answer comes from. The two lists have
different **grains** — the medicine list is one line per medicine, the
stock list is one line per (batch, location) — and that difference is
documented in `docs/api-contracts.md` §3.1 and §4.1.

---

Multiple barcodes per medicine. A barcode is **unique server-wide**.

### 5.7 `medicine_barcodes`

9 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `barcode` | `VARCHAR(100)` | No | UNIQUE · NOT NULL · INDEXED |  | The barcode value. Unique across all medicines |
| `barcode_type` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'ean13' | `ean13` · `ean8` · `upc_a` · `code128` · `qr` |  |
| `is_primary` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The barcode printed on the pack |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (barcode) WHERE deleted_at IS NULL; IDX (medicine_id).

**References**

- → `medicine_id` references `medicines`(`id`)

**Notes:** The frontend's barcode SVG is decorative — FNV-1a + LCG bars that cannot be scanned (F-39). The server stores the real value; the UI must render the stored value or generate a genuinely scannable code.

---

Conversion factors between units, **per medicine**. Never a global table.

### 5.8 `medicine_unit_conversions`

9 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `from_unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit being converted from |
| `to_unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit being converted to |
| `factor` | `NUMERIC(14,3)` | No | NOT NULL |  | How many to_unit per one from_unit |
| `is_purchase_unit` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The unit suppliers sell in |
| `is_sale_unit` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The unit the counter sells in |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (factor > 0); CHECK (from_unit_id <> to_unit_id).

**Indexes:** UQ (medicine_id, from_unit_id, to_unit_id); IDX (medicine_id).

**References**

- → `medicine_id` references `medicines`(`id`)
- → `from_unit_id` references `units`(`id`)
- → `to_unit_id` references `units`(`id`)

**Notes:** Cart validation rejects a line whose unit has no defined conversion for that medicine (spec §5.8).

---

## 6. Purchasing

The buy side: supplier, purchase order, purchase invoice, goods receipt, purchase return.

Supplier master.

### 6.1 `suppliers`

16 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `supplier_code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | SUP-{NNNN}. Server-minted |
| `name` | `VARCHAR(200)` | No | NOT NULL · INDEXED |  | Trading name |
| `legal_name` | `VARCHAR(200)` | Yes | NULLABLE |  | Registered name |
| `contact_person` | `VARCHAR(200)` | Yes | NULLABLE |  | Named contact |
| `phone` | `VARCHAR(30)` | Yes | NULLABLE |  | Contact number |
| `email` | `VARCHAR(255)` | Yes | NULLABLE |  | Contact email |
| `address` | `TEXT` | Yes | NULLABLE |  | Address |
| `license_number` | `VARCHAR(100)` | Yes | NULLABLE |  | Trade licence |
| `payment_terms_days` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Net payment days |
| `credit_limit` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Maximum outstanding payable |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Indexes:** UQ (supplier_code) WHERE deleted_at IS NULL; IDX (name).

**References**

- → `created_by` references `staff_members`(`id`)
- ← `goods_receipts`.`supplier_id` references this table
- ← `medicine_batches`.`supplier_id` references this table
- ← `purchase_orders`.`supplier_id` references this table
- ← `purchase_returns`.`supplier_id` references this table
- ← `purchases`.`supplier_id` references this table

**Notes:** Batch numbers are unique per (medicine, supplier) — a supplier reference therefore lives on the batch, not here.

---

PO header. Lifecycle `draft` → `pending_approval` → `approved` → `in_transit` → `received` → `cancelled`.

### 6.2 `purchase_orders`

17 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `po_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | PO-{YYYY}-{NNNN}. Server-minted |
| `supplier_id` | `UUID` | No | REFERENCES `suppliers`(`id`) · NOT NULL |  | The supplier |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Delivery location |
| `status` | `VARCHAR(30)` | No | NOT NULL · INDEXED · DEFAULT 'draft' |  | The lifecycle state |
| `order_date` | `DATE` | No | NOT NULL |  | Business date of the order |
| `expected_delivery_date` | `DATE` | Yes | NULLABLE |  | Expected arrival |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of line subtotals |
| `tax_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax amount |
| `total_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Grand total |
| `notes` | `TEXT` | Yes | NULLABLE |  | Free-text notes |
| `approved_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Approver |
| `approved_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Approval time |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('draft','pending_approval','approved','in_transit','received','cancelled')).

**Indexes:** UQ (po_number); IDX (supplier_id); IDX (status); IDX (created_at DESC).

**References**

- → `supplier_id` references `suppliers`(`id`)
- → `location_id` references `locations`(`id`)
- → `approved_by` references `staff_members`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `goods_receipts`.`purchase_order_id` references this table
- ← `purchase_order_items`.`purchase_order_id` references this table
- ← `purchases`.`purchase_order_id` references this table

**Notes:** Only an approved PO may be received against (F-41). Approval is permission-gated on purchases.approveOrders and writes an audit row.

---

PO lines. Editable while the PO is a draft.

### 6.3 `purchase_order_items`

15 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `purchase_order_id` | `UUID` | No | REFERENCES `purchase_orders`(`id`) · NOT NULL |  | Parent PO |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine ordered |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity ordered |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | Purchase unit |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL |  | Cost per unit |
| `discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Line discount rate |
| `tax_rate` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Tax rate applied |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax amount |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | quantity × unit_cost after discount, plus tax |
| `received_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity already received against this line |
| `notes` | `TEXT` | Yes | NULLABLE |  | Line notes |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (quantity > 0); CHECK (unit_cost >= 0); CHECK (received_quantity >= 0 AND received_quantity <= quantity).

**Indexes:** IDX (purchase_order_id); IDX (medicine_id).

**References**

- → `purchase_order_id` references `purchase_orders`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `unit_id` references `units`(`id`)

**Notes:** The PO modal currently has no line-item grid at all, which makes the Amount column and the GRN comparison unimplementable (F-42).

---

Purchase invoice header. Payment status and goods-receipt status are **independent axes**.

### 6.4 `purchases`

25 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `purchase_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | PUR-{YYYY}-{NNNN}. Server-minted |
| `supplier_id` | `UUID` | No | REFERENCES `suppliers`(`id`) · NOT NULL |  | The supplier |
| `purchase_order_id` | `UUID` | Yes | REFERENCES `purchase_orders`(`id`) · NULLABLE |  | The PO this purchase settles |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Receiving location |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'draft' | `draft` · `posted` · `partially_paid` · `paid` · `cancelled` |  |
| `payment_status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'unpaid' | `unpaid` · `partial` · `paid` · `refunded` | derived from payments |
| `goods_receipt_status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `partial` · `received` | derived from GRNs |
| `invoice_number` | `VARCHAR(60)` | Yes | NULLABLE · INDEXED |  | The supplier's own invoice number |
| `invoice_date` | `DATE` | Yes | NULLABLE |  | The supplier's invoice date |
| `purchase_date` | `DATE` | No | NOT NULL |  | Business date of the purchase |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of line subtotals |
| `discount_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Invoice-level discount |
| `tax_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax amount |
| `rounding_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Rounding difference |
| `total_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Grand total |
| `paid_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Amount paid so far |
| `balance_due` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Outstanding payable |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `posted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the purchase was posted |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('draft','posted','partially_paid','paid','cancelled')); CHECK (payment_status IN ('unpaid','partial','paid','refunded')); CHECK (goods_receipt_status IN ('pending','partial','received')); CHECK (total_amount >= 0); CHECK (balance_due >= 0).

**Indexes:** UQ (purchase_number); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (supplier_id); IDX (status); IDX (payment_status); IDX (created_at DESC).

**References**

- → `supplier_id` references `suppliers`(`id`)
- → `purchase_order_id` references `purchase_orders`(`id`)
- → `location_id` references `locations`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `goods_receipts`.`purchase_id` references this table
- ← `medicine_batches`.`purchase_id` references this table
- ← `purchase_items`.`purchase_id` references this table
- ← `purchase_returns`.`purchase_id` references this table

**Notes:** "Partial payment with Received goods is a valid combination" — the two status axes are separate columns precisely so this state is representable (F-45). The GRN table's "PO #" column currently holds PUR- values; the label is a frontend bug, and the schema keeps purchase_order_id and purchase_number distinct so the mistake cannot be made in the data.

---

Purchase lines.

### 6.5 `purchase_items`

20 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `purchase_id` | `UUID` | No | REFERENCES `purchases`(`id`) · NOT NULL |  | Parent purchase |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_number` | `VARCHAR(80)` | Yes | NULLABLE |  | The batch the supplier shipped |
| `expiry_date` | `DATE` | Yes | NULLABLE |  | The expiry the supplier declared |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity purchased |
| `received_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity actually received |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | Purchase unit |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL |  | Cost per unit |
| `selling_price` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Price to list the batch at |
| `mrp` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | MRP to record on the batch |
| `discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Line discount rate |
| `discount_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Line discount amount |
| `tax_rate` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Tax rate applied |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax amount |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | Line total |
| `medicine_name_snapshot` | `VARCHAR(250)` | No | NOT NULL |  | Name as it appeared at purchase time |
| `notes` | `TEXT` | Yes | NULLABLE |  | Line notes |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (unit_cost >= 0).

**Indexes:** IDX (purchase_id); IDX (medicine_id).

**References**

- → `purchase_id` references `purchases`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `unit_id` references `units`(`id`)
- ← `goods_receipt_items`.`purchase_item_id` references this table
- ← `purchase_return_items`.`purchase_item_id` references this table

**Notes:** medicine_name_snapshot keeps the printed purchase record readable after the medicine is renamed.

---

GRN header. Posting a GRN **creates the `medicine_batches` rows**.

### 6.6 `goods_receipts`

17 columns · 6 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `grn_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | GRN-{YYYY}-{NNNN}. Server-minted |
| `purchase_order_id` | `UUID` | Yes | REFERENCES `purchase_orders`(`id`) · NULLABLE |  | The PO received against |
| `purchase_id` | `UUID` | Yes | REFERENCES `purchases`(`id`) · NULLABLE |  | The purchase invoice |
| `supplier_id` | `UUID` | No | REFERENCES `suppliers`(`id`) · NOT NULL |  | The supplier |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Receiving location |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'draft' | `draft` · `posted` · `cancelled` |  |
| `receipt_date` | `DATE` | No | NOT NULL |  | Business date of receipt |
| `supplier_delivery_note_number` | `VARCHAR(60)` | Yes | NULLABLE |  | The supplier's delivery note reference |
| `total_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Sum of received quantities |
| `total_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of received value |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `posted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the GRN was posted |
| `posted_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who posted it |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('draft','posted','cancelled')).

**Indexes:** UQ (grn_number); IDX (purchase_order_id); IDX (purchase_id); IDX (status).

**References**

- → `purchase_order_id` references `purchase_orders`(`id`)
- → `purchase_id` references `purchases`(`id`)
- → `supplier_id` references `suppliers`(`id`)
- → `location_id` references `locations`(`id`)
- → `posted_by` references `staff_members`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `goods_receipt_items`.`goods_receipt_id` references this table

**Notes:** Posting is transactional — it inserts the GRN items, the medicine_batches, the stock_levels rows and the stock_movements together, or none of them.

---

GRN lines. Each posted line produces exactly one batch.

### 6.7 `goods_receipt_items`

16 columns · 5 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `goods_receipt_id` | `UUID` | No | REFERENCES `goods_receipts`(`id`) · NOT NULL |  | Parent GRN |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine received |
| `purchase_item_id` | `UUID` | Yes | REFERENCES `purchase_items`(`id`) · NULLABLE |  | The purchase line matched |
| `batch_number` | `VARCHAR(80)` | No | NOT NULL |  | The batch number on the pack |
| `manufacture_date` | `DATE` | Yes | NULLABLE |  | Manufacture date |
| `expiry_date` | `DATE` | No | NOT NULL |  | Expiry date. Drives FEFO ordering |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity received |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit received in |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL |  | Cost per unit, becomes the batch cost |
| `selling_price` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Batch selling price |
| `mrp` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Batch MRP |
| `manufactured_batch_id` | `UUID` | Yes | REFERENCES `medicine_batches`(`id`) · NULLABLE |  | The batch created on posting |
| `rejection_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity rejected on receipt |
| `notes` | `TEXT` | Yes | NULLABLE |  | Line notes |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (unit_cost >= 0); CHECK (expiry_date > manufacture_date) when manufacture_date is present.

**Indexes:** IDX (goods_receipt_id); IDX (medicine_id); IDX (manufactured_batch_id).

**References**

- → `goods_receipt_id` references `goods_receipts`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `purchase_item_id` references `purchase_items`(`id`)
- → `unit_id` references `units`(`id`)
- → `manufactured_batch_id` references `medicine_batches`(`id`)
- ← `medicine_batches`.`goods_receipt_item_id` references this table

**Notes:** manufactured_batch_id is the link proving that posting created the batch (ACC-13). expiry_date is required — a batch with no expiry cannot be sold safely.

---

Purchase return header. Credit is **not issued until approved**.

### 6.8 `purchase_returns`

17 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `return_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | PR-{YYYY}-{NNNN}. Server-minted |
| `purchase_id` | `UUID` | No | REFERENCES `purchases`(`id`) · NOT NULL |  | The purchase being returned against |
| `supplier_id` | `UUID` | No | REFERENCES `suppliers`(`id`) · NOT NULL |  | The supplier |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `approved` · `rejected` · `completed` |  |
| `return_date` | `DATE` | No | NOT NULL |  | Business date |
| `reason_code` | `VARCHAR(40)` | No | NOT NULL |  | Controlled reason. One of five |
| `reason_note` | `TEXT` | Yes | NULLABLE |  | Additional detail |
| `total_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Value being returned |
| `credit_note_number` | `VARCHAR(60)` | Yes | NULLABLE |  | The supplier's credit note reference |
| `credit_issued_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When credit was actually issued |
| `approved_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Approver |
| `approved_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Approval time |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('pending','approved','rejected','completed')).

**Indexes:** UQ (return_number); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (purchase_id); IDX (status).

**References**

- → `purchase_id` references `purchases`(`id`)
- → `supplier_id` references `suppliers`(`id`)
- → `approved_by` references `staff_members`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `purchase_return_items`.`purchase_return_id` references this table

**Notes:** The five controlled reasons are expired, damaged, wrong_item, quality_issue, over_stock. They are a controlled list in the schema, not free text.

---

Purchase return lines. Tied to a specific batch.

### 6.9 `purchase_return_items`

12 columns · 5 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `purchase_return_id` | `UUID` | No | REFERENCES `purchase_returns`(`id`) · NOT NULL |  | Parent return |
| `purchase_item_id` | `UUID` | Yes | REFERENCES `purchase_items`(`id`) · NULLABLE |  | The purchase line |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch returned |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity returned |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL |  | Cost per unit snapshot |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | Line value |
| `restock_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity going back into sellable stock |
| `disposition` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'supplier' | `supplier` · `restock` · `quarantine` · `dispose` |  |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (restock_quantity >= 0 AND restock_quantity <= quantity).

**Indexes:** IDX (purchase_return_id); IDX (batch_id).

**References**

- → `purchase_return_id` references `purchase_returns`(`id`)
- → `purchase_item_id` references `purchase_items`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `unit_id` references `units`(`id`)

**Notes:** Restocking only happens on an approved return, and posts a stock_movements row of type purchase_return.

---

## 7. Stock

Batches, the current stock projection, the append-only movement ledger, and the three adjustment documents.

The batch. A specific physical quantity of one medicine with its own expiry.

### 7.1 `medicine_batches`

18 columns · 6 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `supplier_id` | `UUID` | Yes | REFERENCES `suppliers`(`id`) · NULLABLE |  | The supplier this batch came from |
| `manufacturer_id` | `UUID` | Yes | REFERENCES `manufacturers`(`id`) · NULLABLE |  | The manufacturer |
| `batch_number` | `VARCHAR(80)` | No | NOT NULL · INDEXED |  | Manufacturer-assigned batch number |
| `manufacture_date` | `DATE` | Yes | NULLABLE |  | Manufacture date |
| `expiry_date` | `DATE` | No | NOT NULL · INDEXED |  | Expiry date. Drives FEFO |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'active' | `active` · `expired` · `recalled` · `quarantined` |  |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cost per unit. The COGS basis for this batch |
| `selling_price` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | The unit price at the counter for this batch |
| `mrp` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Maximum retail price |
| `purchase_id` | `UUID` | Yes | REFERENCES `purchases`(`id`) · NULLABLE |  | The purchase that created it |
| `goods_receipt_item_id` | `UUID` | Yes | REFERENCES `goods_receipt_items`(`id`) · NULLABLE |  | The GRN line that created it |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('active','expired','recalled','quarantined')); CHECK (expiry_date > manufacture_date) when manufacture_date is present; CHECK (unit_cost >= 0); CHECK (selling_price >= 0).

**Indexes:** UQ (medicine_id, supplier_id, batch_number) — batch numbers are unique per (medicine, supplier), never globally; IDX (medicine_id, expiry_date) for FEFO; IDX (expiry_date) WHERE status = 'active' for the expiry report; IDX (batch_number) for search.

**References**

- → `medicine_id` references `medicines`(`id`)
- → `supplier_id` references `suppliers`(`id`)
- → `manufacturer_id` references `manufacturers`(`id`)
- → `purchase_id` references `purchases`(`id`)
- → `goods_receipt_item_id` references `goods_receipt_items`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `dispensing_items`.`batch_id` references this table
- ← `goods_receipt_items`.`manufactured_batch_id` references this table
- ← `purchase_return_items`.`batch_id` references this table
- ← `quotation_items`.`batch_id` references this table
- ← `sale_items`.`batch_id` references this table
- ← `sale_return_items`.`batch_id` references this table
- ← `stock_adjustment_items`.`batch_id` references this table
- ← `stock_count_items`.`batch_id` references this table
- ← `stock_levels`.`batch_id` references this table
- ← `stock_movements`.`batch_id` references this table
- ← `stock_transfer_items`.`batch_id` references this table

**Notes:** Expiry status is computed from expiry_date, never stored. The status column carries only the manually-set states (recalled, quarantined) plus expired as a cached marker written by a nightly job. A batch is sellable only when status = 'active' and expiry_date > today (Asia/Dhaka). Only active is sellable; expired, quarantined and recalled batches are never offered in the batch picker.

---

Current stock projection per (batch, location). Unique on that pair.

### 7.2 `stock_levels`

11 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The location |
| `quantity_on_hand` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Physical quantity held |
| `quantity_reserved` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity committed but not yet deducted |
| `quantity_available` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | on_hand − reserved. The sellable figure |
| `version` | `INTEGER` | No | NOT NULL · DEFAULT 1 |  | Optimistic concurrency token. Bumped on every write |
| `last_movement_id` | `UUID` | Yes | REFERENCES `stock_movements`(`id`) · NULLABLE |  | The movement that last changed this row |
| `last_counted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Last physical count |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (quantity_on_hand >= 0) — negative stock is prevented at the database level (F-34); CHECK (quantity_reserved >= 0); CHECK (quantity_available >= 0).

**Indexes:** UQ (batch_id, location_id); IDX (location_id); IDX (quantity_available).

**References**

- → `batch_id` references `medicine_batches`(`id`)
- → `location_id` references `locations`(`id`)
- → `last_movement_id` references `stock_movements`(`id`)

**Notes:** Checkout locks these rows FOR UPDATE, or applies an atomic conditional UPDATE ... WHERE quantity_available >= :n and checks the affected-row count. The Stock Levels page currently shows a Reserved column the POS ignores (F-32) — the column exists here and the POS must honour it.

---

The append-only stock ledger. Every receipt, sale, return, adjustment and transfer creates one. **Never edited** — a mistake is a reversing movement.

### 7.3 `stock_movements`

17 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `movement_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `sale` · `sale_return` · `purchase_receipt` · `purchase_return` · `adjustment_addition` · `adjustment_subtraction` · `adjustment_expiry` · `adjustment_damage` · `adjustment_restock` · `transfer_out` · `transfer_in` · `stock_count` · `opening_balance` · `expiry_writeoff` |  |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch affected |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The location affected |
| `quantity_delta` | `NUMERIC(14,3)` | No | NOT NULL |  | Signed change. Negative for an outflow |
| `quantity_before` | `NUMERIC(14,3)` | No | NOT NULL |  | On-hand before the movement |
| `quantity_after` | `NUMERIC(14,3)` | No | NOT NULL |  | On-hand after the movement |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cost at the time of the movement. The COGS basis |
| `reference_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `sale` · `purchase` · `goods_receipt` · `purchase_return` · `stock_adjustment` · `stock_transfer` · `stock_count` · `manual` |  |
| `reference_id` | `UUID` | Yes | NULLABLE · INDEXED |  | The source document row |
| `reference_number` | `VARCHAR(30)` | Yes | NULLABLE |  | The source document's number, for display |
| `occurred_at` | `TIMESTAMPTZ` | No | NOT NULL · INDEXED |  | When the movement happened |
| `actor_id` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who or what caused it |
| `device_id` | `UUID` | Yes | REFERENCES `devices`(`id`) · NULLABLE |  | The terminal |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Prevents a duplicate movement on retry |
| `notes` | `TEXT` | Yes | NULLABLE |  | Explanation, e.g. a reason code detail |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity_delta <> 0); CHECK (quantity_after = quantity_before + quantity_delta).

**Indexes:** IDX (batch_id, occurred_at DESC); IDX (reference_type, reference_id); IDX (movement_type, occurred_at DESC); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL.

**References**

- → `batch_id` references `medicine_batches`(`id`)
- → `location_id` references `locations`(`id`)
- → `actor_id` references `staff_members`(`id`)
- → `device_id` references `devices`(`id`)
- ← `stock_levels`.`last_movement_id` references this table

**Notes:** Append-only at the application and database level. The app role holds INSERT and SELECT on this table and no UPDATE/DELETE. A nightly reconciliation job compares SUM(quantity_delta) against stock_levels and alerts on divergence.

---

Adjustment header. Batch-specific, with a mandatory reason.

### 7.4 `stock_adjustments`

15 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `adjustment_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | ADJ-{YYYY}-{NNNN}. Server-minted |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The location adjusted |
| `adjustment_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `addition` · `subtraction` · `expiry` · `damage` · `restock` |  |
| `reason_code` | `VARCHAR(40)` | No | NOT NULL |  | Mandatory controlled reason |
| `reason_note` | `TEXT` | Yes | NULLABLE |  | Additional detail |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'posted' | `draft` · `posted` · `cancelled` |  |
| `business_date` | `DATE` | No | NOT NULL |  | Business date of the adjustment |
| `total_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Net quantity change |
| `total_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Value of the change |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Who adjusted |
| `approved_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Approver, if the workflow needs one |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (adjustment_type IN ('addition','subtraction','expiry','damage','restock')); CHECK (status IN ('draft','posted','cancelled')).

**Indexes:** UQ (adjustment_number); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (adjustment_type); IDX (location_id, created_at DESC).

**References**

- → `location_id` references `locations`(`id`)
- → `created_by` references `staff_members`(`id`)
- → `approved_by` references `staff_members`(`id`)
- ← `stock_adjustment_items`.`stock_adjustment_id` references this table

**Notes:** All **five** types are carried and all five are offered by the
frontend — `addition`, `subtraction`, `expiry`, `damage` and `restock`.
The `quantity_before`/`quantity_after` on each line are recomputed
server-side, never accepted from the client. The `reason_code` is
`CHECK`-constrained to the six controlled reasons.

**The status starts at `draft` and the figures freeze when it leaves.**
The header is created in `draft` so the totals can be filled in once the
lines are written, and the `posted` transition is the last thing that
happens — the trigger freezes the figures the moment the row leaves
`draft`. A posted adjustment is **never edited**: a mistake is a second,
opposite adjustment.

---

Adjustment lines. Batch-specific.

### 7.5 `stock_adjustment_items`

11 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `stock_adjustment_id` | `UUID` | No | REFERENCES `stock_adjustments`(`id`) · NOT NULL |  | Parent adjustment |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch adjusted |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Magnitude of the change |
| `quantity_before` | `NUMERIC(14,3)` | No | NOT NULL |  | On-hand before. Server-recomputed |
| `quantity_after` | `NUMERIC(14,3)` | No | NOT NULL |  | On-hand after. Server-recomputed |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cost used for the value figure |
| `total_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | quantity × unit_cost |
| `reason_note` | `TEXT` | Yes | NULLABLE |  | Line-specific detail |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity <> 0); CHECK (quantity_after >= 0).

**Indexes:** IDX (stock_adjustment_id); IDX (batch_id).

**References**

- → `stock_adjustment_id` references `stock_adjustments`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)

**Notes:** quantity_after must satisfy the stock_levels CHECK, so an adjustment that would drive stock negative is rejected by the database.

---

Transfer header between locations.

### 7.6 `stock_transfers`

15 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `transfer_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | TRF-{YYYY}-{NNNN}. Server-minted |
| `from_location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Source location |
| `to_location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Destination location |
| `status` | `VARCHAR(30)` | No | NOT NULL · INDEXED · DEFAULT 'draft' | `draft` · `dispatched` · `in_transit` · `received` · `cancelled` |  |
| `transfer_date` | `DATE` | No | NOT NULL |  | Business date |
| `dispatched_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When dispatched. Outgoing movement written here |
| `received_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When received. Incoming movement written here |
| `total_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Total units moved |
| `total_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Total value moved |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (from_location_id <> to_location_id); CHECK (status IN ('draft','dispatched','in_transit','received','cancelled')).

**Indexes:** UQ (transfer_number); IDX (status); IDX (from_location_id); IDX (to_location_id).

**References**

- → `from_location_id` references `locations`(`id`)
- → `to_location_id` references `locations`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `stock_transfer_items`.`stock_transfer_id` references this table

**Notes:** The source must not go negative at creation — enforced by the stock_levels check constraint when the outgoing movement is written. In-transit is a distinct bucket: at dispatch the quantity leaves the source's on-hand and sits in transit until receipt moves it into the destination.

---

Transfer lines. Batch-specific.

### 7.7 `stock_transfer_items`

10 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `stock_transfer_id` | `UUID` | No | REFERENCES `stock_transfers`(`id`) · NOT NULL |  | Parent transfer |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch moved |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity moved |
| `quantity_received` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity actually received |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cost snapshot for the transfer value |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Line value |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (quantity_received >= 0 AND quantity_received <= quantity).

**Indexes:** IDX (stock_transfer_id); IDX (batch_id).

**References**

- → `stock_transfer_id` references `stock_transfers`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `unit_id` references `units`(`id`)

**Notes:** The batch is a real `batch_id` foreign key — the UI asks for a
medicine and then offers that medicine's batches from the API, so a
transfer can never name a batch that does not exist. The `unit_id` says
which unit the quantity is counted in.

**The lines stay writable through `dispatched` and `in_transit`.** The
line guard freezes a line when its **parent** reaches a terminal state,
and the transfer's parent is not terminal until it is received — which is
what lets the receipt figure be written at the moment of receipt.

---

Physical stock count header.

### 7.8 `stock_counts`

14 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `count_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | CNT-{YYYY}-{NNNN}. Server-minted |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The location counted |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'draft' | `draft` · `counting` · `posted` · `cancelled` |  |
| `count_date` | `DATE` | No | NOT NULL |  | Business date of the count |
| `counted_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who counted |
| `posted_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who posted the count |
| `posted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Posting time |
| `total_variance_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Net quantity variance |
| `total_variance_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Net value variance |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('draft','counting','posted','cancelled')).

**Indexes:** UQ (count_number); IDX (location_id, count_date DESC); IDX (status).

**References**

- → `location_id` references `locations`(`id`)
- → `counted_by` references `staff_members`(`id`)
- → `posted_by` references `staff_members`(`id`)
- ← `stock_count_items`.`stock_count_id` references this table

**Notes:** A posted count produces adjustment movements — one
`stock_movements` row of type `stock_count` per varying line.

**The system's quantity is snapshotted at posting, not at opening.** The
`expected_quantity` on each line is what the shelf was believed to hold
at the moment of posting, and the variance cannot be recomputed later
against a quantity that has since moved.

---

Count lines. One per batch counted.

### 7.9 `stock_count_items`

11 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `stock_count_id` | `UUID` | No | REFERENCES `stock_counts`(`id`) · NOT NULL |  | Parent count |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch counted |
| `expected_quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | System quantity at count time |
| `counted_quantity` | `NUMERIC(14,3)` | Yes | NULLABLE |  | What was physically counted. NULL = not counted |
| `variance_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | counted − expected |
| `unit_cost` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cost snapshot for the variance value |
| `variance_value` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | variance_quantity × unit_cost |
| `note` | `TEXT` | Yes | NULLABLE |  | Per-line note, e.g. a damaged pack |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (expected_quantity >= 0); CHECK (counted_quantity IS NULL OR counted_quantity >= 0).

**Indexes:** IDX (stock_count_id); IDX (batch_id).

**References**

- → `stock_count_id` references `stock_counts`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)

**Notes:** counted_quantity IS NULL distinguishes "not counted" from "counted as zero" — a distinction that matters when posting.

---

## 8. Customers

Customer master, discount groups and the append-only customer ledger.

Discount groups. Both discount fields are **enforced server-side**.

### 8.1 `customer_groups`

10 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short group code, e.g. SENIOR |
| `name` | `VARCHAR(120)` | No | NOT NULL · INDEXED |  | Display name |
| `discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Automatic discount applied at line level, before tax |
| `max_discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | The ceiling. A manager may exceed it; a cashier may not |
| `credit_limit` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Maximum store-credit balance for the group |
| `is_default` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | The default group for new customers |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (discount_percent >= 0 AND discount_percent <= 100); CHECK (max_discount_percent >= 0 AND max_discount_percent <= 100); CHECK (max_discount_percent >= discount_percent); CHECK (credit_limit >= 0).

**Indexes:** UQ (code); IDX (name); partial UQ (is_default) WHERE is_default.

**References**

- ← `customers`.`customer_group_id` references this table

**Notes:** Six groups are seeded. The customer list page and the reports page currently disagree on the spelling — "Senior" vs "Senior Citizen". There must be one group; the spelling lives in the message catalogue, not in the data (F-57).

---

Customer master.

### 8.2 `customers`

17 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `customer_code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | CUS-{NNNN}. Server-minted |
| `name` | `VARCHAR(200)` | No | NOT NULL · INDEXED |  | Display name |
| `customer_type` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'customer' | `walk_in` · `customer` · `patient` |  |
| `customer_group_id` | `UUID` | Yes | REFERENCES `customer_groups`(`id`) · NULLABLE |  | The discount group |
| `phone` | `VARCHAR(30)` | Yes | NULLABLE · INDEXED |  | Contact number |
| `email` | `VARCHAR(255)` | Yes | NULLABLE |  | Contact email |
| `address` | `TEXT` | Yes | NULLABLE |  | Address |
| `date_of_birth` | `DATE` | Yes | NULLABLE |  | Collected only if a legal need is documented (DEC-8) |
| `gender` | `VARCHAR(20)` | Yes | NULLABLE | `male` · `female` · `other` · `unspecified` | . Same condition as DOB |
| `credit_limit` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Overrides the group limit when set |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |
| `deleted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Soft delete |

**Constraints:** CHECK (customer_type IN ('walk_in','customer','patient')); CHECK (credit_limit >= 0).

**Indexes:** UQ (customer_code) WHERE deleted_at IS NULL; IDX (name); IDX (phone); IDX (customer_group_id).

**References**

- → `customer_group_id` references `customer_groups`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `customer_transactions`.`customer_id` references this table
- ← `prescriptions`.`customer_id` references this table
- ← `quotations`.`customer_id` references this table
- ← `sale_returns`.`customer_id` references this table
- ← `sales`.`customer_id` references this table

**Notes:** One walk-in customer is seeded and the POS defaults to it — a new row is never created per sale (F-56). current_balance is not a column: it is derived from customer_transactions and never edited (F-58). Total purchases is likewise derived, computed in the list response (F-60).

---

The append-only customer ledger. `current_balance` is derived from it.

### 8.3 `customer_transactions`

15 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `transaction_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | CTX-{YYYY}-{NNNN}. Server-minted |
| `customer_id` | `UUID` | No | REFERENCES `customers`(`id`) · NOT NULL |  | The customer |
| `transaction_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `sale` · `sale_return` · `payment` · `credit_adjustment` · `opening_balance` · `writeoff` |  |
| `debit_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Amount owed by the customer |
| `credit_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Amount paid or credited back |
| `balance_after` | `NUMERIC(14,2)` | No | NOT NULL |  | Running balance after this entry. For display and auditing |
| `reference_type` | `VARCHAR(30)` | No | NOT NULL | `sale` · `sale_return` · `payment` · `manual` |  |
| `reference_id` | `UUID` | Yes | NULLABLE · INDEXED |  | The source document row |
| `reference_number` | `VARCHAR(30)` | Yes | NULLABLE |  | The source document's number |
| `business_date` | `DATE` | No | NOT NULL |  | Business date |
| `occurred_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When it happened |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (debit_amount >= 0 AND credit_amount >= 0); CHECK (NOT (debit_amount = 0 AND credit_amount = 0)).

**Indexes:** UQ (transaction_number); IDX (customer_id, occurred_at DESC); IDX (reference_type, reference_id); IDX (transaction_type).

**References**

- → `customer_id` references `customers`(`id`)
- → `created_by` references `staff_members`(`id`)

**Notes:** Append-only. The CTX- prefix is the customer ledger; the financial ledger uses TXN-. The frontend currently reuses TXN- for both — that collision is why the prefixes are separated here.

---

## 9. Sales

The sell side: sale, lines, tenders, returns and quotations.

Sale header. Immutable once posted.

### 9.1 `sales`

30 columns · 6 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `sale_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | PH2601-0001. Server-minted from number_sequences |
| `local_sale_id` | `UUID` | Yes | UNIQUE · NULLABLE · INDEXED |  | The offline client's UUID. Unique, nullable |
| `customer_id` | `UUID` | Yes | REFERENCES `customers`(`id`) · NULLABLE |  | The customer. NULL for a walk-in |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The selling location |
| `cash_register_session_id` | `UUID` | Yes | REFERENCES `cash_register_sessions`(`id`) · NULLABLE |  | The open register session |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `posted` · `partially_returned` · `returned` · `voided` |  |
| `payment_status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'unpaid' | `unpaid` · `partial` · `paid` · `refunded` | derived from payments |
| `source` | `VARCHAR(10)` | No | NOT NULL · DEFAULT 'online' | `online` · `offline` |  |
| `device_id` | `UUID` | Yes | REFERENCES `devices`(`id`) · NULLABLE |  | The terminal |
| `client_created_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the client created the sale. Null for online sales |
| `subtotal` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of line totals before tax and invoice discount |
| `line_discount_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of line-level discounts |
| `invoice_discount_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Invoice-level discount, applied after tax |
| `tax_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Total tax |
| `rounding_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | The single rounding adjustment |
| `grand_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | The amount due |
| `paid_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of accepted payments |
| `change_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Change given. Computed server-side |
| `balance_due` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Outstanding amount |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | Currency snapshot |
| `prescription_id` | `UUID` | Yes | REFERENCES `prescriptions`(`id`) · NULLABLE |  | Attached prescription, if any |
| `customer_note` | `TEXT` | Yes | NULLABLE |  | Note printed on the receipt |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | The checkout idempotency key |
| `posted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the sale was committed |
| `voided_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the sale was voided |
| `void_reason` | `TEXT` | Yes | NULLABLE |  | Why it was voided |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The cashier |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('pending','posted','partially_returned','returned','voided')); CHECK (payment_status IN ('unpaid','partial','paid','refunded')); CHECK (source IN ('online','offline')); CHECK (grand_total >= 0); CHECK (paid_amount >= 0).

**Indexes:** UQ (sale_number); UQ (local_sale_id) WHERE local_sale_id IS NOT NULL; UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (customer_id, created_at DESC); IDX (status, created_at DESC); IDX (created_by, created_at DESC); IDX (created_at DESC); IDX (created_at) for reporting.

**References**

- → `customer_id` references `customers`(`id`)
- → `location_id` references `locations`(`id`)
- → `cash_register_session_id` references `cash_register_sessions`(`id`)
- → `device_id` references `devices`(`id`)
- → `prescription_id` references `prescriptions`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `dispensings`.`sale_id` references this table
- ← `quotations`.`converted_sale_id` references this table
- ← `sale_items`.`sale_id` references this table
- ← `sale_payments`.`sale_id` references this table
- ← `sale_returns`.`sale_id` references this table

**Notes:** Money is never edited. A posted sale is immutable; a correction is a sale_return or a void with a reversing movement. payment_status is derived from SUM(sale_payments.amount) — it is stored for query performance and recomputed on every payment write, never accepted from a client. The calculation order is fixed: unit price → line discount → tax base → tax → line total → invoice discount → rounding → grand total.

---

Sale lines. Every line references a **specific batch** and carries full snapshots.

### 9.2 `sale_items`

23 columns · 5 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `sale_id` | `UUID` | No | REFERENCES `sales`(`id`) · NOT NULL |  | Parent sale |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch sold |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity in unit_id |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit sold in |
| `unit_price` | `NUMERIC(14,2)` | No | NOT NULL |  | The price the cashier was shown |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | No | NOT NULL |  | The cost at sale time. The COGS basis |
| `discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | Line discount rate |
| `discount_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Line discount amount |
| `tax_rule_id` | `UUID` | Yes | REFERENCES `tax_rules`(`id`) · NULLABLE |  | The rule applied |
| `tax_rate_snapshot` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | The rate applied |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax on this line |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | quantity × unit_price − discount + tax |
| `medicine_name_snapshot` | `VARCHAR(250)` | No | NOT NULL |  | Name as shown on the receipt |
| `generic_name_snapshot` | `VARCHAR(250)` | Yes | NULLABLE |  | INN name as shown |
| `batch_number_snapshot` | `VARCHAR(80)` | No | NOT NULL |  | Batch number as shown |
| `expiry_date_snapshot` | `DATE` | No | NOT NULL |  | Expiry as shown |
| `manufacturer_snapshot` | `VARCHAR(200)` | Yes | NULLABLE |  | Manufacturer as shown |
| `unit_name_snapshot` | `VARCHAR(80)` | No | NOT NULL |  | Unit as shown |
| `is_prescription_item` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether the line came from a prescription |
| `line_index` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Original position in the cart |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (unit_price >= 0); CHECK (discount_percent >= 0 AND discount_percent <= 100); CHECK (tax_rate_snapshot >= 0 AND tax_rate_snapshot <= 1).

**Indexes:** IDX (sale_id); IDX (medicine_id); IDX (batch_id).

**References**

- → `sale_id` references `sales`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `unit_id` references `units`(`id`)
- → `tax_rule_id` references `tax_rules`(`id`)
- ← `dispensing_items`.`sale_item_id` references this table
- ← `sale_return_items`.`sale_item_id` references this table

**Notes:** Every sale line references a specific batch. A sale of "Paracetamol" is a sale of "Paracetamol 500mg, batch B-2214, expires 2027-03". The snapshots guarantee a later price change never alters a historical invoice or its COGS (ACC-9). unit_cost_snapshot is what the profit-and-loss report reads — historical COGS is never derived from a current purchase price.

---

Payment tenders. Multiple per sale.

### 9.3 `sale_payments`

14 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `sale_id` | `UUID` | No | REFERENCES `sales`(`id`) · NOT NULL |  | Parent sale |
| `payment_method_id` | `UUID` | No | REFERENCES `payment_methods`(`id`) · NOT NULL |  | The tender type |
| `amount` | `NUMERIC(14,2)` | No | NOT NULL |  | Amount tendered. May exceed the total (change) |
| `applied_amount` | `NUMERIC(14,2)` | No | NOT NULL |  | Amount applied to the sale. amount minus change |
| `change_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Change attributable to this tender |
| `reference_number` | `VARCHAR(120)` | Yes | NULLABLE |  | Card auth code, MFS transaction ID |
| `is_store_credit` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether this tender consumed customer credit |
| `credit_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | The portion paid from store credit |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'captured' | `captured` · `pending` · `failed` · `reversed` |  |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `processed_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When the payment was processed |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | The cashier |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (amount > 0); CHECK (applied_amount >= 0); CHECK (status IN ('captured','pending','failed','reversed')).

**Indexes:** IDX (sale_id); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (payment_method_id).

**References**

- → `sale_id` references `sales`(`id`)
- → `payment_method_id` references `payment_methods`(`id`)
- → `created_by` references `staff_members`(`id`)

**Notes:** Change is computed server-side from sum(payments) − grand_total. Store credit is a supported tender, bounded by the customer's balance — the checkout validates it against the outstanding balance. Overpayment beyond change follows an explicit policy (reject, or record as customer credit); it is never silently absorbed.

---

Sales return header.

### 9.4 `sale_returns`

22 columns · 6 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `return_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | RET-{YYYY}-{NNNN}. Server-minted |
| `sale_id` | `UUID` | No | REFERENCES `sales`(`id`) · NOT NULL |  | The sale being returned against |
| `customer_id` | `UUID` | Yes | REFERENCES `customers`(`id`) · NULLABLE |  | The customer |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | The returning location |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `approved` · `rejected` · `completed` |  |
| `return_date` | `DATE` | No | NOT NULL |  | Business date |
| `reason_code` | `VARCHAR(40)` | No | NOT NULL |  | Controlled reason |
| `reason_note` | `TEXT` | Yes | NULLABLE |  | Additional detail |
| `subtotal` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Value returned before tax |
| `tax_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax reversed |
| `discount_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Discount reversed |
| `total_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Total value returned |
| `refund_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Amount refunded |
| `refund_method_id` | `UUID` | Yes | REFERENCES `payment_methods`(`id`) · NULLABLE |  | How the refund was made |
| `restock_approved` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether stock goes back in |
| `approved_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Approver |
| `approved_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Approval time |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Author |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('pending','approved','rejected','completed')); CHECK (refund_amount >= 0); CHECK (total_amount >= 0).

**Indexes:** UQ (return_number); UQ (idempotency_key) WHERE idempotency_key IS NOT NULL; IDX (sale_id); IDX (status); IDX (created_at DESC).

**References**

- → `sale_id` references `sales`(`id`)
- → `customer_id` references `customers`(`id`)
- → `location_id` references `locations`(`id`)
- → `refund_method_id` references `payment_methods`(`id`)
- → `approved_by` references `staff_members`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `sale_return_items`.`sale_return_id` references this table

**Notes:** The frontend renders "Approved" and "Pending" for sales returns — a display vocabulary that differs from the purchase-return set (spec §16 gap 15). The stored values are lowercase codes; the label is a catalogue entry. Refund policy (DEC-18): refund to the original method or credit — never cash unless approved.

---

Sales return lines. The refund is computed from the original lines.

### 9.5 `sale_return_items`

16 columns · 5 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `sale_return_id` | `UUID` | No | REFERENCES `sale_returns`(`id`) · NOT NULL |  | Parent return |
| `sale_item_id` | `UUID` | No | REFERENCES `sale_items`(`id`) · NOT NULL |  | The original line |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity returned |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit |
| `unit_price` | `NUMERIC(14,2)` | No | NOT NULL |  | Original unit price snapshot |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | No | NOT NULL |  | Original cost snapshot |
| `discount_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Original discount share |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Original tax share |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | Value of the returned portion |
| `restock_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity returning to sellable stock |
| `disposition` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'return_to_stock' | `return_to_stock` · `quarantine` · `dispose` |  |
| `reason_note` | `TEXT` | Yes | NULLABLE |  | Line-specific detail |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (restock_quantity >= 0 AND restock_quantity <= quantity).

**Indexes:** IDX (sale_return_id); IDX (sale_item_id).

**References**

- → `sale_return_id` references `sale_returns`(`id`)
- → `sale_item_id` references `sale_items`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `unit_id` references `units`(`id`)

**Notes:** A stock movement is created only when the item is approved restockable (ACC-7). An unapproved return changes the money but not the stock.

---

Quotation header. A quotation is a **priced draft, not a reservation** (DEC-14).

### 9.6 `quotations`

21 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `quotation_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | QUO-{YYYY}-{NNNN}. Server-minted |
| `customer_id` | `UUID` | Yes | REFERENCES `customers`(`id`) · NULLABLE · ON DELETE SET NULL |  | The customer |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL · ON DELETE RESTRICT |  | The location |
| `status` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'draft' | `draft` · `sent` · `accepted` · `rejected` · `expired` · `converted` | The lifecycle position |
| `quotation_date` | `DATE` | No | NOT NULL |  | Business date |
| `valid_until` | `DATE` | Yes | NULLABLE |  | Expiry of the quote |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | Currency snapshot |
| `subtotal` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Sum of line subtotals |
| `discount_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Discount |
| `tax_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax |
| `grand_total` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Total |
| `converted_sale_id` | `UUID` | Yes | REFERENCES `sales`(`id`) · NULLABLE · ON DELETE SET NULL |  | The sale it became |
| `notes` | `TEXT` | Yes | NULLABLE |  | Notes |
| `terms` | `TEXT` | Yes | NULLABLE |  | Terms printed on the quote |
| `rejection_reason` | `TEXT` | Yes | NULLABLE |  | Why the customer declined. **Not** part of the quoted terms, so it has its own column rather than being written into `notes` |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL · ON DELETE RESTRICT |  | Author |
| `sent_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the quote was sent to the customer |
| `responded_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the customer answered |
| `converted_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the quote became a sale |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('draft','sent','accepted','rejected','expired','converted')); CHECK (subtotal >= 0); CHECK (discount_total >= 0); CHECK (tax_total >= 0); CHECK (grand_total >= 0).

**Indexes:** UQ (quotation_number); IDX (customer_id); IDX (status, quotation_date).

**References**

- → `customer_id` references `customers`(`id`)
- → `location_id` references `locations`(`id`)
- → `converted_sale_id` references `sales`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `quotation_items`.`quotation_id` references this table

**Guards:** `trg_quotations_immutable` — a **restricted** trigger, not the blanket append-only guard. A quotation's status moves, so `UPDATE` is permitted; what is refused is everything else.

- **The money freezes once the quotation leaves `draft`.** `subtotal`, `discount_total`, `tax_total` and `grand_total` are immutable from `sent` onwards — the customer has been told a price, so a correction is a **new** quotation, not an `UPDATE` of the old one. The same rule the stock documents follow.
- **The guard fires on the state the row is *leaving*.** While the row is a `draft` it may be updated freely — the service writes the header, writes the lines, learns the totals from the write results, fills the totals in, and only then leaves `draft`. That ordering is what makes the guard work *with* the application.
- **Only the documented transitions are permitted**, and the update must change the status: `draft → sent`, `draft → rejected`, `draft → expired`, `sent → accepted`, `sent → rejected`, `sent → expired`, `accepted → converted`.
- **A no-op `UPDATE` is refused** — an update that changes nothing is a mistake, and mistakes in a priced document are what the guard is for.
- **The lifecycle columns are exempt.** `sent_at`, `responded_at` and `converted_at` say *when* the quotation moved and are written by the very transition that moves it, so freezing them would freeze the transition that sets them.
- **`converted_sale_id` is not exempt.** It is written by the `accepted → converted` transition and may be set by no other; a conversion that does not name its sale is refused.
- **`DELETE` is refused.**

**Notes:** A quotation reserves no stock. There is no quantity_reserved effect from a quotation.

---

Quotation lines.

### 9.7 `quotation_items`

17 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `quotation_id` | `UUID` | No | REFERENCES `quotations`(`id`) · NOT NULL |  | Parent quotation |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine quoted |
| `batch_id` | `UUID` | Yes | REFERENCES `medicine_batches`(`id`) · NULLABLE · ON DELETE RESTRICT |  | The batch quoted, if specified |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity quoted |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL · ON DELETE RESTRICT |  | The unit |
| `unit_price` | `NUMERIC(14,2)` | No | NOT NULL |  | The quoted price |
| `discount_percent` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | The discount, as a **percentage number** — `10.0000` is 10% |
| `discount_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Discount amount |
| `tax_rate` | `NUMERIC(7,4)` | No | NOT NULL · DEFAULT 0 |  | The rate, as a **ratio** — `0.1500` is 15%. A snapshot of the rule at quote time |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax amount |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | Line total |
| `medicine_name_snapshot` | `VARCHAR(250)` | No | NOT NULL |  | Name as quoted. A later rename does not rewrite the quote |
| `available_quantity` | `NUMERIC(14,3)` | Yes | NULLABLE · DEFAULT 0 |  | Stock snapshot at quote time. Informational only |
| `notes` | `TEXT` | Yes | NULLABLE |  | Line notes |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (unit_price >= 0); CHECK (discount_percent >= 0 AND discount_percent <= 100); CHECK (discount_amount >= 0); CHECK (tax_rate >= 0 AND tax_rate <= 1); CHECK (tax_amount >= 0); CHECK (line_total >= 0).

**Indexes:** IDX (quotation_id); IDX (medicine_id); IDX (batch_id).

**References**

- → `quotation_id` references `quotations`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `unit_id` references `units`(`id`)

**Guards:** `trg_quotation_items_append_only` — a **parent-aware** guard. A line records what one quote offered; it is written once and never edited, so a mistake in it is corrected by a **new** quotation rather than by editing the old one.

- **The guard fires on the *parent's* state, not the line's own.** The line is not finished when it is inserted — the totals are only known once the lines are in — so while the quotation is still `draft` the lines may still change, and editing a draft replaces its lines wholesale. Once the quotation has left `draft`, the lines are frozen and any `UPDATE` or `DELETE` of one is refused.
- **The parent is read with `SELECT … FOR UPDATE`** inside the trigger, so the decision is made against a locked row rather than a snapshot that might have moved. The read happens **before** the `DELETE` refusal, because a draft's lines are deleted when the draft is edited — refusing the delete first would make a draft uneditable.

**Notes:** available_quantity is a display snapshot, not a reservation and not a live figure. A quotation never reserves stock.

---

## 10. Prescriptions

Clinical records, the dispense workflow and attachment metadata.

Prescription header. Carries PHI — access is permission-gated.

### 10.1 `prescriptions`

22 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `prescription_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL · INDEXED |  | RX-{YYYY}-{NNNN}. Server-minted |
| `customer_id` | `UUID` | Yes | REFERENCES `customers`(`id`) · NULLABLE |  | The patient |
| `patient_name` | `VARCHAR(200)` | No | NOT NULL · INDEXED |  | Patient name as written on the prescription |
| `patient_age` | `INTEGER` | Yes | NULLABLE |  | Collected only if a legal need is documented (DEC-8) |
| `patient_gender` | `VARCHAR(20)` | Yes | NULLABLE |  | Same condition as age |
| `patient_contact` | `VARCHAR(30)` | Yes | NULLABLE |  | Patient contact number |
| `doctor_name` | `VARCHAR(200)` | Yes | NULLABLE |  | Prescribing doctor |
| `doctor_registration_no` | `VARCHAR(100)` | Yes | NULLABLE |  | Doctor registration number |
| `hospital_or_clinic` | `VARCHAR(200)` | Yes | NULLABLE |  | Where the prescription came from |
| `issue_date` | `DATE` | No | NOT NULL · INDEXED |  | Date the prescription was issued |
| `validity_days` | `INTEGER` | No | NOT NULL · DEFAULT 30 |  | Validity window. Configurable (DEC-17) |
| `valid_until` | `DATE` | No | NOT NULL · INDEXED |  | issue_date + validity_days |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'received' | `received` · `partially_dispensed` · `dispensed` · `cancelled` · `expired` |  |
| `priority` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'normal' | `normal` · `urgent` |  |
| `notes` | `TEXT` | Yes | NULLABLE |  | Non-clinical notes |
| `clinical_notes` | `TEXT` | Yes | NULLABLE |  | Clinical notes. Read only with prescriptions.clinical_notes.view |
| `diagnosed_condition` | `TEXT` | Yes | NULLABLE |  | Diagnosis, if recorded |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The pharmacist who recorded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('received','partially_dispensed','dispensed','cancelled','expired')); CHECK (priority IN ('normal','urgent')); CHECK (validity_days > 0); CHECK (valid_until >= issue_date).

**Indexes:** UQ (prescription_number); IDX (patient_name); IDX (customer_id); IDX (status, issue_date DESC); IDX (valid_until) WHERE status IN ('received','partially_dispensed').

**References**

- → `customer_id` references `customers`(`id`)
- → `created_by` references `staff_members`(`id`)
- ← `dispensings`.`prescription_id` references this table
- ← `prescription_attachments`.`prescription_id` references this table
- ← `prescription_items`.`prescription_id` references this table
- ← `sales`.`prescription_id` references this table

**Notes:** Expiry runs as a scheduled job, not a lazy read-time check, and writes a System-attributed history entry (F-50). clinical_notes is a separate column, checked with its own permission — a Cashier must not read clinical notes, patient age or gender by default (F-08, ACC-8). These fields are excluded from list responses entirely.

---

Prescribed medicines. The add modal today asks only for a **count of medicines**, so it cannot record which were prescribed (F-49).

### 10.2 `prescription_items`

15 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `prescription_id` | `UUID` | No | REFERENCES `prescriptions`(`id`) · NOT NULL |  | Parent prescription |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The prescribed medicine |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity prescribed |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit |
| `dosage` | `VARCHAR(120)` | Yes | NULLABLE |  | e.g. 1 tablet |
| `frequency` | `VARCHAR(120)` | Yes | NULLABLE |  | e.g. twice daily |
| `duration` | `VARCHAR(120)` | Yes | NULLABLE |  | e.g. 7 days |
| `instructions` | `TEXT` | Yes | NULLABLE |  | Full instruction text printed on the prescription |
| `dispensed_quantity` | `NUMERIC(14,3)` | No | NOT NULL · DEFAULT 0 |  | Quantity dispensed so far |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `partially_dispensed` · `dispensed` · `cancelled` |  |
| `notes` | `TEXT` | Yes | NULLABLE |  | Line notes |
| `sort_order` | `INTEGER` | No | NOT NULL · DEFAULT 0 |  | Display order on the print layout |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (quantity > 0); CHECK (dispensed_quantity >= 0 AND dispensed_quantity <= quantity); CHECK (status IN ('pending','partially_dispensed','dispensed','cancelled')).

**Indexes:** IDX (prescription_id); IDX (medicine_id).

**References**

- → `prescription_id` references `prescriptions`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `unit_id` references `units`(`id`)
- ← `dispensing_items`.`prescription_item_id` references this table

**Notes:** dispensed_quantity is the authority for a partial dispense — the remainder stays pending and only the dispensed portion deducts stock (ACC-12).

---

Dispensing header. Always tied to a sale.

### 10.3 `dispensings`

8 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `prescription_id` | `UUID` | No | REFERENCES `prescriptions`(`id`) · NOT NULL |  | The prescription |
| `sale_id` | `UUID` | No | REFERENCES `sales`(`id`) · NOT NULL |  | The sale that settled it |
| `dispensed_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The pharmacist |
| `dispensed_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When it happened |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'completed' | `completed` · `reversed` |  |
| `note` | `TEXT` | Yes | NULLABLE |  | Notes |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (status IN ('completed','reversed')).

**Indexes:** IDX (prescription_id); IDX (sale_id); IDX (dispensed_at DESC).

**References**

- → `prescription_id` references `prescriptions`(`id`)
- → `sale_id` references `sales`(`id`)
- → `dispensed_by` references `staff_members`(`id`)
- ← `dispensing_items`.`dispensing_id` references this table

**Notes:** The prescription's status and per-item status update in the same transaction as the sale (spec §5.7). The dispense modal today has no price, no payment, no batch selection and no stock effect (F-51) — the schema makes all four non-optional.

---

Dispensed lines. Each names the batch actually dispensed from.

### 10.4 `dispensing_items`

13 columns · 6 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `dispensing_id` | `UUID` | No | REFERENCES `dispensings`(`id`) · NOT NULL |  | Parent dispensing |
| `prescription_item_id` | `UUID` | No | REFERENCES `prescription_items`(`id`) · NOT NULL |  | The prescribed line |
| `medicine_id` | `UUID` | No | REFERENCES `medicines`(`id`) · NOT NULL |  | The medicine |
| `batch_id` | `UUID` | No | REFERENCES `medicine_batches`(`id`) · NOT NULL |  | The batch dispensed from |
| `sale_item_id` | `UUID` | Yes | REFERENCES `sale_items`(`id`) · NULLABLE |  | The corresponding sale line |
| `quantity` | `NUMERIC(14,3)` | No | NOT NULL |  | Quantity dispensed |
| `unit_id` | `UUID` | No | REFERENCES `units`(`id`) · NOT NULL |  | The unit |
| `unit_price` | `NUMERIC(14,2)` | No | NOT NULL |  | The price charged |
| `unit_cost_snapshot` | `NUMERIC(14,2)` | No | NOT NULL |  | Cost at dispense time |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax on this line |
| `line_total` | `NUMERIC(14,2)` | No | NOT NULL |  | Line total |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (quantity > 0); CHECK (unit_price >= 0).

**Indexes:** IDX (dispensing_id); IDX (prescription_item_id); IDX (batch_id).

**References**

- → `dispensing_id` references `dispensings`(`id`)
- → `prescription_item_id` references `prescription_items`(`id`)
- → `medicine_id` references `medicines`(`id`)
- → `batch_id` references `medicine_batches`(`id`)
- → `sale_item_id` references `sale_items`(`id`)
- → `unit_id` references `units`(`id`)

**Notes:** A partial dispense is a first-class outcome: the row records only what left the shelf, and the prescription item's dispensed_quantity reflects the remainder still owed.

---

## 11. Finance

Cash registers and sessions, cash movements, expenses, other income and the financial ledger.

Register definitions.

### 11.1 `cash_registers`

7 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | Short code, e.g. TILL-01 |
| `name` | `VARCHAR(120)` | No | NOT NULL |  | Display name |
| `location_id` | `UUID` | No | REFERENCES `locations`(`id`) · NOT NULL |  | Where the register sits |
| `is_active` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Soft enable/disable |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (code); IDX (location_id).

**References**

- → `location_id` references `locations`(`id`)
- ← `cash_register_sessions`.`cash_register_id` references this table

**Notes:** One register, session-scoped (DEC-15). The schema permits more for future multi-terminal use. The column is `code`, not `register_code`, and there is no `is_default` — the register list carries the *open session* instead, because a register's own status is a property of its session.

---

An open or closed register session.

### 11.2 `cash_register_sessions`

19 columns · 4 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `cash_register_id` | `UUID` | No | REFERENCES `cash_registers`(`id`) · NOT NULL |  | The register |
| `opened_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The staff member who opened it |
| `closed_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who closed it |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'open' | `open` · `closed` · `reviewed` |  |
| `opened_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Open time |
| `closed_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Close time |
| `opening_float` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cash counted in at open |
| `closing_counted` | `NUMERIC(14,2)` | Yes | NULLABLE |  | Cash counted at close |
| `expected_cash` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Computed expected cash at close |
| `variance_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | closing_counted − expected_cash |
| `variance_note` | `TEXT` | Yes | NULLABLE |  | Explanation of the variance |
| `total_sales_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cash sales in the session |
| `total_cash_in` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cash movements in |
| `total_cash_out` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Cash movements out |
| `reviewed_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who reviewed the variance |
| `reviewed_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Review time |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('open','closed','reviewed')); CHECK (opening_float >= 0).

**Indexes:** IDX (cash_register_id); IDX (status); IDX (opened_at).

**References**

- → `cash_register_id` references `cash_registers`(`id`)
- → `opened_by` references `staff_members`(`id`)
- → `closed_by` references `staff_members`(`id`)
- → `reviewed_by` references `staff_members`(`id`)
- ← `cash_movements`.`cash_register_session_id` references this table
- ← `expenses`.`cash_register_session_id` references this table
- ← `financial_transactions`.`cash_register_session_id` references this table
- ← `income_entries`.`cash_register_session_id` references this table
- ← `sales`.`cash_register_session_id` references this table

**Notes:** The close endpoint computes expected vs counted cash and records the variance (F-65). **One open session per register** is enforced in the service layer, not by a partial unique index: a second open attempt on the same register is `409 register.session_already_open` (DEC-15). `expected_cash` and `variance_amount` are **never null** — they are `0.00` before the drawer has moved, not absent, because a client that reads a missing figure and a client that reads a zero figure must not be able to tell the difference in a way that matters.

---

Every cash movement in and out of a register session.

### 11.3 `cash_movements`

14 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `cash_register_session_id` | `UUID` | No | REFERENCES `cash_register_sessions`(`id`) · NOT NULL |  | The session |
| `movement_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `sale` · `sale_refund` · `expense` · `withdrawal` · `deposit` · `opening_float` · `closing_adjustment` |  |
| `amount` | `NUMERIC(14,2)` | No | NOT NULL |  | The amount. Always positive — the sign is the direction |
| `direction` | `VARCHAR(10)` | No | NOT NULL | `in` · `out` | . Derived from the sign, stored for clarity |
| `description` | `VARCHAR(250)` | No | NOT NULL |  | e.g. "Sale - PH2601-0001" |
| `reference_type` | `VARCHAR(30)` | Yes | NULLABLE | `sale` · `sale_return` · `expense` · `income` · `manual` |  |
| `reference_id` | `UUID` | Yes | NULLABLE |  | The source document row |
| `reference_number` | `VARCHAR(30)` | Yes | NULLABLE |  | The source document's number |
| `occurred_at` | `TIMESTAMPTZ` | No | NOT NULL · INDEXED |  | When it happened |
| `balance_after` | `NUMERIC(14,2)` | No | NOT NULL |  | Running drawer balance |
| `created_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (movement_type IN ('sale','sale_refund','expense','withdrawal','deposit','opening_float','closing_adjustment')); CHECK (direction IN ('in','out')); CHECK (amount <> 0).

**Indexes:** IDX (cash_register_session_id); IDX (movement_type); IDX (occurred_at); IDX (reference_type, reference_id).

**References**

- → `cash_register_session_id` references `cash_register_sessions`(`id`)
- → `created_by` references `staff_members`(`id`)

**Notes:** Every cash sale posts one movement, written inside the checkout transaction, with description "Sale - {invoice_number}" (F-64). Expense and Withdrawal are distinct movement types — a withdrawal is money taken out by the owner, an expense is money spent (F-66). The `amount` is always **positive** and the direction carries the sign, so no row can hold a negative amount and a mismatched direction.

---

Expense entries.

### 11.4 `expenses`

17 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `expense_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | EXP-{YYYY}-{NNNN}. Server-minted |
| `expense_date` | `DATE` | No | NOT NULL · INDEXED |  | Business date |
| `category` | `VARCHAR(60)` | No | NOT NULL | `rent` · `utilities` · `salary` · `transport` · `maintenance` · `supplies` · `other` |  |
| `description` | `VARCHAR(250)` | No | NOT NULL |  | What the expense was for |
| `payment_method_id` | `UUID` | No | REFERENCES `payment_methods`(`id`) · NOT NULL |  | How it was paid |
| `amount` | `NUMERIC(14,2)` | No | NOT NULL |  | The amount |
| `tax_amount` | `NUMERIC(14,2)` | No | NOT NULL · DEFAULT 0 |  | Tax paid, if any. Feeds the tax report |
| `vendor_name` | `VARCHAR(200)` | Yes | NULLABLE |  | Who was paid |
| `receipt_number` | `VARCHAR(60)` | Yes | NULLABLE |  | Receipt or voucher reference |
| `cash_register_session_id` | `UUID` | Yes | REFERENCES `cash_register_sessions`(`id`) · NULLABLE |  | The session it affected, if cash |
| `status` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'posted' | `draft` · `posted` · `cancelled` |  |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `notes` | `TEXT` | Yes | NULLABLE |  | Free-text note |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (amount > 0); CHECK (tax_amount >= 0); CHECK (status IN ('draft','posted','cancelled')); CHECK (category IN ('rent','utilities','salary','transport','maintenance','supplies','other')).

**Indexes:** UQ (expense_number); UQ (idempotency_key) WHERE NOT NULL; IDX (category, expense_date); IDX (expense_date).

**References**

- → `payment_method_id` references `payment_methods`(`id`)
- → `cash_register_session_id` references `cash_register_sessions`(`id`)
- → `created_by` references `staff_members`(`id`)

**Notes:** A cash expense also writes a cash_movements row of type `expense`, in the same transaction. The category vocabulary is **closed at the database level**, not only in the API — an unknown category cannot reach the ledger. A **posted** expense's amount and tax cannot be edited: money that has been recorded is corrected by cancelling, which moves the row to `cancelled` and writes reversing cash and ledger rows.

---

Other income.

### 11.5 `income_entries`

16 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `income_number` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | INC-{YYYY}-{NNNN}. Server-minted |
| `income_date` | `DATE` | No | NOT NULL · INDEXED |  | Business date |
| `source` | `VARCHAR(20)` | No | NOT NULL | `sales` · `services` · `refunds` · `other` |  |
| `description` | `VARCHAR(250)` | No | NOT NULL |  | What the income was for |
| `amount` | `NUMERIC(14,2)` | No | NOT NULL |  | The amount |
| `payment_method_id` | `UUID` | Yes | REFERENCES `payment_methods`(`id`) · NULLABLE |  | How it was received |
| `reference_type` | `VARCHAR(30)` | Yes | NULLABLE |  | The source document |
| `reference_id` | `UUID` | Yes | NULLABLE |  | The source document row |
| `cash_register_session_id` | `UUID` | Yes | REFERENCES `cash_register_sessions`(`id`) · NULLABLE |  | The session it affected, if cash |
| `status` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'posted' | `draft` · `posted` · `cancelled` |  |
| `idempotency_key` | `VARCHAR(128)` | Yes | UNIQUE · NULLABLE |  | Duplicate protection |
| `notes` | `TEXT` | Yes | NULLABLE |  | Free-text note |
| `created_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Who recorded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (source IN ('sales','services','refunds','other')); CHECK (amount > 0); CHECK (status IN ('draft','posted','cancelled')).

**Indexes:** UQ (income_number); UQ (idempotency_key) WHERE NOT NULL; IDX (source, income_date); IDX (income_date).

**References**

- → `payment_method_id` references `payment_methods`(`id`)
- → `cash_register_session_id` references `cash_register_sessions`(`id`)
- → `created_by` references `staff_members`(`id`)

**Notes:** The Income page's "Other" aggregate is currently Refunds + Other — that is documented here as the intended definition, not left accidental (F-67). A **cash** income entry writes a `deposit` cash movement, so the money that arrived is in the drawer and in the ledger. Like an expense, a cancellation keeps the row and writes reversing cash and ledger rows.

---

A **traceable register over** the source records, not a replacement for them. The `code` column is the cross-module join key.

### 11.6 `financial_transactions`

16 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `transaction_code` | `VARCHAR(30)` | No | UNIQUE · NOT NULL |  | TXN-{YYYY}-{NNNN}. The cross-module join key |
| `transaction_type` | `VARCHAR(30)` | No | NOT NULL | `sale` · `sale_return` · `purchase` · `purchase_return` · `expense` · `income` · `payment` · `refund` · `credit` · `adjustment` |  |
| `direction` | `VARCHAR(10)` | No | NOT NULL | `in` · `out` | . Money in or money out |
| `transaction_date` | `DATE` | No | NOT NULL · INDEXED |  | Business date |
| `amount` | `NUMERIC(14,2)` | No | NOT NULL |  | The amount |
| `currency_code` | `CHAR(3)` | No | NOT NULL · DEFAULT 'BDT' |  | Currency snapshot |
| `source_type` | `VARCHAR(30)` | No | NOT NULL | `sale` · `purchase` · `expense` · `income` · `customer_transaction` · `cash_movement` |  |
| `source_id` | `UUID` | No | NOT NULL |  | The source record's id |
| `source_number` | `VARCHAR(30)` | Yes | NULLABLE |  | The source record's number, for display |
| `party_type` | `VARCHAR(20)` | Yes | NULLABLE | `customer` · `supplier` · `cash_register` · `none` |  |
| `party_id` | `UUID` | Yes | NULLABLE |  | The counterparty |
| `payment_method_id` | `UUID` | Yes | REFERENCES `payment_methods`(`id`) · NULLABLE |  | The tender |
| `cash_register_session_id` | `UUID` | Yes | REFERENCES `cash_register_sessions`(`id`) · NULLABLE |  | The session |
| `description` | `VARCHAR(250)` | Yes | NULLABLE |  | Summary line |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (direction IN ('in','out')); CHECK (amount <> 0).

**Indexes:** UQ (transaction_code); IDX (source_type, source_id); IDX (transaction_type, transaction_date); IDX (transaction_date); IDX (party_type, party_id).

**References**

- → `payment_method_id` references `payment_methods`(`id`)
- → `cash_register_session_id` references `cash_register_sessions`(`id`)

**Notes:** `TXN-` is the **financial** ledger's prefix only; the customer ledger uses `CTX-`. The ledger is a register **over** the source records — every row points back at the document that carries the money, and the rows are written by the system, never by the client. The **direction is the server's**: a row carries `direction` alongside a signed `amount`, so the two never have to be reconciled against each other.

**Notes:** This is a register over the source tables, not a replacement for them. The source record remains authoritative for its own amounts; this table provides the unified financial view the reports read. TXN- is the financial ledger only — the customer ledger uses CTX-.

---

## 12. Notifications

Generated notifications and their per-recipient delivery state.

A generated notification.

### 12.1 `notifications`

14 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `notification_type` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `low_stock` · `expiry` · `sale` · `purchase` · `system` |  |
| `severity` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'info' | `info` · `warning` · `critical` |  |
| `title` | `VARCHAR(200)` | No | NOT NULL |  | Short title. A key, not a display string |
| `message_key` | `VARCHAR(120)` | No | NOT NULL |  | Message-catalogue key |
| `message_params` | `JSONB` | No | NOT NULL · DEFAULT '{}' |  | Parameters for the message |
| `reference_type` | `VARCHAR(30)` | Yes | NULLABLE · INDEXED |  | What the notification is about |
| `reference_id` | `UUID` | Yes | NULLABLE · INDEXED |  | The referenced row |
| `entity_type` | `VARCHAR(30)` | Yes | NULLABLE |  | e.g. medicine, batch |
| `entity_id` | `UUID` | Yes | NULLABLE · INDEXED |  | The referenced entity |
| `dedupe_key` | `VARCHAR(200)` | Yes | UNIQUE · NULLABLE |  | Prevents the same alert repeating |
| `is_dismissible` | `BOOLEAN` | No | NOT NULL · DEFAULT true |  | Whether staff can dismiss it |
| `expires_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When the notification stops applying |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (notification_type IN ('low_stock','expiry','sale','purchase','system')); CHECK (severity IN ('info','warning','critical')).

**Indexes:** UQ (dedupe_key) WHERE dedupe_key IS NOT NULL; IDX (notification_type, created_at DESC); IDX (severity); IDX (reference_type, reference_id).

**References**

- ← `notification_recipients`.`notification_id` references this table

**Notes:** title and message_key are catalogue keys, not display strings — the frontend renders them through the message catalogue (F-111). dedupe_key stops the low-stock worker re-raising the same alert every night.

---

Per-recipient delivery state.

### 12.2 `notification_recipients`

7 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `notification_id` | `UUID` | No | REFERENCES `notifications`(`id`) · NOT NULL |  | The notification |
| `staff_member_id` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | The recipient |
| `delivered_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When it was delivered |
| `read_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When it was read. NULL = unread |
| `dismissed_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When it was dismissed |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Indexes:** UQ (notification_id, staff_member_id); IDX (staff_member_id, read_at, dismissed_at).

**References**

- → `notification_id` references `notifications`(`id`)
- → `staff_member_id` references `staff_members`(`id`)

**Notes:** The topbar bell and the Notifications page both read this one source (F-86) — Wave 6 rewired both of them onto `GET /api/v1/notifications`, so they cannot disagree about what is in the inbox. Filtering by recipient on read updates read_at only.

---

## 13. Devices & audit

Registered terminals, the sync ledger, and the append-only audit trail.

Registered POS terminals.

### 13.1 `devices`

17 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `device_name` | `VARCHAR(120)` | No | NOT NULL |  | Human-readable terminal name |
| `device_type` | `VARCHAR(30)` | No | NOT NULL · DEFAULT 'pos' | `pos` · `tablet` · `printer` · `other` |  |
| `device_key_hash` | `VARCHAR(255)` | No | UNIQUE · NOT NULL |  | Hash of the device credential. Never a browser fingerprint |
| `serial_number` | `VARCHAR(80)` | Yes | NULLABLE |  | Hardware serial, for the owner's records |
| `registered_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Who registered it |
| `approved_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who approved it |
| `approved_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Approval time |
| `status` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'pending' | `pending` · `active` · `revoked` |  |
| `is_offline_enabled` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether the device may operate offline |
| `last_seen_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Last contact |
| `last_sync_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Last successful sync |
| `revocation_reason` | `TEXT` | Yes | NULLABLE |  | Why it was revoked |
| `revoked_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | Revocation time |
| `revoked_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who revoked it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Constraints:** CHECK (status IN ('pending','active','revoked')).

**Indexes:** UQ (device_key_hash); IDX (status); IDX (registered_by).

**References**

- → `registered_by` references `staff_members`(`id`)
- → `approved_by` references `staff_members`(`id`)
- → `revoked_by` references `staff_members`(`id`)
- ← `audit_logs`.`device_id` references this table
- ← `device_data_scopes`.`device_id` references this table
- ← `login_attempts`.`device_id` references this table
- ← `sales`.`device_id` references this table
- ← `security_events`.`device_id` references this table
- ← `staff_sessions`.`device_id` references this table
- ← `stock_movements`.`device_id` references this table
- ← `sync_cursors`.`device_id` references this table
- ← `sync_operations`.`device_id` references this table

**Notes:** Only registered, approved devices may operate offline. Device identity is a hashed credential, never a browser fingerprint — fingerprints are spoofable and unstable. A revoked device is denied sync immediately, is audited, and is instructed to purge its local cache.

**Revocation is not just a status change.** Revoking a device also revokes the
live `staff_sessions` bound to it (`revoked_reason = device_revoked`) and
clears `is_offline_enabled`. A revoked device that kept its sessions alive
would still be a usable terminal, and revoking it is what happens when the
terminal was lost or stolen — the person holding it has to be locked out, not
merely refused at the sync door. The sessions are revoked rather than deleted,
because the row is the evidence that somebody was signed in on that terminal
when it was pulled.

Three operations exist for the situations that actually arise: revoking one
device, revoking many at once (`POST /api/v1/devices/revoke-bulk`), and
rotating a device's credential (`POST /api/v1/devices/{id}/rotate-key`) when
the **key** was exposed but the terminal itself is still legitimate. A lost
terminal must be revoked, not re-keyed: whoever holds it can still present
the old key, and rotating leaves its sessions alive.

See api-contracts §2.11.

---

The server's record of processed outbox operations.

### 13.2 `sync_operations`

16 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `device_id` | `UUID` | No | REFERENCES `devices`(`id`) · NOT NULL |  | The submitting device |
| `operation_id` | `UUID` | No | UNIQUE · NOT NULL · INDEXED |  | The client-generated operation id |
| `operation_type` | `VARCHAR(40)` | No | NOT NULL · INDEXED | `sale.create` · `customer.upsert` · `stock.snapshot` |  |
| `schema_version` | `INTEGER` | No | NOT NULL · DEFAULT 1 |  | Client payload schema version |
| `idempotency_key` | `VARCHAR(128)` | No | UNIQUE · NOT NULL · INDEXED |  | Generated once, reused on every retry |
| `payload_hash` | `VARCHAR(128)` | No | NOT NULL |  | SHA-256 of the payload. Detects an altered retry |
| `payload` | `JSONB` | Yes | NULLABLE |  | The immutable payload, as received |
| `result_status` | `VARCHAR(30)` | No | NOT NULL · INDEXED | `accepted` · `already_processed` · `rejected` · `conflict` |  |
| `result_body` | `JSONB` | Yes | NULLABLE |  | The response returned to the client |
| `error_code` | `VARCHAR(80)` | Yes | NULLABLE |  | Machine-readable rejection code |
| `error_params` | `JSONB` | Yes | NULLABLE |  | Error parameters |
| `client_created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When the client created the operation |
| `processed_at` | `TIMESTAMPTZ` | No | NOT NULL |  | When the server processed it |
| `duration_ms` | `INTEGER` | Yes | NULLABLE |  | Processing time |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (result_status IN ('accepted','already_processed','rejected','conflict')).

**Indexes:** UQ (operation_id) **partial** — `WHERE result_status <> 'conflict'`; UQ (idempotency_key) **partial** — `WHERE result_status <> 'conflict'`; IDX (device_id, processed_at DESC); IDX (result_status).

**References**

- → `device_id` references `devices`(`id`)

**Notes:** Each operation is processed in its own transaction — one failure does not block the batch. A duplicate returns the previous result instead of reprocessing. An operation whose payload_hash differs is a conflict — never auto-resolved, routed to a manager. This table is append-only.

**Why the unique indexes are partial.** The append-only rule and the "exactly one row per operation" rule collide: a conflict is an **event about** an operation — the client altered a payload after creating it — and it has to be *recorded*, so the same operation may need several rows. The unique indexes therefore exclude the conflict rows: an operation may have **several** conflict rows but exactly **one** row for the outcome that actually decided its fate. The lookup that finds an existing operation excludes conflict rows for the same reason, so a conflict never masks the operation's real outcome.

---

Per (device, resource type) pull position.

### 13.3 `sync_cursors`

6 columns · 1 foreign key

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `device_id` | `UUID` | No | REFERENCES `devices`(`id`) · NOT NULL |  | The device |
| `resource_type` | `VARCHAR(40)` | No | NOT NULL | `medicines` · `batches` · `stock` · `customers` · `settings` · `permissions` |  |
| `last_version` | `BIGINT` | No | NOT NULL · DEFAULT 0 |  | The highest version pulled for this resource |
| `last_pulled_at` | `TIMESTAMPTZ` | Yes | NULLABLE |  | When it was last pulled |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Last update |

**Indexes:** UQ (device_id, resource_type).

**References**

- → `device_id` references `devices`(`id`)

**Notes:** The client records the new cursor only after a successful apply. Pull is scoped by the caller's permissions — a cashier's device never pulls clinical notes it may not read.

---

What a device is permitted to pull.

### 13.4 `device_data_scopes`

9 columns · 3 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `device_id` | `UUID` | No | REFERENCES `devices`(`id`) · NOT NULL |  | The device |
| `resource_type` | `VARCHAR(40)` | No | NOT NULL |  | The resource scoped |
| `scope_level` | `VARCHAR(20)` | No | NOT NULL · DEFAULT 'full' | `full` · `minimal` · `none` |  |
| `staff_member_id` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | The bound staff member, if any |
| `include_phi` | `BOOLEAN` | No | NOT NULL · DEFAULT false |  | Whether PHI may be pulled |
| `granted_by` | `UUID` | Yes | REFERENCES `staff_members`(`id`) · NULLABLE |  | Who granted the scope |
| `granted_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Grant time |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (scope_level IN ('full','minimal','none')); CHECK (NOT include_phi) unless the device is bound to a role holding prescriptions.clinical_notes.view.

**Indexes:** UQ (device_id, resource_type, staff_member_id).

**References**

- → `device_id` references `devices`(`id`)
- → `staff_member_id` references `staff_members`(`id`)
- → `granted_by` references `staff_members`(`id`)

**Notes:** Clinical notes, attachments and prescription images are never cached offline in v1 (F-110). include_phi defaults to false and is the enforcement point for that rule.

---

Append-only audit trail. Written for every financial, stock, prescription and permission action.

### 13.5 `audit_logs`

17 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `actor_id` | `UUID` | Yes | NULLABLE |  | Who acted. NULL for a system action. A **soft reference** — see the note below |
| `actor_role` | `VARCHAR(50)` | Yes | NULLABLE |  | The role at the time of the action |
| `action` | `VARCHAR(80)` | No | NOT NULL · INDEXED |  | e.g. sale.posted, role.permission_granted, batch.override |
| `entity_type` | `VARCHAR(40)` | No | NOT NULL · INDEXED |  | The kind of entity acted on |
| `entity_id` | `UUID` | Yes | NULLABLE · INDEXED |  | The entity acted on |
| `before_data` | `JSONB` | Yes | NULLABLE |  | The state before |
| `after_data` | `JSONB` | Yes | NULLABLE |  | The state after |
| `reason` | `TEXT` | Yes | NULLABLE |  | The stated reason, e.g. a batch override |
| `ip_address` | `INET` | Yes | NULLABLE |  | Client IP |
| `user_agent` | `TEXT` | Yes | NULLABLE |  | Client user agent |
| `device_id` | `UUID` | Yes | NULLABLE |  | The terminal. A **soft reference** — see the note below |
| `correlation_id` | `VARCHAR(64)` | Yes | NULLABLE · INDEXED |  | Ties related log lines together |
| `occurred_at` | `TIMESTAMPTZ` | No | NOT NULL · INDEXED |  | When the action happened |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |
| `prev_hash` | `VARCHAR(64)` | Yes | NULLABLE |  | The hash chain: the previous row's `row_hash` |
| `row_hash` | `VARCHAR(64)` | Yes | NULLABLE · INDEXED |  | The hash chain: this row's own SHA-256 |

**Indexes:** IDX (actor_id, occurred_at DESC); IDX (entity_type, entity_id, occurred_at DESC); IDX (action, occurred_at DESC); IDX (occurred_at DESC); IDX (row_hash).

**Notes:** Append-only at the application and database level (F-127). No UPDATE, no DELETE. A batch override writes a row with the actor, the batch chosen, the batch skipped and the reason (F-13).

**The hash chain (Phase 8).** `prev_hash` and `row_hash` make the trail
tamper-**evident**. See §14.5 for the full description. Both columns are
written by the `bunotiq_audit_chain()` trigger, never by the application.

`actor_id` and `device_id` are **soft references** — plain UUIDs with no
foreign key. An `ON DELETE SET NULL` foreign key would implement a
staff-member delete as an **UPDATE** on this table, which the append-only
trigger forbids (`Table audit_logs is append-only; UPDATE is not
permitted`) and which would rewrite evidence besides. An audit row must
survive its actor exactly as it was written; the actor's role is captured
alongside it for that reason. `stock_movements`.`reference_id` gets the
same treatment, its referenced document living in another module.

### 13.5.1 `audit_chain_state`

4 columns · 0 foreign keys

The head of the audit hash chain. **Exactly one row**, keyed on the
constant `1`; a CHECK constraint refuses a second row.

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `INTEGER` | No | PK | `1` | The single row's identity |
| `last_hash` | `VARCHAR(64)` | Yes | NULLABLE |  | The `row_hash` of the most recent row in the chain |
| `row_count` | `BIGINT` | No | NOT NULL · DEFAULT `0` |  | How many rows are in the chain |
| `updated_at` | `TIMESTAMPTZ` | No | NOT NULL · DEFAULT `now()` |  | When the head last moved |

**Notes:** Maintained by the `bunotiq_audit_chain()` trigger on
`audit_logs`. The trigger takes a row lock on this table, which is what
serialises two concurrent inserts into the same chain position. The table
holds no pharmacy data, no PHI and no money — only the integrity state of
the evidence.

---

Authentication and security event log.

### 13.6 `security_events`

12 columns · 0 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `event_type` | `VARCHAR(40)` | No | NOT NULL · INDEXED | `login_success` · `login_failed` · `logout` · `session_revoked` · `password_changed` · `password_reset` · `permission_changed` · `two_factor_enabled` · `two_factor_failed` · `device_registered` · `device_approved` · `device_revoked` · `rate_limit_hit` |  |
| `staff_member_id` | `UUID` | Yes | NULLABLE |  | The subject. A **soft reference** — see the note below |
| `actor_id` | `UUID` | Yes | NULLABLE |  | Who triggered it, when different. A **soft reference** — see the note below |
| `severity` | `VARCHAR(20)` | No | NOT NULL · INDEXED · DEFAULT 'info' | `info` · `warning` · `critical` |  |
| `identifier` | `VARCHAR(255)` | Yes | NULLABLE |  | The identifier submitted, for a failed login |
| `ip_address` | `INET` | Yes | NULLABLE |  | Client IP |
| `user_agent` | `TEXT` | Yes | NULLABLE |  | Client user agent |
| `device_id` | `UUID` | Yes | NULLABLE |  | The terminal. A **soft reference** — see the note below |
| `metadata` | `JSONB` | No | NOT NULL · DEFAULT '{}' |  | Event-specific detail |
| `occurred_at` | `TIMESTAMPTZ` | No | NOT NULL · INDEXED |  | When it happened |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (severity IN ('info','warning','critical')).

**Indexes:** IDX (event_type, occurred_at DESC); IDX (staff_member_id, occurred_at DESC); IDX (ip_address, occurred_at DESC).

**Notes:** Append-only. Separate from audit_logs because security events carry a different retention and alerting rule — a security event should page someone; an audit row is evidence.

`staff_member_id`, `actor_id` and `device_id` are **soft references** for
the same reason as `audit_logs`: the append-only trigger forbids the
UPDATE that an `ON DELETE SET NULL` foreign key would perform.

---

Extension table. Prescription file metadata. The file bytes live **outside the public web root**.

### 13.7 `prescription_attachments`

10 columns · 2 foreign keys

| Column | Type | Null | Constraints | Values | Purpose |
|---|---|---|---|---|---|
| `id` | `UUID` | No | PK |  | Row identity |
| `prescription_id` | `UUID` | No | REFERENCES `prescriptions`(`id`) · NOT NULL |  | The prescription |
| `file_name` | `VARCHAR(255)` | No | NOT NULL |  | The original filename. Never used as a path |
| `stored_path` | `VARCHAR(500)` | No | NOT NULL |  | The generated path outside the web root |
| `content_type` | `VARCHAR(120)` | No | NOT NULL |  | Validated MIME type |
| `file_size` | `INTEGER` | No | NOT NULL |  | Size in bytes |
| `file_hash` | `VARCHAR(128)` | No | NOT NULL |  | SHA-256 of the content, for integrity |
| `description` | `VARCHAR(250)` | Yes | NULLABLE |  | Description |
| `uploaded_by` | `UUID` | No | REFERENCES `staff_members`(`id`) · NOT NULL |  | Who uploaded it |
| `created_at` | `TIMESTAMPTZ` | No | NOT NULL |  | Insert time |

**Constraints:** CHECK (file_size > 0); CHECK (file_size <= 10485760) — 10 MB limit.

**Indexes:** IDX (prescription_id).

**References**

- → `prescription_id` references `prescriptions`(`id`)
- → `uploaded_by` references `staff_members`(`id`)

**Notes:** Files are served through an authorising endpoint, and every access is logged (F-53). Upload validates content type, extension, size and filename. Attachments are never cached offline.

---

## 14. Cross-cutting reference tables

### 14.1 Every table at a glance

| # | Table | Group | Columns | FKs out | Referenced by |
|---:|---|---|---:|---:|---:|
| 1 | `pharmacy_profile` | Config | 18 | 0 | 0 |
| 2 | `business_settings` | Config | 26 | 0 | 0 |
| 3 | `tax_rules` | Config | 14 | 2 | 2 |
| 4 | `payment_methods` | Config | 11 | 0 | 5 |
| 5 | `number_sequences` | Config | 11 | 0 | 0 |
| 6 | `locations` | Config | 9 | 0 | 13 |
| 7 | `bank_accounts` | Config | 11 | 0 | 0 |
| 8 | `appearance_settings` | Config | 4 | 0 | 0 |
| 9 | `staff_members` | Access | 19 | 1 | 49 |
| 10 | `roles` | Access | 8 | 0 | 2 |
| 11 | `permissions` | Access | 7 | 0 | 1 |
| 12 | `staff_roles` | Access | 5 | 3 | 0 |
| 13 | `role_permissions` | Access | 5 | 3 | 0 |
| 14 | `staff_sessions` | Access | 13 | 3 | 1 |
| 15 | `login_attempts` | Access | 8 | 2 | 0 |
| 16 | `staff_2fa` | Access | 11 | 1 | 0 |
| 17 | `staff_password_resets` | Access | 6 | 1 | 0 |
| 18 | `categories` | Catalogue | 10 | 1 | 3 |
| 19 | `brands` | Catalogue | 8 | 0 | 1 |
| 20 | `units` | Catalogue | 10 | 0 | 14 |
| 21 | `medicine_forms` | Catalogue | 9 | 0 | 1 |
| 22 | `manufacturers` | Catalogue | 8 | 0 | 2 |
| 23 | `medicines` | Catalogue | 26 | 8 | 15 |
| 24 | `medicine_barcodes` | Catalogue | 9 | 1 | 0 |
| 25 | `medicine_unit_conversions` | Catalogue | 9 | 3 | 0 |
| 26 | `suppliers` | Purchasing | 16 | 1 | 5 |
| 27 | `purchase_orders` | Purchasing | 17 | 4 | 3 |
| 28 | `purchase_order_items` | Purchasing | 15 | 3 | 0 |
| 29 | `purchases` | Purchasing | 25 | 4 | 4 |
| 30 | `purchase_items` | Purchasing | 20 | 3 | 2 |
| 31 | `goods_receipts` | Purchasing | 17 | 6 | 1 |
| 32 | `goods_receipt_items` | Purchasing | 16 | 5 | 1 |
| 33 | `purchase_returns` | Purchasing | 17 | 4 | 1 |
| 34 | `purchase_return_items` | Purchasing | 12 | 5 | 0 |
| 35 | `medicine_batches` | Stock | 18 | 6 | 11 |
| 36 | `stock_levels` | Stock | 11 | 3 | 0 |
| 37 | `stock_movements` | Stock | 17 | 4 | 1 |
| 38 | `stock_adjustments` | Stock | 15 | 3 | 1 |
| 39 | `stock_adjustment_items` | Stock | 11 | 3 | 0 |
| 40 | `stock_transfers` | Stock | 15 | 3 | 1 |
| 41 | `stock_transfer_items` | Stock | 10 | 4 | 0 |
| 42 | `stock_counts` | Stock | 14 | 3 | 1 |
| 43 | `stock_count_items` | Stock | 11 | 3 | 0 |
| 44 | `customer_groups` | Customers | 10 | 0 | 1 |
| 45 | `customers` | Customers | 17 | 2 | 5 |
| 46 | `customer_transactions` | Customers | 15 | 2 | 0 |
| 47 | `sales` | Sales | 30 | 6 | 5 |
| 48 | `sale_items` | Sales | 23 | 5 | 2 |
| 49 | `sale_payments` | Sales | 14 | 3 | 0 |
| 50 | `sale_returns` | Sales | 22 | 6 | 1 |
| 51 | `sale_return_items` | Sales | 16 | 5 | 0 |
| 52 | `quotations` | Sales | 21 | 4 | 1 |
| 53 | `quotation_items` | Sales | 17 | 4 | 0 |
| 54 | `prescriptions` | Prescriptions | 22 | 2 | 4 |
| 55 | `prescription_items` | Prescriptions | 15 | 3 | 1 |
| 56 | `dispensings` | Prescriptions | 8 | 3 | 1 |
| 57 | `dispensing_items` | Prescriptions | 13 | 6 | 0 |
| 58 | `cash_registers` | Finance | 7 | 1 | 1 |
| 59 | `cash_register_sessions` | Finance | 19 | 4 | 5 |
| 60 | `cash_movements` | Finance | 14 | 2 | 0 |
| 61 | `expenses` | Finance | 17 | 3 | 0 |
| 62 | `income_entries` | Finance | 16 | 3 | 0 |
| 63 | `financial_transactions` | Finance | 16 | 2 | 0 |
| 64 | `notifications` | Notifications | 14 | 0 | 1 |
| 65 | `notification_recipients` | Notifications | 7 | 2 | 0 |
| 66 | `devices` | Devices & audit | 17 | 3 | 9 |
| 67 | `sync_operations` | Devices & audit | 16 | 1 | 0 |
| 68 | `sync_cursors` | Devices & audit | 6 | 1 | 0 |
| 69 | `device_data_scopes` | Devices & audit | 9 | 3 | 0 |
| 70 | `audit_logs` | Devices & audit | 15 | 2 | 0 |
| 71 | `security_events` | Devices & audit | 12 | 3 | 0 |
| 72 | `prescription_attachments` | Devices & audit | 10 | 2 | 0 |

### 14.2 Idempotency keys

Every table that accepts an `Idempotency-Key` header carries the key as a
`UNIQUE` column. A repeat submission returns the original record.

| Table | Column |
|---|---|
| `sales` | `idempotency_key` |
| `sale_payments` | `idempotency_key` |
| `sale_returns` | `idempotency_key` |
| `stock_adjustments` | `idempotency_key` |
| `stock_transfers` | `idempotency_key` |
| `stock_counts` | `idempotency_key` |
| `purchases` | `idempotency_key` |
| `purchase_returns` | `idempotency_key` |
| `expenses` | `idempotency_key` |
| `income_entries` | `idempotency_key` |
| `prescriptions` | `idempotency_key` |
| `stock_movements` | `idempotency_key` |
| `sync_operations` | `idempotency_key` |

### 14.3 Reference number sequences

All business numbers are minted server-side from `number_sequences`. The
offline client never mints one.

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
| Prescription | `RX-{YYYY}-{NNNN}` | `RX-2026-0001` |
| Customer | `CUS-{NNNN}` | `CUS-0001` |
| Supplier | `SUP-{NNNN}` | `SUP-0001` |
| Medicine SKU | `MED-{NNNN}` | `MED-0001` |
| Financial ledger | `TXN-{YYYY}-{NNNN}` | `TXN-2026-0001` |
| Customer ledger | `CTX-{YYYY}-{NNNN}` | `CTX-2026-0001` |

### 14.4 Immutability tiers

The tier says how hard the row is to change. The **enforcement** column
says how that is actually kept — a tier that is only a convention is not
a guarantee, so the two are never conflated.

| Tier | Tables | Enforcement |
|---|---|---|
| **Append-only** | `audit_logs`, `security_events`, `sync_operations`, `customer_transactions`, `dispensings`, `dispensing_items`, `stock_movements`, `sale_payments` | `bunotiq_append_only()` trigger — a `BEFORE UPDATE OR DELETE` trigger that raises. Attached in `0002`, `0007`, `0008`, `0009` and `0011` |
| **Money immutable, lifecycle mutable** | `sales` | `bunotiq_sales_money_immutable()` trigger (`0011`). The money columns are refused outright; only the documented lifecycle transitions — a void, a return, a payment — may change the row |
| **Immutable after posting** | `sale_items`, `cash_movements`, `purchases`, `expenses`, `income_entries`, `financial_transactions` | Application rule. A correction is a reversal row, never an `UPDATE` |
| **Mutable** | `medicines`, `customers`, `staff_members`, `roles`, settings | Ordinary `UPDATE`, audited |

**`stock_movements` is no longer a gap.** It was specified as
append-only — a movement is evidence — but `0003` built the table
without the guard that `0002` gives the audit tables, so the rows were
only protected by the application rule "never update a movement", which
is a convention and not a guarantee. **Migration `0011` attached
`trg_stock_movements_append_only`**, and the guarantee is now a
database-level fact. The earlier version of this section described the
gap; that paragraph is obsolete and the gap is closed.

**`sales` and `sale_payments` moved under a trigger in Phase 8.** They
were the last two tables on the money path that the database did not
protect. A sale is not fully static — a void marks it `voided`, a return
moves it to `returned`, and a payment recomputes what has been paid — so
the plain append-only trigger would have broken correct behaviour. The
`bunotiq_sales_money_immutable()` trigger therefore refuses **any**
change to `subtotal`, `line_discount_total`, `invoice_discount_amount`,
`tax_total`, `rounding_amount`, `grand_total` and `currency_code`, and
refuses any UPDATE that does not actually move `status` or
`payment_status`. The money on a posted invoice is now a guarantee
rather than a convention, and the lifecycle the application depends on
still works.

**The Finance rows are immutable by a rule, not by a trigger.** An expense
and an income entry keep their amount once posted; a mistake is a
cancellation, which moves the row to `cancelled` and writes a **reversing**
cash movement and a **reversing** ledger row. So the correction is visible
in the ledger rather than the row simply vanishing — but the protection is
the application rule, exactly as for `sale_items`, not the
`bunotiq_append_only()` trigger the audit tables carry.
`financial_transactions` is the **ledger** over the source records: a row
is never edited, and a correction is another row.

### 14.5 The audit hash chain

`audit_logs` carries two columns beyond the ordinary audit fields:

| Column | Type | What it holds |
|---|---|---|
| `prev_hash` | `VARCHAR(64)` | The `row_hash` of the row before it in the chain |
| `row_hash` | `VARCHAR(64)` | The SHA-256 of this row's own contents together with `prev_hash` |

The chain is maintained by the `bunotiq_audit_chain()` trigger on
`audit_logs` — a `BEFORE INSERT` trigger that computes the hash and
records the new head in `audit_chain_state`. The trigger takes a row lock
on `audit_chain_state`, which is what serialises two concurrent inserts
into the same chain position.

**The hash is computed by the database, not by the application.** An
application that computed its own hash could be asked to compute a
different one; the trigger cannot be.

**Why the chain exists when there is already an append-only trigger.**
The trigger stops an `UPDATE` and a `DELETE`. It cannot stop a
`TRUNCATE`, a `DROP TRIGGER` by a superuser, or a row written with a
false story. The chain makes that tampering **detectable**: change or
remove any row and every hash after it no longer matches.

`audit_chain_state` is a single row, keyed on the constant `1`, holding
the chain's current head and row count. It holds no pharmacy data, no
PHI and no money — only the integrity state of the evidence.

`GET /api/v1/audit-logs/verify` recomputes the chain and reports the
first break; `POST /api/v1/audit-logs/verify/rebuild` recomputes it over
the rows as they stand, and is itself audited. Both need
`audit_logs.verify`, which is separate from `audit_logs.view`: a staff
member who may read the trail does not thereby gain the ability to
re-hash it.

---

## 15. Next

1. **Every contracted table is built.** The last of them — the two
   `bank_accounts` and `appearance_settings` tables — arrived with
   migration `0018_bank_and_appearance.py` in Phase 9 Wave 7, and
   migration `0017_seed_notifications_view` seeded the permission key
   the notifications router's guard reads. Nothing is left
   "contracted but not built" in §1.1.
2. Keep `docs/database-planning.md` §3 as the source of truth. When a
   column changes there, re-run `python docs/_extract_erd.py` and
   `python docs/_build_dict.py`.
