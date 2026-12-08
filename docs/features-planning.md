# BunotiQ Pharmacy POS — Features Planning

**Version:** 1.2 · **Updated:** 8 December 2026

The feature list and the work each one requires. Rules live in
`docs/product-specifications.md`; working agreements in `AGENTS.md`.

`B` = backend · `F` = frontend · `D` = data · `T` = test

---

## 1. Authentication & access

- [ ] **F-01 Staff login** — B: `POST /api/v1/auth/login`, Argon2id verify, `staff_sessions` row storing a token **hash**, `HttpOnly`/`Secure`/`SameSite=Lax` cookie, session rotate on login, write `login_attempts`. F: wire `login-form.tsx`; same error for wrong password and unknown user.
- [ ] **F-02 Session lifecycle** — B: enforce inactivity timeout (30 min) and absolute expiry server-side; logout deletes the row. F: 401 handler redirects to `/login` preserving the URL.
- [ ] **F-03 Session revocation** — B: invalidate sessions when a member is disabled, their role changes, or their password changes; audit row.
- [ ] **F-04 Password policy & reset** — B: settings-driven policy (min 8, uppercase, numbers), owner-driven reset, 30-min token TTL stored hashed. F: wire `forgot-password-form.tsx`; `/register` becomes owner-driven staff creation.
- [ ] **F-05 Login rate limiting** — B: 5 attempts default, backoff not permanent lock, owner recovery path.
- [ ] **F-06 Two-factor authentication** — B: `staff_2fa`, TOTP enrolment and verify. F: settings toggle; 2FA prompt in the login flow.
- [ ] **F-07 Role & permission model** — B: `roles`, `permissions`, `staff_roles`, `role_permissions`; `require_permission()` dependency; seed all 70 permissions from `app/core/permissions.py` — **the Administrator currently has all 70**; the catalogue is 70 keys in 15 groups and 184 grants are seeded (administrator 70, pharmacist 41, cashier 14, inventory-clerk 21, manager 38).
- [ ] **F-08 Clinical-notes separation** — B: `prescriptions.clinical_notes.view` checked separately from `prescriptions.view`; filter list responses. F: hide the "Clinical Notes" panel — the detail page renders it unconditionally today.
- [ ] **F-09 Permission-gated navigation** — F: add a `permission` field to every `nav-data.ts` item; filter the sidebar by effective permissions.

## 2. Point of Sale — the critical path

- [ ] **F-10 Medicine search** — B: `GET /api/v1/medicines?search=` over name, generic, SKU, barcode, brand, category; exact barcode lookup. F: debounced search; **add barcode matching — the POS matches only name/generic/category while the UI claims the scanner works**.
- [ ] **F-11 Category filter chips** — F: derive chips from the result set, single-select, "All" default.
- [ ] **F-12 Batch selection & FEFO** — B: sellable batches only, with available quantity; FEFO selection server-side; split a line across batches when quantity exceeds one. F: batch picker showing expiry and remaining quantity per batch, expiry ascending, expired excluded.
- [ ] **F-13 Manual batch override** — B: permission-gated override; audit row with actor, batch chosen, batch skipped, reason. F: "Other batch" option hidden without permission.
- [ ] **F-14 Cart state** — F: add Redux Toolkit, `cartSlice`, one `calculateTotals()` helper used by every mutation; persist across refresh.
- [ ] **F-15 Held / parked sale** — F: `heldSales` slice, "Hold order" control, held-orders drawer, resume restores the cart.
- [ ] **F-16 Cart line display** — F: show name, batch number, expiry, available quantity, unit price, line total — **batch and expiry are invisible at the point of sale today**.
- [ ] **F-17 Pricing authority** — B: server resolves unit price from the batch, falling back to the medicine default; recomputes every total; client values ignored, not compared. F: remove the hardcoded price list.
- [ ] **F-18 Customer-group discount** — B: apply at line level before tax, capped by `max_discount_percent` and `sales.discount.apply`. F: show the discount line — **the POS applies no discount at all today**.
- [x] **F-19 Tax resolution** — B: resolve from `tax_rules`, honour `tax_included_in_price` and the Sales/Exempt/Purchase type. F: **remove the hardcoded `TAX_RATE = 0.1`**. **Done**: the hardcoded rate is gone — `pricing_service` resolves the rule server-side.
- [ ] **F-20 Calculation order** — B: one pricing service, one rounding rule applied once, recorded in `rounding_amount`. Order: unit price → line discount → tax base → tax → line total → invoice discount → rounding → grand total.
- [ ] **F-21 Payment capture** — B: `payments[]` on the sale, change computed server-side, store credit bounded by the customer balance, explicit overpayment policy. F: build a payment stage — **there is none today; both footer buttons clear the cart**.
- [ ] **F-22 Checkout transaction** — B: one transaction — lock stock `FOR UPDATE`, verify quantity, allocate `sale_number` from `number_sequences`, insert sale, items, payments, stock movements, stock level update, customer transaction, cash movement, audit row. All or nothing.
- [ ] **F-23 Idempotency** — B: store the key with the sale; a repeat returns the original. F: generate the key when checkout begins, reuse on every retry.
- [ ] **F-24 Cart validation endpoint** — B: `POST /api/v1/sales/validate` — validate every line, recompute totals, suggest a FEFO batch, return per-line machine-readable codes.
- [ ] **F-25 Receipt & print** — F: render from the server response; four print layouts (Thermal 80mm, Thermal 58mm, A4, Letter); honour Invoice Settings toggles; no clipping from default margins.
- [ ] **F-26 Clear cart** — F: separate explicit "Clear cart" action with a confirmation dialog — **the "Receipt" button must not silently discard the cart**.

## 3. Inventory & stock

- [ ] **F-27 Medicine catalogue** — B: `medicines`, `medicine_barcodes` (multiple per medicine, unique server-wide), `medicine_unit_conversions` (per medicine, never global). F: wire `add-medicine-modal.tsx`; **populate category/brand/unit dropdowns from the API — they list 6 of 10, 5 of 6 and 5 of 8**.
- [ ] **F-28 Reference data management** — B: CRUD for categories (10), brands (6), units (8), forms, manufacturers; seed the canonical lists. F: wire the three list pages.
- [ ] **F-29 Generic vs dosage form** — B: separate `generic_name` (INN) from `form_id` (dosage form). F: rename the POS field — **it binds `generic` to the dosage form while inventory binds it to the INN name**.
- [ ] **F-30 Batch management** — B: `medicine_batches` with batch number, manufacture/expiry dates, unit cost, selling price, MRP. F: a batch-creation path — **the Batches page is read-only and nothing in the UI can create a batch**, while adjustments and transfers reference batches by free text.
- [ ] **F-31 Batch status** — B: `active` | `expired` | `recalled` | `quarantined`; expiry status **computed** from `expiry_date`, never stored; a nightly job marks expired batches.
- [ ] **F-32 Stock levels** — B: `stock_levels` per (batch, location) with on-hand, reserved, available and a `version` column. F: wire the Stock Levels page — **it shows a Reserved column the POS ignores**.
- [x] **F-129 Low-stock filter** — B: `stock_status=low` on `GET /api/v1/medicines` and `GET /api/v1/stock`; one definition of "low". **Done in Phase 9 Wave 1**: the `low` filter now works on both lists. The value is a **closed set** — `in_stock`, `low`, `out_of_stock` — so an unrecognised value is a `422` at the edge rather than a filter that silently returns every row, which is what it used to do. The definition lives in `backend/app/services/stock_status_service.py`, and the dashboard's `low_stock_count` reads the **same** module, so the count on the dashboard and the rows on the filtered list can never disagree.
- [ ] **F-33 Stock ledger** — B: append-only `stock_movements` with type, delta, cost snapshot, reference, actor, device, idempotency key; **never edited — a mistake is a reversing movement**. F: a movement history per batch. T: nightly reconciliation against `stock_levels`.
- [ ] **F-34 Negative stock prevention** — B: a `CHECK (quantity_on_hand >= 0)` constraint at the database level.
- [ ] **F-35 Stock adjustments** — B: `stock_adjustments` + items, batch-specific, mandatory reason; types `addition` | `subtraction` | `expiry` | `damage` **plus `restock`**; `quantity_before`/`quantity_after` recomputed server-side. F: wire `new-adjustment-modal.tsx`; **the summary tiles must include all types — `Expiry` has records but no tile**. **Done**: `POST /api/v1/stock-adjustments` is served and `/inventory/adjustments` lists the server's own adjustments with all **five** types in the filter, the signed total quantity, the reason and the location. The adjustment is created **posted** — there is no draft, because a document that has moved nothing yet is a piece of paper. The **type decides the direction** and the quantity on the wire is positive: a subtraction of 2 sends `quantity: 2.000` and `adjustment_type: "subtraction"`, because "remove two" and "add minus two" are two readings of one field (DEC-37).
- [ ] **F-36 Stock transfers** — B: `stock_transfers` + items, batch-specific; source must not go negative at creation; in-transit is a distinct bucket; outgoing movement at dispatch, incoming at receipt. **Done**: `POST /api/v1/stock-transfers` creates the document in `draft` and checks the source can cover it without moving anything; `/dispatch` writes the `transfer_out` movement at the source and `/receive` writes the `transfer_in` movement at the destination. The two movements are **equal and opposite**, and the two phases are **separately idempotent** — a retried dispatch returns the transfer that was already dispatched rather than taking the stock out twice. The page offers both acts, because a transfer has two.
- [ ] **F-37 Stock counts** — B: `stock_counts` + items; a posted count produces adjustment movements. **Done**: `POST /api/v1/stock-counts` opens a count in `draft` and `POST /api/v1/stock-counts/{id}/post` **snapshots** the system's quantity into `expected_quantity` under the same row lock and writes one `stock_count` movement per varying line. The snapshot is taken at **posting**, not at opening, so a shelf sold from in between cannot rewrite what the count found. A line whose counted quantity is null was **not counted** — it posts no movement at all, which is not the same as counted as zero.
- [ ] **F-38 Expiry management** — B: expiry source and a daily near-expiry notification job. F: wire `inventory/expiry` and `reports/expiry`.
- [ ] **F-39 Barcode management** — B: `medicine_barcodes` CRUD. F: **the barcode SVG is decorative (FNV-1a + LCG) and cannot be scanned** — generate a real code or render the stored value.

## 4. Purchases

- [ ] **F-40 Suppliers** — B: `suppliers` CRUD, `SUP-{NNNN}` codes. F: wire `add-supplier-modal.tsx` and the Suppliers page.
- [ ] **F-41 Purchase order** — B: `purchase_orders`; lifecycle `draft` → `pending_approval` → `approved` → `in_transit` → `received` → `cancelled`; only an approved PO may be received against.
- [ ] **F-42 PO line items** — B: `purchase_order_items`, editable. F: **the PO modal has no line-item grid at all**, which makes the Amount and the GRN comparison unimplementable.
- [ ] **F-43 PO approval** — B: permission-gated transition on `purchases.approve_orders`; audit row. F: an Approve action visible only to permitted roles.
- [ ] **F-44 Purchase** — B: `purchases` + `purchase_items`, `PUR-{YYYY}-{NNNN}` codes; status `draft` | `posted` | `partially_paid` | `paid` | `cancelled`.
- [ ] **F-45 Independent status axes** — B: payment status and goods-receipt status are separate columns — **Partial payment with Received goods is valid and the UI already renders it**.
- [ ] **F-46 Goods receipt** — B: `goods_receipts` + items recording batch, manufacture/expiry dates, quantity, unit cost, unit; **posting must create the `medicine_batches` rows**; partial receipt supported. F: wire `create-grn-modal.tsx`; **the "PO #" column holds `PUR-` values — fix the label**.
- [ ] **F-47 Purchase returns** — B: `purchase_returns` + items, tied to a purchase and a batch, mandatory reason from a controlled list; **credit is not issued until approved**. F: wire `create-return-modal.tsx` with the five controlled reasons.

## 5. Prescriptions

- [ ] **F-48 Prescription record** — B: `prescriptions`, `RX-{YYYY}-{NNNN}` codes; status `received` | `partially_dispensed` | `dispensed` | `cancelled` | `expired`.
- [ ] **F-49 Prescription line items** — B: `prescription_items` with dosage, frequency, duration, quantity, instructions. F: **the add modal asks only for a count of medicines**, so it cannot record which were prescribed.
- [ ] **F-50 Validity & expiry** — B: valid until `issue_date + validity_days` (default 30); expiry runs as a **scheduled job**, not a lazy read-time check, with a System-attributed history entry.
- [ ] **F-51 Dispensing** — B: `dispensings` + items; updates the prescription status **in the same transaction** as the sale; partial dispensing is a first-class outcome. F: wire `dispense-prescription-modal.tsx` — **it has no price, no payment, no batch selection and no stock effect**.
- [ ] **F-52 Prescription-required gate** — B: reject selling a `requires_prescription` medicine without an attached prescription, with a distinct code. F: warn in the POS when none is attached.
- [ ] **F-53 Clinical notes & attachments** — B: permission check; files stored **outside the public web root** and served through an authorising endpoint; access logged. F: gate the "Clinical Notes" panel.
- [ ] **F-54 Prescription print** — F: wire `prescription-output-modal.tsx`; a print layout that fits the paper width.

## 6. Customers

- [ ] **F-55 Customer master** — B: `customers`, `CUS-{NNNN}` codes, type `walk_in` | `customer` | `patient`. F: wire `add-customer-modal.tsx`.
- [ ] **F-56 Walk-in customer** — B: one seeded walk-in record; the POS defaults to it — **a new row is never created per sale**.
- [ ] **F-57 Customer groups** — B: `customer_groups` with `discount_percent` and `max_discount_percent`, both enforced server-side; seed the six groups. F: wire `add-group-modal.tsx`; **unify "Senior" and "Senior Citizen" — the customer list and reports page disagree**.
- [ ] **F-58 Customer ledger** — B: `customer_transactions` with `CTX-{YYYY}-{NNNN}` codes; `current_balance` derived, never edited. F: wire `customers/transactions`.
- [ ] **F-59 Credit sale** — B: validate the credit tender against the outstanding balance at checkout; post a ledger entry. F: a credit option in the payment stage.
- [ ] **F-60 Customer statistics** — B: total purchases and balance computed in the list response. F: wire the Customers page columns.
- [ ] **F-61 Customer reports** — B: revenue by group, top customers, new customers per month; volume separated from outstanding balance. F: wire `reports/customers`.

## 7. Finance

- [ ] **F-62 Payment methods** — B: `payment_methods` CRUD. F: wire `payment-methods.tsx`; **"Online" and "Mixed" appear in transaction data but are not configured methods — "Mixed" is a derived display value**.
- [ ] **F-63 Cash register session** — B: `cash_registers` + `cash_register_sessions`; opened by a named staff member with an opening float; status `open` | `closed` | `reviewed`.
- [ ] **F-64 Cash movements** — B: `cash_movements`; every cash sale posts one, description `"Sale - {invoice_number}"`, written **inside the checkout transaction**.
- [ ] **F-65 Close register & variance** — B: close endpoint computing expected vs counted cash and recording the variance. F: **the "Close Register" button has no model behind it**.
- [ ] **F-66 Expense & withdrawal** — B: `expenses` with a category and method; `Expense` and `Withdrawal` are **distinct movement types**. F: wire `add-expense-modal.tsx`.
- [ ] **F-67 Other income** — B: `income_entries`, source `sales` | `services` | `refunds` | `other`. F: wire the Income page; **its "Other" aggregate is `Refunds + Other` — document it, do not leave it accidental**.
- [ ] **F-68 Financial transactions ledger** — B: `financial_transactions` as a **traceable register over** source records, not a replacement; `TXN-{YYYY}-{NNNN}` codes; the `code` column is the cross-module join key. F: wire `finance/transactions`.

## 8. Reports

- [ ] **F-69 Report shell** — F: date range filter with Apply, a total-stat row and Export — the existing shell already establishes this; wire `report-filters.tsx`, `report-stat.tsx`, `report-table.tsx` to API data.
- [ ] **F-70 Sales report** — B: net sales account for posted returns and voids; by cashier; top medicines; monthly trend. F: wire `reports/sales`.
- [ ] **F-71 Purchase report** — B: received separated from ordered; by category; top suppliers; trend. F: wire `reports/purchases`.
- [ ] **F-72 Inventory report** — B: on-hand, reserved and available as distinct figures; value, by category, low and out of stock. F: wire `reports/inventory`.
- [ ] **F-73 Expiry report** — B: grouped by actual expiry date and remaining quantity, with value at risk. F: wire `reports/expiry`.
- [ ] **F-74 Profit & loss** — B: revenue = posted sales − returns − discounts; COGS = Σ `unit_cost_snapshot × quantity`; gross and net profit per the spec formula — **historical COGS is never derived from a current purchase price**. F: wire `reports/profit-loss`. T: verify against a hand-computed month.
- [ ] **F-75 Tax report** — B: sales tax collected, purchase tax paid, net liability — from tax snapshots, not recomputed. F: wire `reports/tax`.
- [ ] **F-76 Customer report** — B: revenue by group, top customers, new customers per month. F: wire `reports/customers` — **it renders both "Senior" and "Senior Citizen"**.
- [ ] **F-77 Dashboard metrics** — B: `GET /api/v1/dashboard`; the eight tiles **computed from the database, not hardcoded**, each with a delta against a **documented** comparison window. F: wire the dashboard page.

## 9. Dashboard

- [ ] **F-78 Dashboard layout** — F: keep the tile grid, chart, donut, expiry/low-stock alerts, prescription queue, recent sales, top selling, pharmacy pulse; replace every static array with API data.
- [ ] **F-79 Quick actions** — F: route to New Sale, Add Medicine, New Purchase, New Customer, Record Expense, Add Prescription.
- [ ] **F-80 Alerts** — B: low-stock and expiry alert queries. F: wire the components — the expiry panel shows static rows today.

## 10. Staff & roles

- [ ] **F-81 Staff list** — B: `staff_members` CRUD. F: wire `staff/page.tsx` and `add-member-modal.tsx`.
- [ ] **F-82 Role list & detail** — B: `roles` CRUD. F: wire `roles/page.tsx`; **replace the hardcoded "All Access" tag with a computed indicator**.
- [ ] **F-83 Permission editor** — B: audited `role_permissions` update endpoint. F: wire `staff/permissions/page.tsx` with the checkbox and group components. T: a toggle takes effect on the next request, not after re-login.
- [ ] **F-84 Owner bootstrap** — B: a runtime bootstrap flow for the first owner account — **no hardcoded password in source control**.

## 11. Notifications

- [x] **F-85 Notification generation** — B: `notifications` + `notification_recipients`; types `low_stock` | `expiry` | `sale` | `purchase` | `system`; severity `info` | `warning` | `critical`; a worker raising low-stock and expiry alerts. **Done**: the two tables are built (`0016`), the generator runs on the same cron entry as the expiry job, and it raises **one notification per condition** — a `dedupe_key` under a partial unique index stops the same alert being raised every night, and a condition that was resolved and came back raises a new one.
- [x] **F-86 Notification centre** — F: wire `notifications/page.tsx`; **the topbar bell and the Notifications page read two different hardcoded arrays — they must read one source**. **Done**: both now call `GET /api/v1/notifications`, so they cannot disagree about what is in the inbox. The bell's three invented rows are gone, and its failure state is deliberately **not** "0 unread" — a failed request sets the count to unknown rather than to a figure that would read as "nothing to do".
- [x] **F-87 Per-recipient delivery** — B: recipient rows with `read_at` and `dismissed_at`; filtering by recipient on read. **Done**: the inbox query **starts** at `notification_recipients` and is bounded by the caller's own id, so there is no global "seen" flag that one person's reading would clear for everybody else. A notification addressed to somebody else is `404 notification.not_found` — the same answer as one that does not exist, so a member cannot learn of another member's notifications by guessing ids. Dismissing also reads, so the badge does not stay lit for something already answered.
- [x] **F-88 Notification settings** — F: wire `notification-preferences.tsx` to `staff_members`. **Done**: the settings screen reads and writes `GET`/`PATCH /api/v1/notifications/preferences`, which read and write the `staff_members.notification_preferences` column. The endpoint takes **no member id**, so the row written is the one the session belongs to; an unknown key is `422 validation.failed` rather than a setting that is stored and never read; and **absent means on**, so a member who has never opened the screen still receives the alerts.

## 12. Settings

- [x] **F-89 Pharmacy profile** — B: `pharmacy_profile`. F: wire `settings/pharmacy`; the logo and name appear on receipts. **Done**: `GET`/`PATCH /api/v1/settings/pharmacy` are served and `/settings/pharmacy` reads and edits the pharmacy's own row.
- [ ] **F-90 Business settings** — B: `business_settings` — business identity, invoice prefix, currency, timezone. F: wire `settings/business`.
- [ ] **F-91 General settings** — F: wire `settings/general`; **the language dropdown lists five languages with no behaviour behind any — reduce it to `en` + `bn`** and wire it to the same source as the header switcher.
- [x] **F-92 Tax settings** — B: `tax_rules` CRUD with rate, type and `tax_included_in_price`. F: wire `tax-rules-table.tsx`. **Done**: the five `/api/v1/tax-rules` routes are served and `/settings/tax` lists, creates, deactivates and re-defaults the shop's own rules.
- [x] **F-93 Payment settings** — B: payment method configuration, enabled methods, change handling, overpayment policy. F: wire `payment-methods.tsx`. **Done in Phase 9 Wave 7**: `GET /api/v1/payment-methods` is served and `PATCH /api/v1/payment-methods/{id}` switches a tender off. A tender used on a posted sale is **deactivated, never deleted** — the sale's payment row points at it and must keep resolving; and the endpoint refuses to deactivate the **last** active tender, because a shop with no tender cannot take money. The read is `sales.access` (the till needs it); the write is `settings.payment_settings` (turning a tender off is the owner's decision).
- [ ] **F-94 Invoice settings** — B: persisted settings. F: wire `settings/invoice`; the receipt honours logo, tax breakdown, discount lines, pharmacist signature, auto-print, paper size.
- [ ] **F-95 Notification settings** — B: system-wide defaults. F: wire `settings/notifications`.
- [x] **F-96 Security settings** — B: session timeout, login attempts, password policy, 2FA availability — persisted and enforced. F: wire `settings/security`. **Done**: `GET /api/v1/settings/security` reports the policy the server enforces, read from the same constants the password validator, the rate limiter and the session service use. It is **read-only** — the policy is enforced in code, so a toggle that does not change the enforcement would be a lie (DEC-36).
- [x] **F-97 Appearance settings** — F: wire `theme-selector.tsx` and `preset-colors.tsx`; theme persists to `localStorage["bunotiq-theme"]`, initialised by `public/theme-init.js`. **Done in Phase 9 Wave 7**: the palette is read from and written to `GET`/`PUT /api/v1/settings/appearance`. The stored map is an **override** on top of the compiled-in palette in `globals.css` — each key overwrites one CSS custom property on `:root`, so every screen moves at once rather than one subtree. The theme selector is untouched; it still owns light/dark. The editor sends only the tokens the operator actually changed **and** that differ from the server's stored value, so changing one colour does not pin all twelve.
- [x] **F-128 Bank account details** — B: `bank_accounts` — the account customers pay into, and the account printed on an invoice. F: wire the payment settings screen. **Done in Phase 9 Wave 7**: `GET`/`POST /api/v1/settings/bank-accounts` and `PATCH`/`DELETE /api/v1/settings/bank-accounts/{id}` are served, and the screen lists the shop's own accounts. The write is gated on `settings.payment_settings`. A delete is a **soft delete** (`deleted_at`) — the account number is printed on an invoice, and an invoice is paper already handed to a customer, so the row must survive to answer "which account was on invoice PH2601-0001?" (DEC-39). The account number is **redacted from the logs** but carried whole in the response, because the owner has to read it back against the bank's own paperwork.
- [ ] **F-98 Profile & password** — B: `GET/PATCH /api/v1/staff/me`; a password change revokes other sessions. F: wire `profile/page.tsx`.
- [ ] **F-99 Legal & support** — F: wire `privacy`, `terms`, `support` and `legal-doc.tsx`.

## 13. Offline & sync

- [ ] **F-100 Device registration & approval** — B: `devices` with `device_key_hash`, `registered_by`, `approved_by`, `status` `pending`|`active`|`revoked`; identity is a **hashed credential, never a browser fingerprint**. F: an enrolment screen.
- [ ] **F-101 Device revocation & purge** — B: reject a revoked device's push; audit row. F: a purge routine clearing IndexedDB stores and service-worker caches.
- [ ] **F-102 IndexedDB schema** — F: Dexie stores `app_meta`, `medicines`, reference data, `batches`, `stock_snapshots`, `customers`, `payment_methods`, `tax_rules`, `user_permissions`, `settings`, `pending_operations`, `sync_conflicts`, `local_sales`; explicit `version(n).stores(...)`; migrations **must not drop a pending sale**.
- [ ] **F-103 Outbox** — F: `src/lib/offline/outbox.ts`; each operation carries `operation_id`, `device_id`, `operation_type`, `schema_version`, `client_created_at`, `idempotency_key`, `payload_hash`, immutable `payload`, `status`; written **before** any network attempt.
- [ ] **F-104 Sync push** — B: `POST /api/v1/sync/push`; each operation processed in **its own transaction**; `sync_operations` records processed IDs and **returns the previous result** on a duplicate; an altered `payload_hash` is a conflict; revoked devices rejected. F: send operations in creation order.
- [ ] **F-105 Sync pull** — B: `GET /api/v1/sync/pull?cursor=`; `sync_cursors` per (device, resource type); **scoped by permissions**. F: the apply routine; the cursor recorded only after a successful apply.
- [ ] **F-106 Stock conflict policy** — B: the Phase 0 policy implemented server-side, with the allocation recorded; conflicts **never auto-resolved**. F: a conflict review screen; offline stock shown as a **snapshot** with its last-sync time.
- [ ] **F-107 Provisional receipts** — F: a local reference generator; the receipt marked *"Pending sync — provisional receipt"*; the final number appears after sync and the receipt re-prints; both references retained.
- [ ] **F-108 Service worker** — F: cache the app shell and static assets; open the app offline; **avoid caching authenticated API responses indiscriminately**; never treat a cached response as proof a write succeeded; an explicit update flow that **never interrupts a sale**; precache the `en` and `bn` bundles.
- [ ] **F-109 Sync triggers & visibility** — F: sync on app open and foreground return — **not exclusively Background Sync**; a "Sync now" action; a header indicator (idle, syncing, pending, failed, offline); exponential backoff with jitter and a bounded retry count; a permanently failed operation stays **visible to staff**.
- [ ] **F-110 Offline scope enforcement** — F: guard the online-only actions (stock adjustments, purchase receiving, security changes); **clinical notes, attachments and prescription images are never cached offline**.

## 14. Internationalisation

- [ ] **F-111 Message catalogue** — F: `src/i18n/messages/{en,bn}.json`, namespaced by module; extract **per module as that module is touched**, not as a full-app sweep.
- [ ] **F-112 Locale routing** — F: `src/i18n/{routing,request,navigation}.ts` + `src/middleware.ts`; the app moves under a `[locale]` segment; cookie then `Accept-Language`; dynamic `<html lang>`; both locales LTR.
- [ ] **F-113 Language switcher** — F: top-bar switcher showing "English" and "বাংলা"; persists to a cookie and to `staff_members.language`; switches without losing an in-progress cart.
- [ ] **F-114 Locale-aware formatting** — F: **replace the hardcoded `Intl.NumberFormat("en-US", {currency: "USD"})`** with a locale-aware BDT formatter; add the missing date formatter; South Asian grouping; Latin digits; `Asia/Dhaka` business dates.
- [ ] **F-115 Bangla typography** — F: self-hosted Bangla font in `globals.css` — **a CDN will not do, the local install must work offline**; increased line height; audited column widths; deliberate truncation; print layouts re-verified.
- [ ] **F-116 Key parity & lint checks** — F: the build fails if `en.json` and `bn.json` key sets differ; a lint fails on hardcoded user-facing literals; a missing-translation guard renders a visible marker.
- [ ] **F-117 Glossary & translation review** — F: a pharmacy terminology glossary applied identically in the UI and on receipts; machine translation is a **first pass only**, every key reviewed by a native speaker.

## 15. Platform

- [ ] **F-118 API client & error handling** — F: `src/lib/api/`; render machine-readable error codes through the catalogue; **no raw strings or stack traces**.
- [ ] **F-119 Data fetching** — F: TanStack Query for server state; Redux only for transient UI state; **no server entity duplicated in Redux**.
- [ ] **F-120 The eight UI states** — F: loading, empty, failed with retry, permission denied, offline-with-cached, offline-with-no-cache, pending sync, last-synced-at; **a plain "success" for a locally stored sale is prohibited**.
- [x] **F-121 404 handling** — F: `(dashboard)/[...slug]/page.tsx` renders **404 Not Found**, not "Coming soon". *Done: the catch-all is deleted and `(dashboard)/not-found.tsx` says the address is wrong, naming the dashboard as the way back. "Coming soon" was a lie in both directions — it told the operator a mistyped URL was under construction, and it hid a real gap from the developers.*
- [x] **F-122 Backend foundation** — B: **populate `backend/requirements.txt` (currently empty)**; settings from env; PostgreSQL with the first Alembic migration; structured logging with correlation IDs; health and readiness endpoints; Docker Compose; pytest and CI. Create `app/core/`, `app/services/`, `app/repositories/`, `app/workers/`. *Done: settings are composable `pydantic-settings` sections; migration `0001_initial_schema` creates the four Config tables with their seed data; structlog emits one JSON object per line with a `ContextVar`-bound correlation ID and a redaction layer; `/api/v1/health` and `/api/v1/readiness` are live; 55 pytest tests pass against real PostgreSQL; `.github/workflows/backend.yml` runs ruff, mypy strict, pytest and a migration round-trip. `app/core/` and `app/schemas/` exist; `app/services/`, `app/repositories/` and `app/workers/` arrive with the Phase 2+ modules that need them.*
- [x] **F-123 CORS allowlist** — B: **replace `allow_origins=["*"]` with `allow_credentials=True`** in `backend/app/main.py`; the allowlist reads from settings. *Done: `CORS_ORIGINS` is an explicit allowlist, never `*`; `Idempotency-Key`, `X-CSRF-Token` and `X-Correlation-ID` are allowed and `X-Correlation-ID` is exposed.*
- [x] **F-124 Session storage migration** — B: **rewrite the JWT-based `backend/app/config.py`** for opaque server-side sessions; regenerate the secret in `backend/.env`; keep it out of Git. *Done: the JWT configuration is replaced by opaque session settings (`SECRET` is a `SecretStr` with no default, so a missing secret is a startup error). The session store itself lands with Phase 2.*
- [ ] **F-125 Print layouts** — F: Thermal 80mm, Thermal 58mm, A4 and Letter, verified against the actual paper widths.
- [x] **F-126 Backup, restore & deployment** — B: `backend/docker/` — compose, proxy, backup scripts; scheduled encrypted backups, multiple generations, one off the shop computer; non-root container; PostgreSQL not exposed; debug off. T: a backup restores to a clean installation. *Done in Phase 8: the backup is encrypted with a key that is **not** the session secret (`BACKUP_ENCRYPTION_KEY`), the retention policy bounds the generations by both a count and an age, the attachment bytes travel with the database dump, and the cron entries are in `backend/docker/backup/crontab.example`. The **restore drill** (`python -m app.cli restore-drill`) restores the newest generation into a scratch database and verifies the row counts, the schema version, the audit trail's hash chain and the rows a login depends on — never touching the live database. Still outstanding: the reverse proxy.*
- [ ] **F-127 Audit logging** — B: `audit_logs` written for every financial, stock, prescription and permission action; append-only at the application and database level.

---

## Build order

| Phase | Features | Gate |
|---|---|---|
| **0 — Decisions** | ~~Resolve DEC-1..DEC-18 (spec §12)~~ — **done**, see `docs/decisions.md` | Approved decisions |
| **1 — Foundation** | F-118, F-122, F-123, F-124 | API boots, migration runs, CI green |
| **2 — Auth** | F-01..F-09 | Server-enforced RBAC, session tests green |
| **3 — Catalogue** | F-10, F-11, F-27..F-39 | Inventory pages backed by real data |
| **4 — POS slice** | F-12..F-26 | **The gate** — scan to receipt; concurrency, idempotency and rollback tests green |
| **5 — Offline** | F-100..F-110 | Offline checkout proven on a registered device |
| **6 — Beyond POS** | F-40..F-61 | Purchases, prescriptions and customers working |
| **7 — Finance** | F-62..F-77 | Reports verified against manual examples |
| **8 — Hardening** | F-78..F-99, F-111..F-117, F-119..F-121, F-125..F-127 | Backup restored, checklist green, pilot-ready |

**Phase 4 is the gate.** Do not start offline, reporting or finance work before
online checkout is correct and tested.

---

## Done when

A feature ships when its endpoint exists and enforces permissions server-side;
its screen shows the eight UI states and uses the message catalogue; its data
comes from the API; its money and stock maths match the server exactly,
verified by a test; its mutations are idempotent and audited; it works in
Bangla, in all four print widths, and in the offline states that apply to it.
