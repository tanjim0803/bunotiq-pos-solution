# BunotiQ Pharmacy POS — API Contracts

**Version:** 1.2 · **Updated:** 8 December 2026

The **finalised** REST contract for `/api/v1`. Every endpoint, its permission,
its request and response shape, and the machine-readable error codes it can
return.

**Status:** implemented for Phases 1–9. **201 endpoints** are live under
`/api/v1`, covering the Access, Catalogue, Stock, Sales, Customers,
Purchasing, Prescriptions, Finance, Reports, Devices, Sync and Audit groups.

**Every area that was specified but not built is now built.** The last
three — the **bank account details** (§12.4), the **appearance palette**
(§12.5) and **changing a tender** (§12.6) — were closed in Phase 9 Wave
7, and §19 records what changed. No screen is left reporting a missing
endpoint, and the panel that used to report one is gone.

**The notifications** (§11.2–§11.4) were one of those gaps. They are now
**built** — the two tables, the service, the scheduled generator and the
six routes — and §19 records what changed.

**The quotations** (§5.7) were one of those gaps. They are now **built** —
the two tables, the service and the eight routes — and §19 records what
changed.

**The three stock documents** (§4.3–§4.7) were one of those gaps. They
are now **built** — the six tables, the three services and the twelve
routes — and §19 records what changed.

**Tax-rule CRUD** (§12) was one of those gaps. It is now **built** —
the schema, the service and the five routes — and §12.2 records the
contract it now serves.

**Pharmacy-profile CRUD and the security-policy read** (§12) were two
more. They are now **built** — the schema, the service and the three
routes — and §12.3 records the contract they now serve. The security
policy is served **read-only**, deliberately: the policy is enforced in
the server's code, so a setting that does not change the enforcement
would be a lie about the shop's rules.

**Source of truth:** `docs/product-specifications.md` §7 (rules),
`docs/database-planning.md` (what a response contains),
`docs/decisions.md` (why a rule is what it is). Where this file and the spec
disagree, the spec wins — and this file is corrected in the same change.

**Companion documents:** `docs/data-dictionary.md` (every column, typed and
constrained), `docs/database-erd.html` (the relationships, drawn),
`docs/database-planning.md` (the schema this contract serves).

---

## 1. Conventions

### 1.1 Base and versioning

| Concern | Rule |
|---|---|
| Base path | `/api/v1` |
| Content type | `application/json` in and out, except file upload (`multipart/form-data`) and file download |
| Authentication | `HttpOnly` session cookie, `Secure` under HTTPS, `SameSite=Lax`. CSRF via double-submit token on every cookie-authenticated write |
| Authorisation | Server-enforced, per endpoint, via a `require_permission()` dependency. A route without one is a finding |
| Denied access | `403`, not a `404` used as cover — unless hiding existence is a deliberate PHI decision, documented per route |
| Timestamps | ISO-8601 with offset, UTC (`2026-12-05T09:15:00Z`) |
| Business dates | `YYYY-MM-DD`, `Asia/Dhaka` calendar day |
| Money | Decimal **as a JSON string**, never a number — `"48250.00"`, not `48250.0`. `NUMERIC(14,2)` on the server, `Decimal` in Python, `string` in TypeScript. JavaScript arithmetic on money is display-only |
| Quantity | String, **integer-valued** — `"10"` is ten units, never `"10.000"` and never a bare JSON number. `INTEGER` on the server, `int` in Python, `string` in TypeScript. A fractional quantity is refused, not rounded |
| Identifiers | UUID v4 strings |
| Casing | `snake_case` in JSON |

### 1.2 List responses

Every list endpoint returns the same envelope:

```json
{
  "data": [ { "id": "…", "…": "…" } ],
  "meta": {
    "page": 1,
    "page_size": 25,
    "total": 214,
    "total_pages": 9,
    "has_next": true
  }
}
```

| Parameter | Default | Notes |
|---|---|---|
| `page` | `1` | 1-based |
| `page_size` | `25` | Maximum `100`; a larger value is `422 validation.page_size_too_large` |
| `sort` | resource default | `field` or `-field` for descending |
| `fields` | full resource | Comma-separated field selection for list responses |

Filter parameters are per-resource and documented with each endpoint.

### 1.3 Error shape

Every non-2xx response uses one shape:

```json
{
  "error": {
    "code": "batch.expired",
    "message": "The selected batch expired on 2026-11-30.",
    "params": { "batch_id": "…", "expiry_date": "2026-11-30" },
    "details": [
      { "line_index": 2, "medicine_id": "…", "code": "stock.insufficient",
        "params": { "requested": 10, "available": 4 } }
    ]
  }
}
```

**The API never sends display strings.** `message` is a developer-facing
English fallback. The frontend renders `code` through the message catalogue
(`src/i18n/messages/{en,bn}.json`). Pydantic validation errors are converted
to codes before leaving the API. Stack traces and raw ORM exceptions are never
exposed.

`details` is present only for multi-item failures (a cart, a batch of sync
operations). Each entry carries the `line_index` or `operation_id` it belongs
to.

### 1.4 Status codes

| Code | When |
|---|---|
| `200` | Successful read or update |
| `201` | Resource created |
| `202` | Accepted for processing — the sync push |
| `204` | Successful delete or a successful logout with no body |
| `400` | Malformed request the schema cannot describe |
| `401` | Not authenticated, or the session expired |
| `403` | Authenticated but not permitted |
| `404` | The resource does not exist |
| `409` | Conflict — duplicate key, stale version, illegal state transition |
| `422` | Schema validation failed, or a domain rule rejected the request |
| `429` | Rate limited |
| `500` | Server fault. The body still carries an `error.code` |

### 1.5 Idempotency

`Idempotency-Key: <uuid>` is **required** on the mutations listed in §1.6 and
**optional** elsewhere.

| Behaviour | Rule |
|---|---|
| Generation | The client generates it **once per logical operation** and **reuses it on every retry**. A new key on a retry creates a duplicate sale |
| Storage | The key is stored with the resource, `UNIQUE` where not null |
| Repeat | A repeat submission returns the **original resource** with `200`, not a second resource with `201` |
| Scope | Unique per operation type. `sales` and `sale_payments` keys live in different namespaces |
| Expiry | Keys are retained indefinitely for financial operations; a key is never silently reused for a different payload |

### 1.6 Endpoints requiring `Idempotency-Key`

| Endpoint | Table |
|---|---|
| `POST /api/v1/sales` | `sales.idempotency_key` |
| `POST /api/v1/sales/{id}/payments` | `sale_payments.idempotency_key` |
| `POST /api/v1/sales/{id}/returns` | `sale_returns.idempotency_key` |
| `POST /api/v1/stock-adjustments` | `stock_adjustments.idempotency_key` |
| `POST /api/v1/stock-transfers` | `stock_transfers.idempotency_key` |
| `POST /api/v1/stock-counts/{id}/post` | `stock_counts.idempotency_key` |
| `POST /api/v1/purchases` | `purchases.idempotency_key` |
| `POST /api/v1/purchase-returns` | `purchase_returns.idempotency_key` |
| `POST /api/v1/expenses` | `expenses.idempotency_key` |
| `POST /api/v1/income` | `income_entries.idempotency_key` |
| `POST /api/v1/prescriptions` | `prescriptions.idempotency_key` |
| `POST /api/v1/sync/push` | `sync_operations.idempotency_key` |

### 1.7 Error code registry

Codes are **stable lowercase dotted identifiers**. A code is never removed or
renamed; a new code is added instead.

**Authentication and session**

| Code | HTTP | Meaning |
|---|---|---|
| `auth.invalid_credentials` | 401 | Wrong password or unknown identifier — the two are **indistinguishable** to the caller |
| `auth.account_disabled` | 403 | The staff member is disabled |
| `auth.account_inactive` | 403 | The staff member is inactive |
| `auth.session_expired` | 401 | The session exceeded its absolute or inactivity timeout |
| `auth.session_revoked` | 401 | The session was revoked (role change, password change, admin) |
| `auth.two_factor_required` | 401 | A TOTP code is needed to complete the login |
| `auth.two_factor_invalid` | 401 | The TOTP code was wrong |
| `auth.rate_limited` | 429 | Too many attempts. `params.retry_after_seconds` gives the wait |
| `auth.password_weak` | 422 | The password does not meet the configured policy |
| `auth.password_mismatch` | 422 | The two new-password fields differ |
| `auth.csrf_failed` | 403 | The double-submit CSRF token was missing or wrong |

**Authorisation**

| Code | HTTP | Meaning |
|---|---|---|
| `permission.denied` | 403 | The caller lacks the required permission |
| `permission.phi_denied` | 403 | The caller holds `prescriptions.view` but not `prescriptions.clinical_notes.view` |

**Catalogue**

| Code | HTTP | Meaning |
|---|---|---|
| `medicine.not_found` | 404 | |
| `medicine.inactive` | 422 | The medicine is soft-disabled |
| `barcode.not_found` | 404 | No medicine carries that barcode |
| `barcode.duplicate` | 409 | The barcode is already claimed server-wide |
| `unit_conversion.missing` | 422 | The unit has no conversion defined for this medicine |
| `reference.duplicate` | 409 | A natural key collides — e.g. `medicine_code` |

**Batch and stock**

| Code | HTTP | Meaning |
|---|---|---|
| `batch.not_found` | 404 | |
| `batch.expired` | 422 | `expiry_date` is in the past |
| `batch.recalled` | 422 | The batch is recalled |
| `batch.quarantined` | 422 | The batch is quarantined |
| `batch.not_sellable` | 422 | The batch exists but is not `active` |
| `batch.duplicate` | 409 | The batch number already exists for this (medicine, supplier) |
| `batch.override_denied` | 403 | The caller lacks the batch-override permission |
| `batch.override_not_allowed` | 422 | The batch is expired, quarantined or recalled — **never overridable** (DEC-5) |
| `batch.override_reason_required` | 422 | A manual override must carry a reason |
| `stock.insufficient` | 422 | Not enough sellable quantity. `params.requested` / `params.available` |
| `stock.negative_blocked` | 422 | The change would drive stock negative — the database `CHECK` fired |
| `stock.version_conflict` | 409 | The `version` on `stock_levels` is stale |
| `stock.location_mismatch` | 422 | The batch is not held at this location |
| `stock.count_not_counted` | 422 | A count line has no counted quantity |

**Sale, pricing and payment**

| Code | HTTP | Meaning |
|---|---|---|
| `sale.not_found` | 404 | |
| `sale.already_posted` | 409 | The sale is already posted and is immutable |
| `sale.not_voidable` | 409 | The sale has returns against it and cannot be voided |
| `sale.prescription_required` | 422 | The medicine needs a prescription and none is attached |
| `sale.discount_exceeds_cap` | 422 | The manual discount is above the caller's ceiling (DEC-6) |
| `sale.discount_requires_permission` | 403 | The caller lacks `sales.discount.apply` |
| `sale.credit_exceeds_balance` | 422 | The store-credit tender is above the customer's outstanding balance (DEC-4) |
| `sale.credit_requires_customer` | 422 | A credit tender with no customer attached |
| `sale.register_session_required` | 422 | A cash sale with no open register session (DEC-15) |
| `sale.overpayment_not_allowed` | 422 | The overpayment policy forbids accepting this tender |
| `sale.cash_refund_requires_approval` | 422 | A cash refund needs `cash_refund_approved` (DEC-18) |
| `payment.method_inactive` | 422 | The payment method is deactivated |
| `payment.reference_required` | 422 | The method requires a reference number |
| `payment.amount_invalid` | 422 | The amount is not positive, or the applied amount exceeds it |
| `payment.method_not_cash` | 422 | The method does not post a `cash_movement` |

**Prescription**

| Code | HTTP | Meaning |
|---|---|---|
| `prescription.not_found` | 404 | |
| `prescription.expired` | 422 | `valid_until` has passed (DEC-17) |
| `prescription.cancelled` | 422 | The prescription was cancelled |
| `prescription.already_dispensed` | 409 | Nothing remains to dispense |
| `prescription.quantity_exceeded` | 422 | The dispensed quantity exceeds the prescribed quantity |
| `prescription.attachment_too_large` | 422 | Above the 10 MB limit |
| `prescription.attachment_type_rejected` | 422 | The content type is not allowed |
| `prescription.attachment_not_found` | 404 | |

**Purchase and supplier**

| Code | HTTP | Meaning |
|---|---|---|
| `purchase.not_found` | 404 | |
| `purchase.not_posted` | 422 | The purchase is still a draft |
| `purchase.approval_required` | 422 | Only an approved PO may be received against (F-41) |
| `purchase.receipt_exceeds_ordered` | 422 | `receipt_quantity > quantity` |
| `purchase.credit_not_approved` | 422 | Credit is not issued until the return is approved |
| `supplier.not_found` | 404 | |

**Customer**

| Code | HTTP | Meaning |
|---|---|---|
| `customer.not_found` | 404 | |
| `customer.inactive` | 422 | |
| `customer.group_not_found` | 404 | |
| `customer.group_default_exists` | 409 | A second default group would be created |

**Finance**

| Code | HTTP | Meaning |
|---|---|---|
| `register.not_found` | 404 | |
| `register.session_already_open` | 409 | One open session per register (DEC-15) |
| `register.session_not_open` | 422 | The session is already closed |
| `register.session_already_closed` | 409 | |
| `expense.invalid_category` | 422 | The category is not one of the controlled set |
| `income.invalid_source` | 422 | The source is not one of the controlled set |

**Notification**

| Code | HTTP | Meaning |
|---|---|---|
| `notification.not_found` | 404 | The notification does not exist **or** was not addressed to the caller. The two are the same answer, so a member cannot learn of another member's notifications by guessing ids |

**Reports**

| Code | HTTP | Meaning |
|---|---|---|
| `report.not_found` | 404 | The report kind is not one of the seven. A typo must not silently return the wrong numbers |

**Device and sync**

| Code | HTTP | Meaning |
|---|---|---|
| `device.not_found` | 404 | |
| `device.not_approved` | 403 | The device is `pending` — not offline-eligible |
| `device.revoked` | 403 | The device is revoked. The client must purge its local cache |
| `device.offline_not_enabled` | 403 | The device is registered but offline is not enabled for it |
| `sync.payload_hash_mismatch` | 409 | A retried operation's payload differs from the stored one — **a conflict, never auto-resolved** |
| `sync.schema_version_unsupported` | 422 | The client's `schema_version` is newer than the server supports |
| `sync.operation_unknown` | 422 | The `operation_type` is not recognised |
| `sync.device_mismatch` | 403 | The operation was created on a different device, **or** the calling session is bound to a different device |

**Generic**

| Code | HTTP | Meaning |
|---|---|---|
| `validation.failed` | 422 | The request body failed schema validation. `details` carries the field-level errors |
| `not_found` | 404 | The route or resource does not exist |
| `conflict.duplicate` | 409 | A unique constraint was violated |
| `internal.error` | 500 | An unexpected server fault. The body carries no detail |

---

## 2. Authentication and access

Permission keys are the catalogue in `backend/app/core/permissions.py`,
seeded into the `permissions` table. The catalogue is **70 permissions in
15 groups** (inventory 9, sales 10, purchases 5, customers 5, finance 5,
reports 7, settings 6, prescriptions 6, sync 4, dashboard 1, stock 4,
devices 3, audit_logs 2, notifications 2, help 1 = 70), with dotted
snake_case keys. The four `sync` permissions came with Phase 5:
`sync.push`, `sync.pull`, `sync.view_conflicts` and `sync.resolve_conflicts`.
The `audit_logs.verify` key came with Phase 8, which added the audit
trail's hash chain and the endpoints that verify it. Phase 8's security
review added `devices.view` and `settings.view_roles`, so that reading the
terminal list and reading the role catalogue are rights in their own right
rather than a side effect of approving or changing something.
`notifications.view` came with Wave 6, which built the notification inbox:
**reading your own inbox is a right of every role**, and
`notifications.manage` stayed with the Administrator alone, because
generating notifications for other people is not the same act as receiving
them.

The Python module is the **canonical** catalogue and the only source of
truth. The `permissions` table is seeded from it by migration, and a test
asserts that the **seeded table** agrees with it exactly — the key set, the
group set and each role's grant set (DEC-34).

The frontend does **not** carry a copy. It reads the catalogue at runtime
from `GET /permissions`, and each role's own keys from
`GET /roles/{id}`, so a static mirror would have been a second source of
truth that could drift from the server's and that nothing reads. The
generator that used to write such a mirror, and the frontend file it
wrote, have both been removed.

### 2.0.1 The catalogue

| Group | Keys |
|---|---|
| inventory (9) | `inventory.view_medicines` `inventory.add_medicine` `inventory.edit_medicine` `inventory.delete_medicine` `inventory.manage_categories` `inventory.manage_batches` `inventory.stock_adjustments` `inventory.stock_transfers` `inventory.barcode_management` |
| sales (10) | `sales.access` `sales.view` `sales.create` `sales.edit` `sales.process_returns` `sales.manage_invoices` `sales.manage_quotations` `sales.discount.apply` `sales.void` `sales.batch.override` |
| purchases (5) | `purchases.view_purchases` `purchases.create_purchase_orders` `purchases.approve_orders` `purchases.manage_suppliers` `purchases.process_returns` |
| customers (5) | `customers.view_customers` `customers.add_customer` `customers.edit_customer` `customers.manage_groups` `customers.view_transactions` |
| finance (5) | `finance.view_payments` `finance.record_payments` `finance.manage_expenses` `finance.cash_register` `finance.view_transactions` |
| reports (7) | `reports.sales_reports` `reports.purchase_reports` `reports.inventory_reports` `reports.profit_loss` `reports.tax_reports` `reports.customers.view` `reports.expiry.view` |
| settings (6) | `settings.general_settings` `settings.manage_staff` `settings.manage_roles` `settings.view_roles` `settings.payment_settings` `settings.invoice_settings` |
| prescriptions (6) | `prescriptions.view` `prescriptions.create` `prescriptions.dispense` `prescriptions.clinical_notes.view` `prescriptions.attach` `prescriptions.print` |
| dashboard (1) | `dashboard.view` |
| stock (4) | `stock.view` `stock.adjust` `stock.transfer` `stock.count` |
| devices (3) | `devices.approve` `devices.revoke` `devices.view` |
| audit_logs (2) | `audit_logs.view` `audit_logs.verify` |
| notifications (2) | `notifications.view` `notifications.manage` |
| help (1) | `help.view` |

### 2.0.2 Key mapping

Earlier drafts of this document named permissions in a camelCase style that
the catalogue does not use. Those names map onto the canonical 70 as follows.
The machine-readable table is `backend/app/core/permission_aliases.py`.

| Contract name (older draft) | Canonical key |
|---|---|
| `staff.view` · `staff.create` · `staff.edit` · `staff.disable` · `staff.resetPassword` · `staff.manageRoles` | `settings.manage_staff` |
| `roles.view` | `settings.view_roles` |
| `roles.create` · `roles.edit` · `roles.delete` · `roles.grantPermission` | `settings.manage_roles` |
| `devices.approve` · `devices.revoke` · `devices.view` | unchanged |
| `inventory.viewMedicines` | `inventory.view_medicines` |
| `inventory.createMedicine` | `inventory.add_medicine` |
| `inventory.editMedicine` | `inventory.edit_medicine` |
| `inventory.deleteMedicine` | `inventory.delete_medicine` |
| `inventory.viewCategories` · `inventory.createCategory` · `inventory.editCategory` · `inventory.deleteCategory` | `inventory.manage_categories` |
| `inventory.viewBrands` · `inventory.createBrand` · `inventory.editBrand` · `inventory.deleteBrand` | `inventory.manage_categories` |
| `inventory.viewUnits` · `inventory.createUnit` · `inventory.editUnit` · `inventory.deleteUnit` | `inventory.manage_categories` |
| `inventory.viewForms` · `inventory.createForm` | `inventory.manage_categories` |
| `inventory.viewManufacturers` · `inventory.createManufacturer` | `inventory.manage_categories` |
| `inventory.viewBatches` | `inventory.manage_batches` |
| `inventory.stockAdjustments` | `inventory.stock_adjustments` |
| `inventory.stockTransfers` | `inventory.stock_transfers` |
| `inventory.viewBarcodes` | `inventory.barcode_management` |
| `purchases.viewPurchases` · `purchases.viewPurchaseOrders` · `purchases.viewGoodsReceipts` | `purchases.view_purchases` |
| `purchases.createPurchases` · `purchases.editPurchases` · `purchases.createPurchaseOrders` · `purchases.editPurchaseOrders` · `purchases.createGoodsReceipts` | `purchases.create_purchase_orders` |
| `purchases.approveOrders` | `purchases.approve_orders` |
| `purchases.viewSuppliers` · `purchases.createSupplier` · `purchases.editSupplier` | `purchases.manage_suppliers` |
| `purchases.processReturns` · `purchases.viewReturns` | `purchases.process_returns` |
| `sales.editSales` | `sales.edit` |
| `sales.createPayment` | `finance.record_payments` |
| `sales.createReturn` | `sales.process_returns` |
| `sales.manageQuotations` | `sales.manage_quotations` |
| `sales.manageInvoices` | `sales.manage_invoices` |
| `customers.view` | `customers.view_customers` |
| `customers.create` | `customers.add_customer` |
| `customers.edit` | `customers.edit_customer` |
| `customers.viewGroups` · `customers.manageGroups` | `customers.manage_groups` |
| `customers.viewTransactions` | `customers.view_transactions` |
| `finance.viewExpenses` · `finance.manageExpenses` | `finance.manage_expenses` |
| `finance.viewIncome` · `finance.manageIncome` · `finance.viewTransactions` | `finance.view_transactions` |
| `finance.cashRegister` | `finance.cash_register` |
| `reports.viewSales` | `reports.sales_reports` |
| `reports.viewPurchases` | `reports.purchase_reports` |
| `reports.viewInventory` | `reports.inventory_reports` |
| `reports.viewProfitLoss` | `reports.profit_loss` |
| `reports.viewTaxReports` · `reports.taxReports` | `reports.tax_reports` |
| `reports.viewCustomers` | `reports.customers.view` |
| `reports.viewExpiry` | `reports.expiry.view` |
| `settings.editPharmacyProfile` · `settings.editBusinessSettings` · `settings.editTaxRules` · `settings.editSecuritySettings` · `settings.editNotificationSettings` | `settings.general_settings` |
| `settings.editPaymentMethods` · `settings.viewPaymentMethods` | `settings.payment_settings` |
| `settings.editInvoiceSettings` | `settings.invoice_settings` |
| `settings.manageDevices` | `devices.approve` |
| `settings.viewDevices` | `devices.view` |
| `audit_logs.view` | unchanged |

> `prescriptions.clinical_notes.view` is checked **separately** from
> `prescriptions.view`. A Cashier may read a prescription but must not read
> clinical notes, patient age or gender (DEC-9).

### 2.1 `POST /api/v1/auth/login`

**Permission:** none (public) · **Rate limited:** 5 attempts per identifier

**Request**

```json
{
  "identifier": "owner@bunotiq.test",
  "password": "…",
  "totp_code": null
}
```

**Response `200`**

```json
{
  "data": {
    "staff_member_id": "…",
    "full_name": "Sultana Begum",
    "role_keys": ["administrator"],
    "permissions": ["sales.create", "…"],
    "language": "en",
    "session_expires_at": "2026-12-05T10:15:00Z"
  }
}
```

The session token is set as an `HttpOnly` cookie, never in the body. The
session id **rotates on login**. A `login_attempts` row is written either way.

**Errors:** `auth.invalid_credentials` (identical for a wrong password and an
unknown identifier), `auth.account_disabled`, `auth.account_inactive`,
`auth.two_factor_required`, `auth.rate_limited`.

### 2.2 `POST /api/v1/auth/logout`

**Permission:** authenticated · **Response `204`**

Deletes the `staff_sessions` row. Clearing the cookie is not logout.

### 2.3 `GET /api/v1/auth/session`

**Permission:** authenticated · **Response `200`** — the same body as login.

Returns `401 auth.session_expired` when the session is gone, so the frontend
can distinguish "signed out" from "network down".

### 2.4 `POST /api/v1/auth/password/forgot`

**Permission:** none (public)

Accepts an identifier, always returns `200`, and never reveals whether the
account exists. A single-use token is stored **hashed** with a 30-minute TTL.

### 2.5 `POST /api/v1/auth/password/reset`

**Permission:** none (public), requires a valid reset token

```json
{ "token": "…", "new_password": "…" }
```

Revokes every other session for the member.

### 2.6 `POST /api/v1/auth/2fa/enrol` · `POST /api/v1/auth/2fa/verify`

**Permission:** authenticated · **Response `200`**

`enrol` returns a provisioning URI and a QR payload. `verify` activates the
secret. 2FA is **disabled by default** and toggled per member from settings.

### 2.7 `GET /api/v1/staff/me` · `PATCH /api/v1/staff/me`

**Permission:** authenticated

`GET` returns the caller's own profile. `PATCH` accepts `full_name`, `phone`,
`email`, `language`, `notification_preferences`. A member cannot change their
own roles or permissions.

### 2.8 `POST /api/v1/staff/me/password`

**Permission:** authenticated

Changes the password and **revokes every other session** for the member.

### 2.9 Staff administration

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/staff` | `settings.manage_staff` |
| `POST` | `/api/v1/staff` | `settings.manage_staff` |
| `GET` | `/api/v1/staff/{id}` | `settings.manage_staff` |
| `PATCH` | `/api/v1/staff/{id}` | `settings.manage_staff` |
| `PATCH` | `/api/v1/staff/{id}/status` | `settings.manage_staff` |
| `POST` | `/api/v1/staff/{id}/reset-password` | `settings.manage_staff` |
| `POST` | `/api/v1/staff/{id}/roles` | `settings.manage_staff` |
| `GET` | `/api/v1/staff/me` | authenticated |
| `PATCH` | `/api/v1/staff/me` | authenticated |
| `POST` | `/api/v1/staff/me/password` | authenticated |

Disabling a member or changing their role **revokes their sessions**.

`/staff/me` lets a member read and edit their own profile and change their
own password. A member may **never** change their own roles — the role
assignment routes require `settings.manage_staff`.

### 2.10 Roles and permissions

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/roles` | `settings.view_roles` |
| `GET` | `/api/v1/roles/{id}` | `settings.view_roles` |
| `POST` | `/api/v1/roles` | `settings.manage_roles` |
| `PATCH` | `/api/v1/roles/{id}` | `settings.manage_roles` |
| `DELETE` | `/api/v1/roles/{id}` | `settings.manage_roles` |
| `PUT` | `/api/v1/roles/{id}/permissions` | `settings.manage_roles` |
| `GET` | `/api/v1/permissions` | `settings.view_roles` |

**Reading the catalogue is not changing it.** `settings.view_roles` is
the right to see which roles exist and what each of them may do;
`settings.manage_roles` is the right to create a role or change what it
may do. The two are separate because the catalogue is the map of who
may do what in the pharmacy, and a Manager who supervises the staff
needs to see it without being able to redraw it.

The frontend's copy of the catalogue is **compiled in** by
the server's own `permissions` table, not fetched at
runtime, so this costs the browser nothing.

`PUT /roles/{id}/permissions` takes the full permission set and is **audited**
(`role.permission_granted` / `role.permission_revoked`). A toggle takes effect
on the **next request**, not after a re-login. A system role cannot be deleted.

### 2.11 Devices

| Method | Path | Permission |
|---|---|---|
| `POST` | `/api/v1/devices` | `devices.approve` |
| `GET` | `/api/v1/devices` | `devices.view` |
| `GET` | `/api/v1/devices/{id}` | `devices.view` |
| `POST` | `/api/v1/devices/{id}/approve` | `devices.approve` |
| `POST` | `/api/v1/devices/{id}/revoke` | `devices.revoke` |
| `POST` | `/api/v1/devices/revoke-bulk` | `devices.revoke` |
| `POST` | `/api/v1/devices/{id}/rotate-key` | `devices.revoke` |
| `POST` | `/api/v1/devices/{id}/offline` | `devices.approve` |

The raw device key is returned **once**, in the registration response. Only
its hash is stored. A device starts `pending` and must be approved before it
may operate. A revoked device cannot be re-approved — it has to be registered
again, so the revocation stays on the record.

#### 2.11.1 `POST /api/v1/devices/{id}/revoke`

**Permission:** `devices.revoke`

**Body**

| Field | Type | Notes |
|---|---|---|
| `reason` | string \| null | Optional. Recorded on the device |

Revoking a device also revokes the **live staff sessions bound to it**, and
turns its offline permission off. This is the whole point of revoking it: the
terminal was lost, or stolen, or misplaced, and the person holding it must be
locked out — not merely refused at the sync door. A revoked device that kept
its sessions alive would still be a usable terminal.

The sessions are **revoked, not deleted**. The row is the evidence that
somebody was signed in on that terminal when it was pulled, and
`revoked_reason` is set to `device_revoked` so that a reader of the trail can
tell a device revocation apart from a password change. A session that was
already revoked for another reason keeps its own reason.

#### 2.11.2 `POST /api/v1/devices/revoke-bulk`

**Permission:** `devices.revoke`

**Body**

| Field | Type | Notes |
|---|---|---|
| `device_ids` | uuid[] | 1–100 devices |
| `reason` | string | **Required**, 8–500 characters |

Revoke several terminals in one operation. This is for the case where
revoking one terminal is not enough: a stolen till area, a shop being wound
down, or a malware incident where every terminal has to be locked out before
anyone thinks about the next step.

Every device's live sessions are revoked with it.

The reason is **required** here, unlike the single-device request. A bulk
revocation kills several terminals at the same moment, and the reason is the
only record of why.

**Response**

| Field | Type | Notes |
|---|---|---|
| `revoked_count` | int | How many devices were **newly** revoked |
| `sessions_revoked` | int | How many staff sessions were killed with them |
| `devices` | device[] | The devices that were revoked |

A device that was **already** revoked is not counted as newly revoked, but
its sessions are still swept — a device revoked in a hurry, before this
operation existed, may still have live sessions on it.

An unknown device id refuses the **whole** operation with `404 not_found`,
naming the ids that were not found. Revoking half a list and failing on the
rest is worse than refusing: the caller would not know what actually
happened.

#### 2.11.3 `POST /api/v1/devices/{id}/rotate-key`

**Permission:** `devices.revoke`

No body. Returns the device with a **new** `device_key`, exactly as the
registration response does. The old key is dead the moment the response is
written.

This is the right operation when the **key** was exposed — a screenshot, a
support call, a log — but the terminal itself is still legitimate. The device
keeps its identity, its approval and its offline permission; only the
credential changes.

It is the **wrong** operation for a lost terminal, and the API refuses it for
a revoked one with `403 device.revoked`. A lost terminal has to be revoked,
because whoever holds it can still present the old key; rotating only
invalidates the key the *server* knows, and the terminal would have to be
re-keyed in person. Rotating the key also leaves the terminal's sessions
alive, which is right for a legitimate terminal and wrong for a stolen one.

#### 2.11.4 `POST /api/v1/devices/{id}/offline`

**Permission:** `devices.approve`

**Body**

| Field | Type | Notes |
|---|---|---|
| `is_offline_enabled` | bool | |
| `reason` | string \| null | Optional. Recorded in the audit trail |

Turn offline trading on or off for one terminal.

A device may only operate offline while it is **approved**; turning offline
operation **on** for a pending device is `403 device.not_approved`. Turning it
**off** is always allowed, on any device — stopping a terminal trading
offline is never the wrong direction.

Turning offline operation off does **not** revoke the device: the terminal
stays online and usable, it just cannot trade while the connection is down.
That is the difference between "this till should not take money offline" and
"this till is gone".

#### 2.11.5 The session-to-device binding

The sync endpoints **bind the calling session to the device it is talking
through**. The first sync through a terminal makes that session a session *of
that terminal*, and it stays bound: a session that tries to sync through a
second device is refused with `403 sync.device_mismatch`.

The binding is what makes a revocation meaningful. Without it, a member signs
in on a shop terminal, the terminal is later stolen, and the revocation sweeps
the device's sessions — but the stolen terminal's sessions were never *its*
sessions, so it swept nothing and the person holding the terminal stayed
signed in.

The binding is deliberately **not** re-bindable. A session that could wander
to another terminal would let one stolen terminal's revocation be dodged by
moving the session somewhere else.

### 2.12 Audit trail

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/audit-logs` | `audit_logs.view` |
| `GET` | `/api/v1/audit-logs/verify` | `audit_logs.verify` |
| `POST` | `/api/v1/audit-logs/verify/rebuild` | `audit_logs.verify` |
| `GET` | `/api/v1/audit-logs/{id}` | `audit_logs.view` |

`audit_logs` and `security_events` are **append-only at the database level**
(F-127): a PostgreSQL trigger raises on `UPDATE` and `DELETE`, so somebody
with database access cannot quietly rewrite the trail.

Phase 8 adds the **hash chain** and the two endpoints that check it. The
trigger cannot stop a `TRUNCATE`, a `DROP TRIGGER` by a superuser, or a row
written with a false story, so each row also carries a SHA-256 of its own
contents together with the previous row's hash — which makes that tampering
*detectable*. See §14.1.1 and data-dictionary §14.5.

`audit_logs.verify` is a permission of its own, separate from
`audit_logs.view`: a staff member who may read the trail does not thereby
gain the ability to re-hash it.

---

## 3. Catalogue

### 3.1 `GET /api/v1/medicines`

**Permission:** `inventory.view_medicines`

**Query**

| Parameter | Notes |
|---|---|
| `search` | Matches **name, generic name, SKU, barcode, brand and category** (F-10) |
| `category_id` | |
| `brand_id` | |
| `manufacturer_id` | |
| `form_id` | |
| `is_active` | Default `true` |
| `requires_prescription` | |
| `stock_status` | `in_stock` \| `low` \| `out_of_stock` — a closed set; an unrecognised value is a `422`. See §4.1 for what `low` means |
| `sort` | `name` (default), `medicine_code`, `created_at` |
| `page`, `page_size` | |

> **`low` on this list is a verdict on the medicine.** The list is one line
> per medicine, so `low` compares the medicine's total available (summed
> over every batch) with **its own** `reorder_level`. The stock list
> (§4.1) is per (batch, location), so there `low` returns the *rows* of a
> low medicine. One definition, two grains.

**Response `200`** — a medicine list item:

```json
{
  "id": "…",
  "medicine_code": "MED-0001",
  "name": "Napa Extra",
  "generic_name": "Paracetamol",
  "strength": "500mg",
  "form": { "id": "…", "code": "TAB", "name": "Tablet" },
  "brand": { "id": "…", "name": "Square" },
  "category": { "id": "…", "name": "Analgesic" },
  "base_unit": { "id": "…", "code": "TAB", "name": "Tablet" },
  "sale_unit": { "id": "…", "code": "TAB", "name": "Tablet" },
  "pack_size": "1",
  "requires_prescription": false,
  "is_controlled": false,
  "default_selling_price": "12.50",
  "default_mrp": "15.00",
  "reorder_level": "0",
  "is_active": true
}
```

`generic_name` is the **INN name**. The dosage form is `form`. The two never
share a field (F-29).

### 3.2 `GET /api/v1/medicines/{id}`

**Permission:** `inventory.view_medicines` · **Response `200`** — the full
resource, including `default_purchase_price`, `tax_rule_id`, `created_at`.

### 3.3 `POST /api/v1/medicines` · `PATCH /api/v1/medicines/{id}`

**Permission:** `inventory.add_medicine` / `inventory.edit_medicine`

`medicine_code` is **server-minted** from `number_sequences` (`MED-{NNNN}`) —
the client never sends one. Soft-deleted medicines keep their code; the
unique constraint is partial on `deleted_at IS NULL`.

**Errors:** `reference.duplicate`, `unit_conversion.missing`.

### 3.4 `DELETE /api/v1/medicines/{id}`

**Permission:** `inventory.delete_medicine` · **Response `204`**

A **soft delete** — sets `deleted_at`. A medicine referenced by any posted
transaction is never hard-deleted.

### 3.5 `GET /api/v1/medicines/{id}/batches`

**Permission:** `inventory.manage_batches`

Returns the batches for a medicine, **expiry ascending**, with
`quantity_available` per location. Expired batches are included but flagged
`is_expired`; they are never offered in the POS batch picker.

### 3.6 Barcodes

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/barcodes?barcode=` | `inventory.barcode_management` |
| `GET` | `/api/v1/barcodes/lookup?barcode=` | `inventory.view_medicines` |
| `POST` | `/api/v1/medicines/{id}/barcodes` | `inventory.edit_medicine` |
| `DELETE` | `/api/v1/barcodes/{id}` | `inventory.edit_medicine` |

`GET /barcodes?barcode=…` is the **exact** lookup the POS scanner uses. A
barcode is unique server-wide across all medicines.

`GET /barcodes/lookup?barcode=…` answers the same question in the shape
the scanner needs — the medicine behind the code, not a row of the barcode
table — and is guarded by `inventory.view_medicines`, because a cashier
resolving a scan needs to read the medicine, not administer the barcodes.
An unknown barcode is `404 barcode.not_found`, never a partial match that
would sell the wrong thing.

### 3.7 Reference data

| Method | Path | Permission |
|---|---|---|
| `GET`/`POST` | `/api/v1/categories` | `inventory.manage_categories` / `inventory.manage_categories` |
| `PATCH`/`DELETE` | `/api/v1/categories/{id}` | `inventory.manage_categories` / `inventory.manage_categories` |
| `GET`/`POST` | `/api/v1/brands` | `inventory.manage_categories` / `inventory.manage_categories` |
| `PATCH`/`DELETE` | `/api/v1/brands/{id}` | `inventory.manage_categories` / `inventory.manage_categories` |
| `GET`/`POST` | `/api/v1/units` | `inventory.manage_categories` / `inventory.manage_categories` |
| `PATCH`/`DELETE` | `/api/v1/units/{id}` | `inventory.manage_categories` / `inventory.manage_categories` |
| `GET`/`POST` | `/api/v1/medicine-forms` | `inventory.manage_categories` / `inventory.manage_categories` |
| `PATCH`/`DELETE` | `/api/v1/medicine-forms/{id}` | `inventory.manage_categories` / `inventory.manage_categories` |
| `GET`/`POST` | `/api/v1/manufacturers` | `inventory.manage_categories` / `inventory.manage_categories` |
| `PATCH`/`DELETE` | `/api/v1/manufacturers/{id}` | `inventory.manage_categories` / `inventory.manage_categories` |

Every reference list returns **all** rows. The frontend currently shows
truncated subsets — 6 of 10 categories, 5 of 6 brands, 5 of 8 units — and the
API must serve the full set.

### 3.8 `GET /api/v1/medicines/{id}/unit-conversions`

**Permission:** `inventory.view_medicines`

Conversions are **per medicine, never global**. `POST` accepts
`from_unit_id`, `to_unit_id`, `factor`, `is_purchase_unit`, `is_sale_unit`.

**Errors:** `unit_conversion.missing` when a cart line names a unit with no
defined conversion for that medicine.

---

## 4. Stock

### 4.1 `GET /api/v1/stock`

**Permission:** `stock.view`

**Query:** `location_id`, `medicine_id`, `category_id`, `batch_status`,
`stock_status` (`in_stock` \| `low` \| `out_of_stock`), `expiry_before`,
`page`, `page_size`.

> **`stock_status` is a closed set.** An unrecognised value is a `422`
> (`validation.failed`), not a filter that quietly returns everything. The
> value used to be accepted and silently ignored: both services declared
> `STOCK_STATUS_LOW = "low"` and then branched only on `in_stock` and
> `out_of_stock`, so `low` fell through and returned *every* row. A value
> that is accepted and does nothing looks exactly like a filter that
> works.
>
> **What `low` means.** The medicine's **total available** — summed over
> every batch and location — against **its own** `reorder_level`:
>
> ```text
> available <= reorder_level  OR  on_hand <= 0
> ```
>
> Both clauses are needed. A medicine whose available stock has fallen to
> its reorder level needs reordering **now**, even though it is still on
> the shelf; and a medicine with nothing physically on hand needs
> reordering whatever its reorder level says. The comparison is `<=`, not
> `<`: a medicine sitting **exactly** at its reorder level is due to be
> reordered.
>
> **This list is per (batch, location), so `low` returns the _rows_ of a
> low medicine** — the shelf, not the summary. A low medicine with two
> batches in two locations gives two rows. The rows with nothing on them
> are not returned: a row of zero stock is an **out-of-stock** row, and
> `out_of_stock` already answers for those.
>
> The definition lives in `backend/app/services/stock_status_service.py`
> and is read by the dashboard's `low_stock_count`, by this filter and by
> `GET /api/v1/medicines` (§3.1) alike — one definition, so the count on
> the dashboard and the rows on the filtered list cannot disagree. See §19.

**Response `200`** — a stock level:

```json
{
  "id": "…",
  "batch": {
    "id": "…",
    "batch_number": "B-2214",
    "expiry_date": "2027-03-31",
    "status": "active",
    "is_expired": false,
    "selling_price": "12.50",
    "unit_cost": "8.20"
  },
  "medicine": { "id": "…", "name": "Napa Extra", "generic_name": "Paracetamol" },
  "location": { "id": "…", "name": "Main Store" },
  "quantity_on_hand": "120",
  "quantity_reserved": "10",
  "quantity_available": "110",
  "last_counted_at": null
}
```

On-hand, reserved and available are **three distinct figures**. The reserved
column the POS ignores today (F-32) is served here.

### 4.2 `GET /api/v1/stock/{batch_id}/movements`

**Permission:** `stock.view`

The append-only ledger for a batch, newest first. Each movement carries
`movement_type`, `quantity_delta`, `quantity_before`, `quantity_after`,
`unit_cost_snapshot`, `reference_type`, `reference_id`, `reference_number`,
`actor_id`, `device_id`, `occurred_at`.

### 4.3 `POST /api/v1/stock-adjustments`

> **Built (Wave 4).** `backend/app/api/routers/stock_documents.py` serves
> the **twelve** endpoints of this section; the three services under
> `backend/app/services/` write them. The tables, the models, the schemas,
> the services and the routes all exist, and the frontend pages call them.

**Permission:** `stock.adjust` · **`Idempotency-Key` required**

```json
{
  "location_id": "…",
  "adjustment_type": "damage",
  "reason_code": "damaged_in_transit",
  "reason_note": "Two cartons crushed",
  "business_date": "2026-12-05",
  "items": [
    { "medicine_id": "…", "batch_id": "…", "quantity": "2" }
  ]
}
```

`adjustment_type` ∈ `addition` \| `subtraction` \| `expiry` \| `damage` \|
`restock` — **all five**, including `restock`.

**The quantity on the wire is positive; the direction comes from the
type.** A client asking for a subtraction of 2 sends `quantity: "2"`
and `adjustment_type: "subtraction"`. A negative quantity would be asking
the server to work out whether it means "remove two" or "add minus two",
and the answer would depend on the type — two readings of one field is
how a sign error becomes a stock error. The signed delta the ledger
carries is computed server-side.

`reason_code` is **mandatory** and is one of six: `damaged_in_transit` \|
`expired_in_storage` \| `count_correction` \| `returned_to_supplier` \|
`found_in_stock` \| `other`. An adjustment without a reason is a silent
change to a stock figure.

`quantity_before` and `quantity_after` are **recomputed server-side** and are
never accepted from the client — the request body is `extra="forbid"`, so a
client that sent its own would be refused with a `422` rather than being
silently dropped. Posting writes one `stock_movements` row per line and
updates `stock_levels` in the same transaction.

**The adjustment is posted by the time the client sees it.** There is no
draft an operator can come back to: an adjustment that has not moved
anything yet is a piece of paper, and a piece of paper is not a stock event.
Internally the header is written in `draft` so the totals can be filled in
once the lines are written, and the `posted` transition is the **last** thing
that happens in the transaction — the trigger freezes the figures the moment
the row leaves `draft`. A **posted adjustment is never edited** — a mistake is
a second, opposite adjustment, and the database refuses the edit.

**Response `201`** (a repeat of the same `Idempotency-Key` answers `200`
with the original adjustment)

```json
{
  "data": {
    "id": "…",
    "adjustment_number": "ADJ-2026-0001",
    "status": "posted",
    "adjustment_type": "damage",
    "reason_code": "damaged_in_transit",
    "location_id": "…",
    "location_name": "Main Pharmacy",
    "business_date": "2026-12-05",
    "total_quantity": "-2",
    "total_value": "16.40",
    "items": [
      { "medicine_id": "…", "batch_id": "…", "quantity": "-2",
        "quantity_before": "5", "quantity_after": "3",
        "unit_cost": "8.20", "total_value": "16.40" }
    ]
  }
}
```

**Errors:** `stock.insufficient`, `stock.negative_blocked`,
`batch.not_found`, `validation.failed`.

### 4.4 `GET /api/v1/stock-adjustments` · `GET /api/v1/stock-adjustments/{id}`

**Permission:** `stock.view`

The list takes `location_id`, `adjustment_type`, `status`, `page` and
`page_size`, and answers newest first. The detail carries the lines.

### 4.5 `POST /api/v1/stock-transfers`

**Permission:** `stock.transfer` · **`Idempotency-Key` required**

```json
{
  "from_location_id": "…",
  "to_location_id": "…",
  "transfer_date": "2026-12-05",
  "items": [
    { "medicine_id": "…", "batch_id": "…", "quantity": "10", "unit_id": "…" }
  ]
}
```

**The transfer is created in `draft` and nothing moves yet.** The source is
checked so that a transfer that could never be dispatched is refused while
it is still cheap to refuse. The two locations must differ.

In-transit is a distinct bucket: at dispatch the quantity leaves the
source's on-hand and sits in transit; at receipt it moves into the
destination.

### 4.5a `GET /api/v1/stock-transfers` · `GET /api/v1/stock-transfers/{id}`

**Permission:** `stock.view`

The list takes `from_location_id`, `to_location_id`, `status`, `page` and
`page_size`, and answers newest first. The detail carries the lines.

### 4.6 `POST /api/v1/stock-transfers/{id}/dispatch` · `POST /api/v1/stock-transfers/{id}/receive`

**Permission:** `stock.transfer` · **`Idempotency-Key` required**

Dispatch writes the outgoing `transfer_out` movements. Receipt writes the
incoming `transfer_in` movements. The two halves are equal and opposite, so
the total across the two locations is conserved.

**The idempotency distinguishes a retry from a mistake.** A repeat of the
*same* key returns the transfer that was already dispatched (`200`) — the
stock is not taken out twice. A *different* key against an
already-dispatched transfer is a `409`
(`stock_transfer.not_dispatchable`), because the operator meant something
else by it.

**Errors:** `stock_transfer.not_dispatchable`,
`stock_transfer.not_receivable`, `stock.negative_blocked`.

### 4.7 `POST /api/v1/stock-counts` · `POST /api/v1/stock-counts/{id}/post`

**Permission:** `stock.count` · **`Idempotency-Key` required on post**

A count line with `counted_quantity: null` means **not counted**, which is
distinct from counted as zero. The null is preserved, and the posting is
refused until every line has a number — a count that leaves a shelf's stock
alone by accident is indistinguishable from one that leaves it alone on
purpose.

**The system's quantity is snapshotted at posting.** The variance is the
difference between what was counted and what the shelf was believed to hold
at that moment, and it cannot be recomputed later against a quantity that
has since moved. Posting produces one `stock_movements` row of type
`stock_count` per varying line.

A repeat of the same `Idempotency-Key` returns the original count (`200`);
a different key against an already-posted count is a `409`
(`stock_count.already_posted`).

**Errors:** `stock_count.already_posted`, `stock.count_not_counted`.

### 4.7a `GET /api/v1/stock-counts` · `GET /api/v1/stock-counts/{id}`

**Permission:** `stock.view`

The list takes `location_id`, `status`, `page` and `page_size`, and answers
newest first. The detail carries the lines with their expected quantities
and their variances.

---

## 5. Point of sale — the critical path

### 5.1 `POST /api/v1/sales/validate`

**Permission:** `sales.create` · **Response `200`**

Validates every line and recomputes every figure. This is a **dry run** — it
writes nothing.

**Request**

```json
{
  "customer_id": null,
  "location_id": "…",
  "items": [
    { "medicine_id": "…", "batch_id": null, "quantity": "10",
      "unit_id": "…", "discount_percent": "10.0000" }
  ],
  "invoice_discount_amount": "0.00",
  "prescription_id": null
}
```

**Response `200`**

```json
{
  "data": {
    "valid": false,
    "items": [
      {
        "line_index": 0,
        "medicine_id": "…",
        "batch_id": "…",
        "suggested_batch_id": "…",
        "suggested_batch_reason": "fefo",
        "quantity": "10",
        "unit_id": "…",
        "unit_price": "12.50",
        "unit_cost": "8.20",
        "discount_percent": "10.0000",
        "discount_amount": "12.50",
        "tax_rule_id": null,
        "tax_rate": "0.0000",
        "tax_amount": "0.00",
        "line_total": "100.00",
        "available_quantity": "110",
        "problems": [
          { "code": "batch.expired", "params": { "expiry_date": "2026-11-30" } }
        ]
      }
    ],
    "totals": {
      "subtotal": "125.00",
      "line_discount_total": "12.50",
      "tax_total": "0.00",
      "invoice_discount_amount": "0.00",
      "rounding_amount": "0.00",
      "grand_total": "112.50"
    },
    "currency_code": "BDT"
  }
}
```

The server **suggests** a FEFO batch when the client did not name one, and
splits a line across batches when the requested quantity exceeds the first
batch's availability.

**Errors:** `validation.failed` for a malformed body. Line-level problems are
returned **in the body**, not as an HTTP error, so the cart can show all of
them at once.

### 5.2 `POST /api/v1/sales`

**Permission:** `sales.create` · **`Idempotency-Key` required**

**Request** — the checkout body:

```json
{
  "local_sale_id": "b2c3…uuid",
  "customer_id": null,
  "location_id": "…",
  "cash_register_session_id": "…",
  "source": "online",
  "device_id": null,
  "client_created_at": null,
  "prescription_id": null,
  "customer_note": null,
  "invoice_discount_amount": "0.00",
  "items": [
    { "medicine_id": "…", "batch_id": "…", "quantity": "10",
      "unit_id": "…", "discount_percent": "10.0000" }
  ],
  "payments": [
    { "payment_method_id": "…", "amount": "1000.00", "reference_number": null }
  ],
  "tender_amount": "1000.00"
}
```

**Client-sent prices, tax rates and totals are ignored.** Only `medicine_id`,
`batch_id`, `quantity`, `unit_id`, the discount *intent*, the payment methods
and the references are read. The server resolves everything else.

`local_sale_id` carries the offline client's UUID and is `UNIQUE`. A repeat
with the same `local_sale_id` returns the original sale with `200` — the
primary duplicate guard for an offline sale.

**Response `201`**

```json
{
  "data": {
    "id": "…",
    "sale_number": "PH2601-0001",
    "status": "posted",
    "payment_status": "paid",
    "source": "online",
    "customer": null,
    "location": { "id": "…", "name": "Main Store" },
    "cash_register_session_id": "…",
    "currency_code": "BDT",
    "subtotal": "125.00",
    "line_discount_total": "12.50",
    "invoice_discount_amount": "0.00",
    "tax_total": "0.00",
    "rounding_amount": "0.00",
    "grand_total": "112.50",
    "paid_amount": "1000.00",
    "change_amount": "887.50",
    "balance_due": "0.00",
    "items": [
      {
        "id": "…",
        "line_index": 0,
        "medicine_id": "…",
        "medicine_name": "Napa Extra",
        "generic_name": "Paracetamol",
        "batch_id": "…",
        "batch_number": "B-2214",
        "expiry_date": "2027-03-31",
        "manufacturer": "Square",
        "quantity": "10",
        "unit": { "id": "…", "code": "TAB", "name": "Tablet" },
        "unit_price": "12.50",
        "unit_cost_snapshot": "8.20",
        "discount_percent": "10.0000",
        "discount_amount": "12.50",
        "tax_rate": "0.0000",
        "tax_amount": "0.00",
        "line_total": "100.00",
        "is_prescription_item": false
      }
    ],
    "payments": [
      { "id": "…", "payment_method": { "id": "…", "code": "cash", "name": "Cash" },
        "amount": "1000.00", "applied_amount": "112.50",
        "change_amount": "887.50", "reference_number": null,
        "is_store_credit": false, "status": "captured" }
    ],
    "posted_at": "2026-12-05T09:15:00Z"
  }
}
```

The calculation order is fixed and identical on the server, in the receipt and
in the reports:

```
unit price → line discount → tax base → tax → line total
           → invoice discount → rounding → grand total
```

Rounding is applied **once**, at the defined point, with the configured rule.

**The checkout is one transaction.** On any failure the whole transaction
rolls back and **zero rows** remain. The transaction locks the `stock_levels`
rows `FOR UPDATE`, allocates the `sale_number` from `number_sequences`, and
writes the sale, the items, the payments, the stock movements, the stock level
updates, the customer transaction, the cash movement and the audit row
together.

**Errors:** `stock.insufficient`, `batch.expired`, `sale.prescription_required`,
`sale.discount_exceeds_cap`, `sale.credit_exceeds_balance`,
`sale.register_session_required`, `payment.reference_required`,
`sale.overpayment_not_allowed`.

### 5.3 `GET /api/v1/sales` · `GET /api/v1/sales/{id}`

**Permission:** `sales.view`

**Query:** `status`, `payment_status`, `customer_id`, `cashier_id`,
`location_id`, `from` / `to` (business dates), `source`, `search` (sale
number), `sort` (`created_at` default, `grand_total`, `sale_number`).

### 5.3a `GET /api/v1/sales/{id}/receipt`

**Permission:** `sales.view` · **Response `200`**

The receipt, as the **server's payload**. The client never assembles a
receipt from the cart, from the sale row it happens to be holding, or from
its own arithmetic: the figures on the paper are the figures the ledger
holds, to the last paisa.

**Query:** `reprint` (boolean, default `false`).

A receipt requested with `reprint=true` is marked as a reprint on its face.
A reprint is a second piece of paper for a sale that already has one, and
the shop has to be able to tell the two apart (staff guide §9.2).

**Response `200`**

```json
{
  "data": {
    "sale_id": "…",
    "sale_number": "PH2601-0001",
    "status": "posted",
    "payment_status": "paid",
    "source": "pos",
    "is_reprint": false,
    "currency_code": "BDT",
    "currency_symbol": "৳",
    "shop": {
      "name": "BunotiQ Pharmacy",
      "address": "12 Green Road, Dhaka",
      "phone": "+8801700000000",
      "email": null,
      "license_number": "LIC-12345",
      "logo_url": null,
      "signature_url": null
    },
    "customer_name": "A Customer",
    "customer_code": "CUS-001",
    "location_name": "Main Store",
    "items": [
      {
        "medicine_name": "Napa Extra 500mg",
        "generic_name": "Paracetamol",
        "batch_number": "B-1234",
        "expiry_date": "2027-06-30",
        "quantity": "10",
        "unit_name": "BOX",
        "unit_price": "12.50",
        "discount_percent": "10.0000",
        "discount_amount": "12.50",
        "tax_rate": "0.0500",
        "tax_amount": "5.63",
        "line_total": "125.00",
        "is_prescription_item": false
      }
    ],
    "payments": [
      {
        "method_name": "Cash",
        "amount": "200.00",
        "applied_amount": "125.00",
        "change_amount": "75.00",
        "reference_number": null
      }
    ],
    "subtotal": "125.00",
    "line_discount_total": "12.50",
    "invoice_discount_amount": "0.00",
    "tax_total": "5.63",
    "rounding_amount": "0.00",
    "grand_total": "125.00",
    "paid_amount": "200.00",
    "change_amount": "75.00",
    "balance_due": "0.00",
    "posted_at": "2026-12-07T14:22:31+06:00",
    "receipt_footer": "Thank you for choosing BunotiQ.",
    "receipt_terms": "Goods once sold are not returnable.",
    "paper_size": "thermal-80",
    "show_logo": false,
    "show_tax_breakdown": true,
    "show_discount_lines": true,
    "show_signature": false
  }
}
```

**Every money figure is a string.** `"125.00"` is printed as `125.00`. The
value is never run through `parseFloat` and back on the client, because a
float cannot hold every amount of money exactly, and a receipt that is a
paisa out is a receipt the shop cannot defend.

**The lines are the sale's snapshots, not the catalogue's.** `medicine_name`,
`batch_number` and `unit_name` are the values as they were at the moment of
the sale, so a receipt printed a year later still says what was sold.

**The layout settings travel with the payload.** `paper_size` and the four
`show_*` flags come from the business settings (§12.1) and are read by the
print CSS, so the client is not deciding how the receipt looks.

**Reading a receipt writes nothing.** A receipt is a document that already
exists; printing one is not an audit event, and no audit row is written for
it. The endpoint is a pure read.

A sale that does not exist is `404` (`sale.not_found`). A sale that exists
but the caller may not read is `403` (`permission.denied`).

### 5.4 `POST /api/v1/sales/{id}/payments`

**Permission:** `finance.record_payments` · **`Idempotency-Key` required**

Records an additional tender against a posted sale — for example a card
payment settling the balance after a cash tender. `payment_status` is
recomputed from `SUM(sale_payments.amount)` on every write.

**Request**

```json
{ "payment_method_id": "…", "amount": "100.00", "reference_number": "AUTH-9911" }
```

The tender settles the balance and may not exceed it — the excess is not
absorbed (`sale.overpayment_not_allowed`). A method that requires a
reference refuses one without it (`payment.reference_required`). A repeat of
the same `Idempotency-Key` returns the original tender with `200`; the key
lives in `sale_payments`'s own namespace, separate from `sales`'s, because a
checkout and a payment are different operations (§1.6).

**Response `201`** returns the whole sale, so the till can re-render the
receipt from it.

### 5.5 `POST /api/v1/sales/{id}/void`

**Permission:** `sales.void`

Marks the sale `voided` and writes **reversing** `stock_movements` rows. The
sale row itself is never edited — money is never edited. A sale with returns
against it cannot be voided (`sale.not_voidable`).

**Request**

```json
{ "reason": "Customer changed their mind" }
```

The reason is not optional: the stock comes back and the money goes back, so
the void is recorded in the audit trail with its reason. The reversals are
read from the **ledger** rather than recomputed from the sale lines, because
the ledger holds what was actually taken, split across batches.

### 5.6 `POST /api/v1/sales/{id}/returns`

**Permission:** `sales.process_returns` · **`Idempotency-Key` required**

**Request**

```json
{
  "reason_code": "damaged",
  "reason_note": "Box crushed",
  "restock_approved": false,
  "items": [
    { "sale_item_id": "…", "quantity": "2", "restock_quantity": "0",
      "disposition": "quarantine" }
  ],
  "refund_amount": "20.00",
  "refund_method_id": "…",
  "cash_refund_approved": false
}
```

The refund is computed **from the original sale lines** — the original unit
price, discount share and tax share are read from the `sale_items` snapshots,
never recomputed from today's price.

**Restock is approved per item.** A stock movement is written **only** for an
item approved as restockable. An unapproved return changes the money but not
the stock (ACC-7).

**Refund policy (DEC-18):** refund to the original method or to store credit.
A **cash** refund requires `cash_refund_approved` and is audited
(`sale.cash_refund_requires_approval`).

The refund is bounded by the amount actually **paid** on the original sale,
and a line cannot be returned more than it was sold. The sale's status moves
to `partially_returned` or `returned`; its money does not change — the return
is a separate document. A repeat of the same `Idempotency-Key` returns the
original return with `200`.

**Response `201`** returns the return with its lines, each carrying the
**original** unit price, discount share and tax share.

### 5.7 Quotations

A quotation is a **priced draft**. It reserves no stock and posts nothing to
the ledger. `available_quantity` on a line is a **display snapshot**, not a
reservation. Conversion creates a **new sale** with the prices re-resolved
server-side — the quotation is never mutated into a sale (DEC-14).

**The server prices the quotation.** The request carries no price, no tax
rate and no total: the schema does not have those fields, so a client-sent
price is **refused at the edge** rather than ignored (ACC-16). The only
figure the client sends is the **discount**, and it is an *intent* the
operator applies, not a price — it travels as a **percentage number**
(`10.0000` is 10%), because a discount is not a rate.

**The statuses** are `draft`, `sent`, `accepted`, `rejected`, `expired` and
`converted`. A quotation's money is **frozen** the moment it leaves
`draft`: the database refuses to change it afterwards, so a correction is a
**new** quotation and never an edit of a sent one.

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/quotations` | `sales.manage_quotations` |
| `POST` | `/api/v1/quotations` | `sales.manage_quotations` |
| `GET` | `/api/v1/quotations/{id}` | `sales.manage_quotations` |
| `PATCH` | `/api/v1/quotations/{id}` | `sales.manage_quotations` |
| `POST` | `/api/v1/quotations/{id}/send` | `sales.manage_quotations` |
| `POST` | `/api/v1/quotations/{id}/accept` | `sales.manage_quotations` |
| `POST` | `/api/v1/quotations/{id}/reject` | `sales.manage_quotations` |
| `POST` | `/api/v1/quotations/{id}/convert-to-sale` | `sales.create` |

Every write requires the CSRF token, and the two that create a document —
`POST /quotations` and the conversion — require an **`Idempotency-Key`**.

#### 5.7a `GET /api/v1/quotations`

**Permission:** `sales.manage_quotations`

**Query:** `status`, `customer_id`, `location_id`, `from`, `to`, `search`,
`page`, `page_size`.

`from` and `to` are **business dates** in the pharmacy's timezone
(`Asia/Dhaka`), so a quotation raised at 09:00 local belongs to that day
however the UTC clock falls. `search` matches the **quotation number only**.

The response is a **bare array** of rows — `quotation_number`, `status`,
`customer_name`, `location_id`, the four totals, `quotation_date`,
`valid_until`, `converted_sale_id` and `item_count`. Every amount is a
**string** at the column's own scale.

#### 5.7b `POST /api/v1/quotations`

**Permission:** `sales.manage_quotations` · **`Idempotency-Key` required**

Raises a quotation in `draft`. **No stock is touched** — a quotation
reserves no stock and posts nothing to the ledger.

**Request**

```json
{
  "customer_id": "…",
  "valid_until": "2026-12-21",
  "notes": "Deliver before Friday.",
  "terms": "Payable on delivery.",
  "items": [
    {
      "medicine_id": "…",
      "batch_id": null,
      "quantity": "10",
      "unit_id": "…",
      "discount_percent": "10.0000",
      "notes": null
    }
  ]
}
```

`customer_id` is optional: a **walk-in** quote needs no customer record. So
is `valid_until` — a quotation with no `valid_until` does not expire, and
the server enforces the date on the conversion path, so a lapsed quote
cannot become a sale even before the nightly job has marked it.

`batch_id` may be null: the quote is then for the medicine, without pinning
a batch. A quotation does **not** run the FEFO selection, because a quote
that silently picked a batch would be promising a batch the customer never
agreed to.

**Response `201`** returns the quotation with its lines. A repeat of the
same `Idempotency-Key` returns the original with `200`.

#### 5.7c `GET /api/v1/quotations/{id}` · `PATCH /api/v1/quotations/{id}`

**Permission:** `sales.manage_quotations`

The detail returns the quotation with its lines, each carrying the
**snapshot** of what the customer was told — the medicine name as quoted,
the unit price, the discount and the tax rate. A later price change cannot
rewrite them.

The `PATCH` changes a quotation that is still a **draft**. A quotation that
has been sent has told the customer a price, so it is not editable — the
refusal is `quotation.not_editable`. When `items` is present the lines are
**replaced** and the totals are recomputed by the server; the request still
carries no total.

#### 5.7d `POST /api/v1/quotations/{id}/send` · `/accept` · `/reject`

**Permission:** `sales.manage_quotations`

The three moves of the lifecycle, and only the three the status allows:

- **`send`** — the quote leaves `draft`, and from that moment its money is
  frozen. Only a `draft` can be sent (`quotation.not_sendable`).
- **`accept`** — the customer said yes. Only a **sent** quote can be
  accepted (`quotation.not_acceptable`); a draft has not been offered yet,
  so accepting it would record a conversation that never happened.
- **`reject`** — the customer declined. The **reason** has its own column
  and is **not** written into `notes`: `notes` is one of the things the
  customer was told and is frozen once the quotation leaves `draft`, while
  the reason is what the customer said afterwards. An **accepted** quote
  cannot be rejected (`quotation.not_rejectable`) — the customer said yes,
  and the correction is a new quotation.

#### 5.7e `POST /api/v1/quotations/{id}/convert-to-sale`

**Permission:** `sales.create` · **`Idempotency-Key` required`

Turns an **accepted** quotation into a sale. Turning a quote into a sale is
raising a sale, so it needs the right to raise one — `sales.create`, not
`sales.manage_quotations`.

**The conversion is one transaction.** The sale is written by
`sale_service.post_sale()` — the same code that writes every other sale — so
the sale, its lines, its tenders, its stock movements and its stock levels
are written exactly as an ordinary till sale is. A failure part-way through
leaves **zero** rows behind: no sale, no stock movement, and the quotation
still `accepted`.

**A quotation is a promise; the sale is the fact.** The sale is a **new**
document. The quotation is not mutated into one — it is marked `converted`
and `converted_sale_id` names the sale.

**Request**

```json
{
  "payment_method_id": null,
  "tender_amount": null,
  "cash_register_session_id": null
}
```

The tender is optional: agreeing to a price is not the same as paying, so
a converted quotation is usually **unpaid** and the till settles it at the
counter. A conversion that takes **cash** must name an open cash register
session (DEC-15) — `sale.register_session_required`; one that takes no
tender names none and needs none.

A repeat of the same `Idempotency-Key` returns the **original** sale with
`200`, not a second sale.

**Response `201`** returns both documents: the quotation that became a sale,
and the sale it became — `quotation`, `sale_id` and `sale_number`.

#### 5.7f The expiry job

A quotation whose `valid_until` has passed is marked `expired` by the
nightly job. Expiry is a **status**, not a deletion, and it does not affect
stock either way (DEC-14).

### 5.8 `GET /api/v1/payment-methods`

**Permission:** `sales.access`

Returns the configured tenders with `code`, `name`, `is_cash`, `is_credit`,
`requires_reference`, `is_online`, `sort_order`, `is_active`. `"Mixed"` is a
**derived display value** for a sale with more than one tender — it has no
row and is never seeded (DEC-10).

The tenders are the shop's own configuration — how it takes money — so the
route is gated on `sales.access`, the right to open the point of sale. A
cashier passes; an Inventory Clerk does not need to know which tenders the
till accepts.

**Changing a tender is a different act**, and it is a different permission:
see §12.6.

---

## 6. Customers

### 6.1 `GET /api/v1/customers` · `POST /api/v1/customers`

**Permission:** `customers.view_customers` / `customers.add_customer`

**Query:** `search` (name, phone, customer code), `customer_type`,
`customer_group_id`, `has_balance`, `sort`.

The list response includes the **derived** figures — `current_balance` and
`total_purchases` — computed from `customer_transactions`, never stored as
editable columns (F-58, F-60).

### 6.2 `GET /api/v1/customers/{id}` · `PATCH /api/v1/customers/{id}`

**Permission:** `customers.view_customers` / `customers.edit_customer`

### 6.3 `GET /api/v1/customers/{id}/transactions`

**Permission:** `customers.view_transactions`

The append-only customer ledger, newest first, with `transaction_number`
(`CTX-{YYYY}-{NNNN}`), `transaction_type`, `debit_amount`, `credit_amount`,
`balance_after`, `reference_type`, `reference_id`, `business_date`.

### 6.4 `GET /api/v1/customer-groups` · `POST` · `PATCH`

**Permission:** `customers.view_customers` (GET) / `customers.manage_groups`
(POST, PATCH)

The split is deliberate. **Reading the groups is `customers.view_customers`**,
not `customers.manage_groups`: the till reads the groups to price a line, and
the group list carries no PHI. A read the till needs is not a privileged
write — the same pattern Phase 3 used for `GET /barcodes/lookup`. **Writing** a
group is `customers.manage_groups`, because a group's discount is money and
changing a discount rule is not a read.

Returns `discount_percent` (automatic, applied at line level before tax) and
`max_discount_percent` (the Cashier ceiling). A **manager** may exceed the
group cap up to a configured maximum (DEC-6); a cashier may not. The Manager's
numeric ceiling is a business setting and is unset until the pilot sets it.

### 6.5 `GET /api/v1/customer-transactions`

**Permission:** `customers.view_transactions`

A ledger-wide view across all customers, for the reports.

---

## 7. Prescriptions

### 7.1 `GET /api/v1/prescriptions` · `POST /api/v1/prescriptions`

**Permission:** `prescriptions.view` / `prescriptions.create`

**`Idempotency-Key` required on create.**

**Request**

```json
{
  "customer_id": null,
  "patient_name": "Rashed Uddin",
  "patient_age": 45,
  "patient_gender": "male",
  "patient_contact": "0171…",
  "doctor_name": "Dr. Ayesha Siddiqua",
  "doctor_registration_no": "…",
  "hospital_or_clinic": null,
  "issue_date": "2026-12-05",
  "validity_days": 30,
  "priority": "normal",
  "notes": null,
  "clinical_notes": "…",
  "items": [
    { "medicine_id": "…", "quantity": "20", "unit_id": "…",
      "dosage": "1 tablet", "frequency": "twice daily",
      "duration": "7 days", "instructions": "After meals" }
  ]
}
```

**Response `201`**

```json
{
  "data": {
    "id": "…",
    "prescription_number": "RX-2026-0001",
    "status": "received",
    "customer_id": null,
    "patient_name": "Rashed Uddin",
    "patient_age": 45,
    "patient_gender": "male",
    "doctor_name": "Dr. Ayesha Siddiqua",
    "issue_date": "2026-12-05",
    "valid_until": "2027-01-04",
    "priority": "normal",
    "items": [
      { "id": "…", "medicine_id": "…", "quantity": "20",
        "dispensed_quantity": "0", "status": "pending",
        "dosage": "1 tablet", "frequency": "twice daily", "duration": "7 days" }
    ],
    "created_at": "2026-12-05T09:15:00Z"
  }
}
```

> **Clinical notes are excluded from this response.** `clinical_notes` is
> returned only by `GET /prescriptions/{id}` and only when the caller holds
> `prescriptions.clinical_notes.view` (DEC-9). A caller with `prescriptions.view`
> but not the clinical-notes grant receives the resource **without** the field
> — not an error, and not a null placeholder.

`patient_age` and `patient_gender` are collected **only if a legal need is
documented** (DEC-8) and are stored as *age at issue*, never a date of birth.

### 7.1a `PATCH /api/v1/prescriptions/{id}`

**Permission:** `prescriptions.create`

Edits the prescription in place. **Legal only while nothing has been
dispensed.** Before the first dispense a prescription is a draft clinical
record, and editing it in place is correct — a pharmacist who mistypes a
dosage must not have to void the whole record. After a dispense the
prescription is an authorisation already acted upon, so it freezes:
`409 prescription.already_dispensed`.

**Lines are replaced, not merged.** A line the client omits becomes
`status = 'cancelled'`; it is never deleted, because a cancelled line is
part of the clinical history. `dispensed_quantity` is never client-writable,
and a PATCH that would reduce a dispensed line is
`422 prescription.quantity_exceeded`.

Every edit writes an audit row.

### 7.2 `GET /api/v1/prescriptions/{id}`

**Permission:** `prescriptions.view`

Returns the full resource. `clinical_notes` is present only when the caller
holds `prescriptions.clinical_notes.view`. `prescriptions.print` includes the
notes only if the caller holds the clinical-notes grant.

**Errors:** `permission.phi_denied` is **not** returned for the missing field —
the field is simply absent. `permission.phi_denied` is reserved for an
explicit request for a PHI-only resource.

### 7.3 `POST /api/v1/prescriptions/{id}/dispensings`

**Permission:** `prescriptions.dispense`

```json
{
  "items": [
    { "prescription_item_id": "…", "batch_id": "…", "quantity": "10" }
  ],
  "payments": [
    { "payment_method_id": "…", "amount": "125.00" }
  ]
}
```

The dispensing is **always tied to a sale**. The endpoint creates the sale,
the sale items, the payments, the dispensing, the dispensing items, the stock
movements and the prescription status updates **in one transaction**.

A **partial dispense is a first-class outcome** — the row records only what
left the shelf, and the prescription item's `dispensed_quantity` reflects the
remainder still owed (ACC-12).

**Errors:** `prescription.expired`, `prescription.already_dispensed`,
`prescription.quantity_exceeded`, `stock.insufficient`.

### 7.4 `GET /api/v1/prescriptions/{id}/dispensings`

**Permission:** `prescriptions.view`

### 7.5 Attachments

| Method | Path | Permission |
|---|---|---|
| `POST` | `/api/v1/prescriptions/{id}/attachments` | `prescriptions.attach` |
| `GET` | `/api/v1/prescriptions/{id}/attachments` | `prescriptions.view` |
| `GET` | `/api/v1/attachments/{id}/content` | `prescriptions.view` |
| `DELETE` | `/api/v1/attachments/{id}` | `prescriptions.attach` |

Upload accepts `multipart/form-data`. The bytes are stored **outside the web
root** and served through the authorising endpoint, which **logs every
access**. `file_name` is never used as a path. Maximum 10 MB.

Attachments are **never cached offline**.

### 7.6 `POST /api/v1/prescriptions/{id}/print`

**Permission:** `prescriptions.print`

Returns the print-ready payload. The print layout itself is a frontend
concern.

### 7.7 Expiry

Prescription expiry runs as a **scheduled job**, not a lazy read-time check.
It writes a System-attributed entry and the record is **never deleted**
(DEC-17).

---

## 8. Purchasing

### 8.1 Suppliers

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/suppliers` | `purchases.manage_suppliers` |
| `POST` | `/api/v1/suppliers` | `purchases.manage_suppliers` |
| `GET` | `/api/v1/suppliers/{id}` | `purchases.manage_suppliers` |
| `PATCH` | `/api/v1/suppliers/{id}` | `purchases.manage_suppliers` |

`supplier_code` is server-minted (`SUP-{NNNN}`).

### 8.2 Purchase orders

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/purchase-orders` | `purchases.view_purchases` |
| `POST` | `/api/v1/purchase-orders` | `purchases.create_purchase_orders` |
| `GET` | `/api/v1/purchase-orders/{id}` | `purchases.view_purchases` |
| `PATCH` | `/api/v1/purchase-orders/{id}` | `purchases.create_purchase_orders` |
| `POST` | `/api/v1/purchase-orders/{id}/submit` | `purchases.create_purchase_orders` |
| `POST` | `/api/v1/purchase-orders/{id}/approve` | `purchases.approve_orders` |
| `POST` | `/api/v1/purchase-orders/{id}/cancel` | `purchases.approve_orders` |

Lifecycle: `draft` → `pending_approval` → `approved` → `in_transit` →
`received` → `cancelled`. Only an **approved** PO may be received against.
Approval is permission-gated and writes an audit row.

**`in_transit` and `received` are derived, never hand-set.** They change
only when a goods receipt is **posted** against the PO:

- `in_transit` — the first GRN has been posted against the PO. It is a
  *physical* state: the only event that proves the goods moved is a goods
  receipt being posted, so deriving it makes the state unforgeable.
- `received` — every PO line's `received_quantity` equals its `quantity`,
  computed from the posted GRN items.

`PATCH` is legal **only** while `status = 'draft'`; otherwise it is
`422 validation.failed` with the current and the attempted status in
`params`.

Lines live in `purchase_order_items` and are editable while the PO is a draft.
`received_quantity` may never exceed `quantity`.

### 8.3 Purchases

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/purchases` | `purchases.view_purchases` |
| `POST` | `/api/v1/purchases` | `purchases.create_purchase_orders` |
| `GET` | `/api/v1/purchases/{id}` | `purchases.view_purchases` |
| `PATCH` | `/api/v1/purchases/{id}` | `purchases.create_purchase_orders` |
| `POST` | `/api/v1/purchases/{id}/post` | `purchases.create_purchase_orders` |

**`Idempotency-Key` required on create.**

`payment_status` and `goods_receipt_status` are **independent axes**, so
"partial payment with goods received" is representable (F-45).

**Payment is taken at post time.** `POST /purchases/{id}/post` accepts an
optional `payments` array and sets `paid_amount`, `balance_due` and
`payment_status` in the posting transaction. This is required, not optional:
F-45 demands that "partial payment with goods received" be representable,
and the two axes are independent.

A **separate** `POST /purchases/{id}/payments` endpoint is **deferred to
Phase 8** — settling a balance after posting needs the Finance ledger
(`financial_transactions`) and the `finance.record_payments` permission.
The Finance ledger those two need now exists (Phase 7), so what remains is
the endpoint itself.

**`payment_status` is never accepted from a client.** It is recomputed from
`paid_amount` against `total_amount`, exactly as the sale path does. The
same is true of `subtotal`, `discount_total`, `tax_total` and
`total_amount` — the server recomputes them, so a client-sent total is
ignored rather than trusted.

### 8.4 Goods receipts

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/goods-receipts` | `purchases.view_purchases` |
| `POST` | `/api/v1/goods-receipts` | `purchases.create_purchase_orders` |
| `GET` | `/api/v1/goods-receipts/{id}` | `purchases.view_purchases` |
| `POST` | `/api/v1/goods-receipts/{id}/post` | `purchases.create_purchase_orders` |

**Posting is the moment the batches exist.** One transaction inserts the GRN
items, the `medicine_batches`, the `stock_levels` rows and the
`stock_movements` — or none of them.

`manufactured_batch_id` on each line is the link proving that posting created
the batch (ACC-13). `expiry_date` is **required** — a batch with no expiry
cannot be sold safely.

Partial receipt is supported: `received_quantity` on the PO line is
incremented, and it may never exceed the ordered quantity.

**The GRN response carries three distinct numbers** (defect #13): the
goods receipt's own `grn_number`, the `po_number` resolved from
`purchase_order_id`, and the `purchase_number` resolved from `purchase_id`.
They are never conflated — a receipt with no purchase order shows an em
dash in the PO column, not the purchase's number.

### 8.5 Purchase returns

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/purchase-returns` | `purchases.process_returns` |
| `POST` | `/api/v1/purchase-returns` | `purchases.process_returns` |
| `GET` | `/api/v1/purchase-returns/{id}` | `purchases.process_returns` |
| `POST` | `/api/v1/purchase-returns/{id}/approve` | `purchases.process_returns` |
| `POST` | `/api/v1/purchase-returns/{id}/reject` | `purchases.approve_orders` |

**`Idempotency-Key` required on create.**

`reason_code` is one of five controlled values — `expired`, `damaged`,
`wrong_item`, `quality_issue`, `over_stock`. A controlled list in the schema,
not free text.

**Credit is not issued until the return is approved.** Restocking happens on
approval and posts a `stock_movements` row of type `purchase_return`.

**Rejecting is an approval act, so it takes the approval permission**
(`purchases.approve_orders`), not the returns permission: the person who
raised the return is not the person who decides it. A rejection requires a
`reason`, moves the status to `rejected`, leaves `credit_issued_at` null,
writes **no** stock movement, and writes an audit row. Without this
endpoint the `rejected` state would be dead schema — a status that cannot be
entered.

---

## 9. Finance

**Implemented in Phase 7.** Every list endpoint in this section answers with
the **list envelope** (`{data, meta}`), not a bare array — the same shape the
Catalogue and Stock groups use.

Two rules run through the whole group.

**The client never says what the drawer should hold.** A close sends what the
cashier *counted*; the server computes what the drawer *should* hold from the
session's own cash movements and reports the difference. A client that could
assert the expected figure could assert the variance away.

**Money that has been recorded is not rewritten.** A posted expense's amount
is not editable — a mistake is a cancellation, which reverses the cash
movement and writes a reversing ledger row, so the correction is visible
rather than silent.

### 9.1 `GET /api/v1/cash-registers` · `POST /api/v1/cash-registers`

**Permission:** `finance.cash_register`

**Query (list):** `page`, `page_size`.

**Response `200` (list)**

```json
{
  "data": [
    {
      "id": "…",
      "name": "Front Counter",
      "location_id": "…",
      "is_active": true,
      "current_session_id": "…",
      "current_session_status": "open",
      "created_at": "2026-12-05T08:00:00+00:00"
    }
  ],
  "meta": { "page": 1, "page_size": 25, "total": 1, "total_pages": 1 }
}
```

`current_session_id` and `current_session_status` are the register's **open**
session, or `null`. A register carries `current_session_id` rather than a
`code`, because a register has no number of its own — the session does.

**Body (create)**

```json
{ "name": "Front Counter", "location_id": null, "is_active": true }
```

`name` is required; `location_id` is optional; `is_active` defaults to `true`.

### 9.2 Register sessions

| Method | Path | Permission | Idempotency |
|---|---|---|---|
| `GET` | `/api/v1/cash-register-sessions` | `finance.cash_register` | — |
| `POST` | `/api/v1/cash-register-sessions` | `finance.cash_register` | — |
| `GET` | `/api/v1/cash-register-sessions/{register_session_id}` | `finance.cash_register` | — |
| `POST` | `/api/v1/cash-register-sessions/{register_session_id}/close` | `finance.cash_register` | — |
| `POST` | `/api/v1/cash-register-sessions/{register_session_id}/review` | `finance.cash_register` | — |

**Query (list):** `cash_register_id`, `status` (`open` \| `closed` \|
`reviewed`), `from`, `to`, `page`, `page_size`.

**Open** — `POST` with `cash_register_id` and `opening_float`.

```json
{ "cash_register_id": "…", "opening_float": "5000.00", "note": null }
```

**One open session per register**; a second open attempt is `409
register.session_already_open` (DEC-15). The opening float is written as an
`opening_float` cash movement, so the drawer is accounted for from the first
moment rather than from the first sale.

**Close** — `POST` with `closing_counted` and an optional `variance_note`.

```json
{ "closing_counted": "4820.00", "variance_note": "two hundred short" }
```

`expected_cash` and `variance_amount` are **absent from the body by design**:
the server computes `expected_cash` from the session's cash movements and
sets `variance_amount = closing_counted − expected_cash`. A **short** is
negative and a **surplus** is positive. A non-zero variance writes a
`closing_adjustment` cash movement, so the drawer's running balance ends at
exactly what was counted — the variance is visible in the ledger, not only in
a column.

**Review** — `POST` with an optional `note`. A `reviewed` state follows
`closed`: a supervisor has looked at the variance and accepted it. A session
that is still open cannot be reviewed — there is no variance to review yet.

**Response `200` (a session)**

```json
{
  "data": {
    "id": "…",
    "cash_register_id": "…",
    "register_name": "Front Counter",
    "status": "closed",
    "opened_by": "…",
    "opened_at": "2026-12-05T08:00:00+00:00",
    "closed_by": "…",
    "closed_at": "2026-12-05T18:00:00+00:00",
    "reviewed_by": null,
    "reviewed_at": null,
    "opening_float": "5000.00",
    "closing_counted": "4820.00",
    "expected_cash": "5020.00",
    "variance_amount": "-200.00",
    "variance_note": "two hundred short",
    "total_sales_amount": "12450.00",
    "total_cash_in": "5000.00",
    "total_cash_out": "4430.00"
  }
}
```

`expected_cash` and `variance_amount` are **never null** — they are `0.00`
before the drawer has moved, not absent.

A **cash sale with no open session is rejected** with
`sale.register_session_required`.

### 9.3 `GET /api/v1/cash-movements`

**Permission:** `finance.cash_register`

**Query:** `cash_register_session_id`, `movement_type`, `from`, `to`,
`page`, `page_size`.

**Response `200`**

```json
{
  "data": [
    {
      "id": "…",
      "cash_register_session_id": "…",
      "movement_type": "expense",
      "direction": "out",
      "amount": "1200.00",
      "balance_after": "3820.00",
      "description": "Electricity bill",
      "reference_type": "expense",
      "reference_id": "…",
      "occurred_at": "2026-12-05T13:20:00+00:00",
      "created_by": "…"
    }
  ],
  "meta": { "page": 1, "page_size": 25, "total": 1, "total_pages": 1 }
}
```

`movement_type` distinguishes `expense` from `withdrawal` — a withdrawal is
money taken out by the owner; an expense is money spent (F-66). They are
different acts and the drawer reconciles them separately.

### 9.4 Expenses

| Method | Path | Permission | Idempotency |
|---|---|---|---|
| `GET` | `/api/v1/expenses` | `finance.manage_expenses` | — |
| `POST` | `/api/v1/expenses` | `finance.manage_expenses` | **required** |
| `GET` | `/api/v1/expenses/{expense_id}` | `finance.manage_expenses` | — |
| `PATCH` | `/api/v1/expenses/{expense_id}` | `finance.manage_expenses` | — |
| `POST` | `/api/v1/expenses/{expense_id}/cancel` | `finance.manage_expenses` | — |

**Query (list):** `category`, `status` (`draft` \| `posted` \| `cancelled`),
`from`, `to`, `search`, `page`, `page_size`.

**Body (create)**

```json
{
  "expense_date": "2026-12-05",
  "category": "utilities",
  "description": "Electricity bill — December",
  "payment_method_id": "…",
  "amount": "1200.00",
  "tax_amount": "0.00",
  "vendor_name": "DPDC",
  "receipt_number": "INV-8821",
  "cash_register_session_id": "…",
  "notes": null
}
```

`category` ∈ `rent` \| `utilities` \| `salary` \| `transport` \|
`maintenance` \| `supplies` \| `other` — a **closed** vocabulary, so an
unknown value is a `422` at the edge rather than a mystery in the ledger.

`expense_number` is **absent from the body**: the server mints it
(`EXP-{YYYY}-{NNNN}`).

`cash_register_session_id` is **required for a cash expense** — the server
refuses a cash expense that is not in a drawer, because cash that left the
shop but was not recorded against the drawer cannot be reconciled by anyone.
A **cash** expense also writes a `cash_movements` row of type `expense`, in
the same transaction.

**Body (update)** — every field is optional. A **posted** expense's `amount`
and `tax_amount` cannot be edited; the server refuses the edit, because money
that has been recorded is corrected by cancelling, not by rewriting.

**Body (cancel)**

```json
{ "reason": "Recorded twice" }
```

`reason` is required. The row **stays** — it moves to `cancelled`, and a
reversing cash movement and a reversing ledger row are written. The
correction is visible in the ledger rather than the expense simply vanishing.

**Response `200`**

```json
{
  "data": {
    "id": "…",
    "expense_number": "EXP-2026-0001",
    "expense_date": "2026-12-05",
    "category": "utilities",
    "description": "Electricity bill — December",
    "payment_method_id": "…",
    "payment_method_code": "cash",
    "amount": "1200.00",
    "tax_amount": "0.00",
    "vendor_name": "DPDC",
    "receipt_number": "INV-8821",
    "cash_register_session_id": "…",
    "status": "posted",
    "notes": null,
    "created_by": "…",
    "created_at": "2026-12-05T13:20:00+00:00",
    "updated_at": "2026-12-05T13:20:00+00:00"
  }
}
```

`payment_method_code` is the **catalogue code** (`cash`, `card`,
`mobile_banking`, `bank_transfer`, `store_credit`) so a list can label the
tender without a second round-trip. `created_by` is never null — an expense
has an author.

### 9.5 Income

| Method | Path | Permission | Idempotency |
|---|---|---|---|
| `GET` | `/api/v1/income` | `finance.view_transactions` | — |
| `POST` | `/api/v1/income` | `finance.view_transactions` | **required** |
| `GET` | `/api/v1/income/{income_id}` | `finance.view_transactions` | — |
| `POST` | `/api/v1/income/{income_id}/cancel` | `finance.view_transactions` | — |

**Query (list):** `source`, `status`, `from`, `to`, `search`, `page`,
`page_size`.

**Body (create)**

```json
{
  "income_date": "2026-12-05",
  "source": "other",
  "description": "Return of an unused carton",
  "amount": "450.00",
  "payment_method_id": "…",
  "reference_type": "customer",
  "reference_id": "…",
  "cash_register_session_id": "…",
  "notes": null
}
```

`source` ∈ `sales` \| `services` \| `refunds` \| `other` — a closed
vocabulary, for the same reason the expense category is. The Income page's
`"Other"` aggregate is **documented as** `Refunds + Other` (F-67).

`income_number` is **absent from the body**: the server mints it
(`INC-{YYYY}-{NNNN}`).

A **cash** income entry also writes a `deposit` cash movement, so the money
that arrived is in the drawer and in the ledger.

**Body (cancel)** — `{ "reason": "…" }`, required. The row stays and moves to
`cancelled`, with a reversing cash movement and a reversing ledger row.

**Response `200`** — as the expense row, with `income_number` in place of
`expense_number` and the `source` vocabulary in place of `category`.

### 9.6 `GET /api/v1/transactions`

**Permission:** `finance.view_transactions`

The **financial ledger** — a traceable register *over* the source records,
not a replacement for them. `transaction_code` is `TXN-{YYYY}-{NNNN}` and is
the cross-module join key. `TXN-` is the **financial** ledger only; the
customer ledger uses `CTX-`.

**Query:** `transaction_type`, `direction` (`in` \| `out`), `source_type`,
`party_type`, `party_id`, `from` / `to`, `search` (transaction code),
`page`, `page_size`.

**Response `200`**

```json
{
  "data": [
    {
      "id": "…",
      "transaction_code": "TXN-2026-0001",
      "transaction_type": "expense",
      "direction": "out",
      "transaction_date": "2026-12-05",
      "amount": "1200.00",
      "currency_code": "BDT",
      "source_type": "expense",
      "source_id": "…",
      "source_number": "EXP-2026-0001",
      "party_type": null,
      "party_id": null,
      "payment_method_id": "…",
      "cash_register_session_id": "…",
      "description": "Electricity bill — December",
      "created_at": "2026-12-05T13:20:00+00:00"
    }
  ],
  "meta": { "page": 1, "page_size": 25, "total": 1, "total_pages": 1 }
}
```

**The direction is the server's.** A row carries `direction` alongside a
signed `amount`, so the two never have to be reconciled against each other:
the client reads the sign the server wrote. `source_type` ∈ `sale` \|
`expense` \| `income` \| `purchase` \| `customer` \| `manual`, and
`source_id` is the row's origin — so every ledger row points back at the
document that carries the money.

---

## 10. Reports

**Implemented in Phase 7.**

`GET /api/v1/reports/{kind}` where `kind` ∈ `sales`, `purchases`,
`inventory`, `expiry`, `profit-loss`, `tax`, `customers`.

**Permission:** the matching report permission — `reports.sales_reports`,
`reports.purchase_reports`, `reports.inventory_reports`, `reports.expiry.view`,
`reports.profit_loss`, `reports.tax_reports`, `reports.customers.view`.

**Shared query parameters:** `from`, `to` (business dates, `Asia/Dhaka`),
`location_id`, `format` (`json` | `csv`).

**The kind is a closed set.** An unknown kind is `404 report.not_found`, not
a default report: a typo in the path segment must not silently return the
wrong numbers, because the wrong numbers look exactly like the right ones.

**Response `200`**

```json
{
  "data": { "…": "…" },
  "meta": {
    "from": "2026-12-01",
    "to": "2026-12-05",
    "generated_at": "2026-12-05T09:15:00Z",
    "currency_code": "BDT"
  }
}
```

With `format=csv` the response is the **CSV rendering of the same figures** —
a different rendering, not a different calculation. The numbers are written
at the column's own scale (`48250.00`, never `48250`), because a CSV that
re-renders `48250.00` as `48250` has lost the two decimals and a spreadsheet
will read it as a different number.

Each kind returns its own `data` shape:

| Kind | `data` contains |
|---|---|
| `sales` | Net sales (posted sales − returns − voids), by cashier, top medicines, monthly trend |
| `purchases` | Received separated from ordered, by category, top suppliers, trend |
| `inventory` | On-hand, reserved and available as **three distinct figures**, value, by category, low and out of stock |
| `expiry` | Grouped by actual expiry date and remaining quantity, with value at risk |
| `profit-loss` | Revenue = posted sales − returns − discounts; COGS = Σ `unit_cost_snapshot × quantity`; gross and net profit |
| `tax` | Sales tax collected, purchase tax paid, net liability — **from tax snapshots, not recomputed** |
| `customers` | Revenue by group, top customers, new customers per month; **volume separated from outstanding balance** |

Historical COGS is **never** derived from a current purchase price — the
profit-and-loss report reads `sale_items.unit_cost_snapshot`. A tax rule
changed last week does not rewrite last month's return: the tax report reads
the documents' own tax snapshots.

**Revenue and outstanding balance are separate figures.** Money received and
money owed are not the same thing, and a report that added them together
would report a number that means nothing.

---

## 11. Dashboard and notifications

### 11.1 `GET /api/v1/dashboard`

**Permission:** `dashboard.view`

Every figure the workspace shows, in **one response**, computed from the
shop's own transactions. The client asks for it once and the screen reads
from that one answer — so the tiles, the chart and the tables cannot
disagree with each other, because they are the same figures.

**Query:** `location_id` (optional) — restricts the figures to one
location.

```json
{
  "data": {
    "generated_at": "2026-12-05T14:22:31+06:00",
    "business_date": "2026-12-05",
    "stats": {
      "today_sales": "48250.00",
      "today_sales_count": 38,
      "today_average_ticket": "1269.74",
      "month_sales": "1184000.00",
      "month_sales_count": 291,
      "month_average_ticket": "4068.73",
      "outstanding_balance": "12500.00",
      "payables": "84200.00",
      "inventory_value": "612340.00",
      "inventory_items": 1841,
      "low_stock_count": 7,
      "out_of_stock_count": 2,
      "pending_prescriptions": 3,
      "expiring_batches": 12,
      "expiring_soon": 4,
      "expiring_value": "18400.00",
      "pending_purchase_orders": 1
    },
    "trend": [ { "date": "2026-11-22", "sales": "0.00", "count": 0 } ],
    "top_medicines": [ { "…": "…" } ],
    "low_stock": [ { "…": "…" } ],
    "expiring": [ { "…": "…" } ],
    "recent_sales": [ { "…": "…" } ],
    "pending_prescriptions": [ { "…": "…" } ],
    "stock_by_category": [ { "…": "…" } ]
  }
}
```

**Money arrives as a string.** The server sends `"48250.00"`, not
`48250.0`. A float cannot hold every amount of money exactly, and a
dashboard that adds a hundred floats and is a fraction of a taka out is
a dashboard the shop cannot trust against the bank. Quantities are strings
too, whole units only — `"20"` is twenty units, never `20.0`.

**There are no deltas.** An earlier draft of this contract promised a
`today_sales_delta_percent` against "same period yesterday". There is
none, because the server does not compute one, and a delta invented on
the client is a delta nobody can check. The contract records what the
endpoint actually returns.

The rules the figures obey:

- **The business day is Asia/Dhaka.** A sale made at 20:00 in Dhaka is
  that evening's business, even though it is still the previous
  calendar day in UTC.
- **A voided sale is excluded entirely** — counted neither in the sales
  nor in the average.
- **A completed return comes back out.** The money went home.
- **The outstanding balance is reported separately from revenue.** It
  is credit the shop has extended, not money it has earned.
- **A count covers every matching row,** not only the ones the screen
  can show. A dashboard that says "3" because it could only show three
  is lying about the shop's stock.
- **The trend carries its empty days.** A chart that omits them draws a
  line through them and makes a quiet Tuesday look like a Saturday.
- **The stock's value is at cost,** not at the selling price, and the
  category breakdown sums to the inventory figure.
- **A medicine with no category is shown as "Uncategorised",** not
  dropped. A medicine that vanishes from the chart is a medicine the
  manager has stopped seeing.
- **The clinical notes are not here.** They need the separate
  `prescriptions.clinical_notes.view` permission, which a cashier does
  not hold.

### 11.2 `GET /api/v1/notifications`

**Permission:** `notifications.view`

Returns **the caller's own** notifications — read from
`notification_recipients`, not from a global list. The topbar bell and the
Notifications page must read this **one source** (F-86).

**Query:** `unread_only`, `type`, `severity`, `include_dismissed`, `page`,
`page_size`.

| Query | Type | Default | What it does |
|---|---|---|---|
| `unread_only` | boolean | `false` | Only the notifications the caller has not read. |
| `type` | `low_stock` · `expiry` · `sale` · `purchase` · `system` | — | One kind of notification. |
| `severity` | `info` · `warning` · `critical` | — | One severity. |
| `include_dismissed` | boolean | `false` | Include the dismissed ones. **Off by default** — a dismissed notification is out of the inbox, but it is not deleted, and the record that the member was told, and dealt with it, survives. |
| `page` | integer ≥ 1 | `1` | The page number. |
| `page_size` | integer 1–100 | `25` | The rows per page. |

The filters are the **server's** filters. They narrow the query the server
runs, not the rows it has already sent, so a page of twenty-five that says
there are more behind it is telling the truth.

**Response:** `ListResponse<NotificationItem>` — `data` and `meta`.

| Field | Type | What it is |
|---|---|---|
| `id` | uuid | The notification's id. |
| `notification_type` | enum | `low_stock` · `expiry` · `sale` · `purchase` · `system`. |
| `severity` | enum | `info` · `warning` · `critical`. |
| `title` | string | **A catalogue key, not a display string.** |
| `message_key` | string | **A catalogue key, not a display string.** |
| `message_params` | object | The parameters for the message key. |
| `reference_type` | string · null | What the notification is about — `medicine`, `batch`, `purchase_order`, `prescription`. |
| `reference_id` | uuid · null | The row it is about. |
| `entity_type` | string · null | The entity it names. |
| `entity_id` | uuid · null | The named entity. |
| `is_dismissible` | boolean | Whether the member may dismiss this notification. |
| `expires_at` | timestamp · null | When the notification stops applying. |
| `created_at` | timestamp | When it was raised. |
| `delivered_at` | timestamp | When it was delivered. |
| `read_at` | timestamp · null | When it was read. **Null means unread.** |
| `dismissed_at` | timestamp · null | When it was dismissed. |
| `is_read` | boolean | Whether the member has read it. |
| `is_dismissed` | boolean | Whether the member has dismissed it. |

**The content is a catalogue key, not a display string.** `title` and
`message_key` name entries in the frontend's message catalogue, and
`message_params` carries their parameters. The server never sends an
English sentence for the screen to print (§1.3), and the frontend never
invents a title for a notification whose key it does not hold (F-111). The
keys the generator writes today are `notifications.lowStock.title` /
`.message`, `notifications.expiry.title` / `.message`,
`notifications.pendingPrescriptions.title` / `.message` and
`notifications.pendingPurchaseOrders.title` / `.message`.

**Every field is explicitly named.** The dedupe key and the internal
identifiers are deliberately absent: the dedupe key is an implementation
detail of the generator rather than a fact about the alert.

### 11.2a `GET /api/v1/notifications/unread-count`

**Permission:** `notifications.view`

The number of the caller's unread notifications, as `{"unread_count": 12}`.

**Dismissed ones do not count.** A notification the member has dismissed is
one they have dealt with; counting it as unread would keep the bell badge
lit for something they have already answered.

### 11.3 `POST /api/v1/notifications/{id}/read` · `POST /api/v1/notifications/{id}/dismiss`

**Permission:** `notifications.view` · **CSRF required**

Sets `read_at` / `dismissed_at` on the caller's own recipient row.

**A notification addressed to somebody else is not found.** The write is
bounded by the caller's own id, so a member who names a notification they
were not addressed gets `404 notification.not_found` — the same answer as
one that does not exist, because there is no fact to reveal.

**Reading it twice is not an error.** The second call finds `read_at`
already set and leaves it — the timestamp of the first reading is the
fact, and overwriting it would lose it.

**Dismissing also reads it.** A member who has dismissed a notification
has dealt with it, and leaving `read_at` null would leave the bell badge
lit for something they have answered.

**Response:** `{"status": "read"}` or `{"status": "dismissed"}`.

### 11.4 `GET /api/v1/notifications/preferences` · `PATCH /api/v1/notifications/preferences`

**Permission:** authenticated · **CSRF required on the `PATCH`**

Reads and writes `staff_members.notification_preferences`.

**No permission beyond a session.** Every member has preferences — the
column is `NOT NULL` with a `{}` default — so reading and writing your
own preferences is not an administrative act and is not gated on
`notifications.view`. A member who cannot see the notifications list can
still turn off the alerts they do not want.

**The endpoint takes no member id**, so there is nothing for a caller to
aim the write at somebody else's row: the row written is the one the
session belongs to, always.

**The closed set.** The keys are `low_stock`, `expiry`, `sale`, `purchase`
and `system` — one per notification type. Every key in the set is present
in the answer, whatever the column happens to hold, so the screen's
toggles always have a value to show.

**The `GET` answers with `{"preferences": { … }}`** — not the `DataResponse`
wrapper.

**The `PATCH` body is `{"preferences": { … }}`**, and it is a **merge, not
a replacement**: the keys it omits keep their stored value, so a client
that sends one toggle does not silently clear the rest.

**An unknown key is refused** with `422 validation.failed`, rather than
being stored and never read. A setting that is stored and never read is a
setting that silently does nothing. A value that is not a boolean is
refused the same way.

**Absent means on.** A key the column does not hold is an alert the member
has never been asked about, and the generator treats it as *wanting* the
alert — so a member who has never opened the settings screen still
receives them.

---

## 12. Settings

| Method | Path | Permission | Built |
|---|---|---|---|
| `GET`/`PUT` | `/api/v1/settings/business` | `settings.general_settings` | **yes** |
| `GET` | `/api/v1/payment-methods` | `sales.access` | **yes** |
| `PATCH` | `/api/v1/payment-methods/{id}` | `settings.payment_settings` | **yes** (§12.6) |
| `GET`/`PATCH` | `/api/v1/settings/pharmacy` | `settings.general_settings` | **yes** |
| `GET`/`POST` | `/api/v1/tax-rules` | `settings.general_settings` | **yes** |
| `GET`/`PATCH`/`DELETE` | `/api/v1/tax-rules/{id}` | `settings.general_settings` | **yes** |
| `GET`/`POST` | `/api/v1/settings/bank-accounts` | `settings.payment_settings` | **yes** (§12.4) |
| `GET`/`PATCH`/`DELETE` | `/api/v1/settings/bank-accounts/{id}` | `settings.payment_settings` | **yes** (§12.4) |
| `GET`/`PUT` | `/api/v1/settings/appearance` | `settings.general_settings` | **yes** (§12.5) |
| `GET`/`PATCH` | `/api/v1/settings/invoice` | `settings.invoice_settings` | no |
| `GET` | `/api/v1/settings/security` | `settings.general_settings` | **yes** (`GET` only) |
| `GET`/`PATCH` | `/api/v1/notifications/preferences` | `notifications.view` | **yes** (§11.4) |

`pharmacy_profile.nid_number` is **never** exposed in a response. `tax_rules`
carries `rate` as a ratio with `CHECK (rate >= 0 AND rate <= 1)`.

> **One row is marked "no", and it is not a gap.**
>
> **`settings/invoice` (§12)** — not a separate row. The invoice format is
> changed through the business settings rather than through a screen of its
> own. The **invoice settings screen** in the frontend (`/settings/invoice`)
> is a view onto the business settings row, not a second row of its own.
>
> **`settings/notifications` (§12)** — **built**, as
> `GET`/`PATCH /api/v1/notifications/preferences` (§11.4). The preferences
> are the `staff_members.notification_preferences` **JSONB column**, and
> the route reads and writes that column for the member the session
> belongs to. It lives under `/notifications/preferences` rather than
> under `/settings` because the thing being set is **the caller's own
> alerts**, not a row of the shop's configuration: the endpoint takes no
> member id, so it cannot write anybody else's preferences.

> **The business settings — the row the receipt, the till and the printer
> read — are built**, and they are §12.1 below.
>
> **The tender switch is built**, and it is §12.6 below. A tender is
> **switched off, never deleted** — a tender used on a posted sale is
> paper, and the sale's receipt names it.
>
> **One row is served for reading only, and deliberately.**
> `GET /api/v1/settings/security` reports the policy the server
> **enforces**, and there is no `PATCH` for it — the policy lives in the
> server's configuration and in the code that applies it, so a setting
> that does not change the enforcement would be a lie about the shop's
> rules. §12.3 has the full contract.

### 12.1 `GET /api/v1/settings/business` · `PUT /api/v1/settings/business`

**Permission:** `settings.general_settings` (both)

**One row, read by everything.** The invoice prefix, the rounding rule,
the currency and the receipt footer all live here, and every part of the
system reads them from this one place. A second copy of the tax rate or
the currency in some other table is a second copy that will disagree.

The response is the **whole row**, every field named — the shop's name,
the address, the phone, the invoice prefix and format, the rounding
rule, the currency, the receipt footer and terms, and the timezone the
business date is worked out in.

**The receipt's paper and its contents are part of the same row.** Six
fields decide what the paper looks like, and the server sends them with
the receipt payload (§5.3a) so the client is never deciding:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `paper_size` | `thermal-80` \| `thermal-58` \| `a4` \| `letter` | `thermal-80` | The paper the receipt prints on |
| `receipt_show_logo` | boolean | `false` | Print the shop's logo |
| `receipt_show_tax_breakdown` | boolean | `true` | Print the tax lines |
| `receipt_show_discount_lines` | boolean | `true` | Print the discount lines |
| `receipt_show_signature` | boolean | `false` | Print the pharmacist's signature |
| `receipt_auto_print` | boolean | `false` | Print the receipt by itself when a sale is posted |

`paper_size` is constrained by a **database `CHECK`**, so a bad value
cannot be written by a migration, a console, or a hand-edited row — a
receipt with an unknown paper size has no layout to fall back on.

**Money is a string.** `rounding_amount` and `default_credit_limit` are
sent as `"0.00"` and `"0.00"`, not as JSON numbers. A `Decimal` that
becomes a JSON number becomes a float on the way to the client, and a
float cannot hold every amount of money exactly.

**A field that is omitted is left alone.** The whole row is rewritten on
a `PUT`, so a partial update that sent `null` for everything would wipe
the shop's name and its receipt footer. The `PUT` body carries only the
fields being changed, and the server applies only those.

The `PUT` is a state-changing request on a cookie-authenticated
session, so it requires the **double-submit CSRF token** in the
`X-CSRF-Token` header, like every other write.

---

### 12.2 `GET`/`POST /api/v1/tax-rules` · `GET`/`PATCH`/`DELETE /api/v1/tax-rules/{id}`

**Permission:** `settings.general_settings` (all five)

The tax configuration is the **owner's** decision — it changes every
receipt in the shop — so both the read and the write need
`settings.general_settings`. Every write additionally needs the CSRF
token.

**The rate is a ratio, and it is a string.** `rate` is sent as
`"0.1500"` — **15%** — at the column's own scale (`NUMERIC(7,4)`). It
is a string because a JSON number becomes a float on the way to the
client, and a float cannot hold every rate exactly. A rate of `15` is
**refused** with `422 validation.failed`: it reads as 15% but would be
stored as 1500%, and that is the single most likely way to get a tax
figure wrong.

**`tax_type` is a closed set** — `sales`, `exempt` or `purchase` — the
same three the table's `CHECK` allows. An unknown type is refused at the
edge rather than written and discovered by the next sale.

**The rate stays provisional.** DEC-7 leaves the rate pending the pilot
pharmacy, so nothing here invents one: **an empty table is a valid
answer**, and it resolves every sale to zero tax. The frontend's
`/settings/tax` screen says so in one sentence rather than showing a
rate the server never chose.

#### The four rules the endpoints enforce

| Rule | What happens |
|---|---|
| **The code is unique among the _active_ rules** | A second active rule with the same code is `409 tax_rule.code_taken`. A **deactivated** rule **releases** its code — the table's unique index is partial, over `code` **where `is_active`** — so the shop may retire `VAT-15` and use the code again |
| **Exactly one default per `tax_type`** | Setting a new default **demotes** the old one in the same transaction, so the pricing service's resolution can never find two defaults or none |
| **A rule is deactivated, never deleted** | A rule a sale points at is refused with `409 tax_rule.in_use` and is **deactivated** instead: `sale_items.tax_rule_id` points at it and the receipt must keep its reference. See DEC-35 |
| **The code is immutable** | A rule's code is not editable. A rule with the wrong code is retired and a new one created, so the history under that code stays readable |

**The default cannot be retired.** `is_default` is exactly one rule per
`tax_type` at a time, and the pricing service depends on it. Retiring
the default is refused with `409 tax_rule.is_default`, and the operator
moves the default first — which demotes the old one in the same
transaction.

**An omitted field is left alone.** The `PATCH` body carries only the
fields being changed, and the server applies only those. A `PATCH` that
sent `null` for everything would zero the shop's tax rate because
somebody corrected a rule's name.

**The list is the shop's own rules, the default first.** The default
leads because it is the rule the server applies, and a list that buries
it under the alphabetically-first code makes the operator hunt for the
one that matters. `is_active`, `tax_type` and `code` narrow the list.

The `DELETE` is served, and it is the **only** way a rule leaves the
table. A rule that has never been used on a sale may be deleted
outright; one that has been used may not.

**Error codes**

| Code | Status | Meaning |
|---|---|---|
| `tax_rule.not_found` | 404 | No such rule |
| `tax_rule.code_taken` | 409 | An active rule already holds that code |
| `tax_rule.in_use` | 409 | The rule has been used on a sale — deactivate it instead |
| `tax_rule.is_default` | 409 | The rule is the default — move the default first |

---

### 12.3 `GET`/`PATCH /api/v1/settings/pharmacy` · `GET /api/v1/settings/security`

**Permission:** `settings.general_settings` (all three). The `PATCH`
additionally needs the **double-submit CSRF token** in the `X-CSRF-Token`
header, like every other write.

#### The two identity rows

There are genuinely **two** identity rows in the schema, and neither reads
the other.

| Row | Carries | Served by |
|---|---|---|
| `business_settings` | The shop's **trading** name, the receipt's paper and its six print toggles, the invoice prefix, the rounding rule, the currency, the footer and terms | `GET`/`PUT /api/v1/settings/business` (§12.1) |
| `pharmacy_profile` | The pharmacy's **registered** identity — the licence, the logo, the owner's name and signature, the postal address | `GET`/`PATCH /api/v1/settings/pharmacy` |

The receipt prints **both**: `receipt_service.py` reads
`business_settings` for the invoice number and the currency, and
`pharmacy_profile` for the name, the address, the phone, the licence and
the logo. The old frontend screen wrote to the wrong row — it typed a
licence number into a screen whose save button did nothing, and pointed
at `/settings/business` as the row that could be edited. Now each row has
its own endpoint and its own screen.

#### `GET /api/v1/settings/pharmacy`

The **whole row**, every field named, in a `DataResponse` envelope. The
response is the pharmacy's own row and nothing else — the table has
exactly one row, seeded by migration `0001_initial_schema.py`.

**`nid_number` is never in the answer.** The data dictionary excludes the
owner's national ID from every response schema, and it is excluded here
twice over: the response schema does not declare it, and the service
builds the payload **field by field**, so it has to be *named* to appear.
A `PATCH` that sends `nid_number` is **refused** with
`422 validation.failed` — see below.

**An omitted field is left alone.** The `PATCH` body carries only the
fields being changed, and the server applies only those. A `PATCH` that
sent `null` for everything would wipe the name printed on every receipt
because somebody corrected a phone number.

**An empty string clears an optional field.** A browser sends `""` for a
field the operator emptied, not `null`, so `""` is stored as `NULL` for
the optional text fields. `pharmacy_name` is **not** nullable and cannot
be emptied; an empty name is a `422`.

**`country_code` is normalised to upper case.** It is two letters, and
`bd` and `BD` are the same country — the stored value is upper case so a
receipt never prints `bd`.

**An unknown field is refused.** The update schema is
`extra="forbid"`, so a field the server does not have — a **typo** like
`licence_number` for `license_number`, or the PII field `nid_number` — is
a `422 validation.failed` at the edge rather than being silently dropped.
Pydantic ignores unknown fields by default, and a silently-dropped field
is the worst outcome available: the caller is told the change was applied
and it was not.

**The write is audited.** The `PATCH` records an audit row with the
action `pharmacy_profile.updated` and the fields that **actually moved**
— not the whole row, because this row is a receipt's header and an audit
row carrying the whole profile on every change would bury the one thing
an audit row is for.

#### `GET /api/v1/settings/security`

**This endpoint is read-only, and that is the point.** There is no
`PATCH`, deliberately: the policy is enforced in the server's code and
configuration, so a setting that does not change the enforcement is a lie
about the shop's rules.

The nine figures are the **server's own**, read from the same
`security_settings` the password validator, the rate limiter and the
session service enforce with:

| Field | Enforced by |
|---|---|
| `password_min_length` | `passwords.validate_password_strength` |
| `password_require_uppercase` | `passwords.validate_password_strength` |
| `password_require_digit` | `passwords.validate_password_strength` |
| `password_require_special` | `passwords.validate_password_strength` |
| `password_reset_ttl_minutes` | the password-reset service |
| `login_max_attempts` | `rate_limit_service.is_locked_out` |
| `login_lockout_minutes` | `rate_limit_service.is_locked_out` |
| `session_idle_timeout_minutes` | `session_service.resolve_session` |
| `session_absolute_timeout_minutes` | `session_service.resolve_session` |

**The endpoint cannot report a policy the server does not apply.** A test
compares the reported figures against the constants themselves, and a
second test feeds the reported minimum length to
`validate_password_strength` and checks that one character shorter is
refused and the minimum itself is not — so the number on the screen is
the number the validator uses, not a copy of it that can drift.

**The password change on the same screen is a separate, real endpoint.**
`POST /api/v1/auth/password/change` (§2) records the security event and
the audit row. The screen keeps it; only the policy **read** was missing.

---

### 12.4 `GET`/`POST /api/v1/settings/bank-accounts` · `GET`/`PATCH`/`DELETE /api/v1/settings/bank-accounts/{id}`

**Permission:** `settings.payment_settings` (all five) · **CSRF required
on every write**

The shop's own banking details — the account customers pay into, and the
account printed on an invoice. The table is `bank_accounts`, created by
migration `0018_bank_and_appearance.py`.

**The bank details are the owner's own row**, so they are gated on
`settings.payment_settings` — the same right that governs the shop's
payment configuration. The till does not need them; the owner's invoice
does.

#### The four rules the endpoints enforce

| Rule | What happens |
|---|---|
| **One default at a time** | Setting a new default **demotes the old one in the same transaction**, so the account an invoice prints is never ambiguous. The table's partial unique index (`uq_bank_accounts_one_default`, over `is_default` **where `is_default AND is_active AND deleted_at IS NULL`**) makes the same promise in the database |
| **A delete is a soft delete** | The row survives with `deleted_at` set. The bank details appear on an invoice, and an invoice is paper that has **already been handed to a customer** — a hard delete would leave that paper pointing at an account that no longer exists, and the shop would be unable to answer "which account did we print on that invoice?". See DEC-39 |
| **A retired account releases the default** | A deleted or deactivated account cannot stay the default — the shop's printed default must be an account it can actually print. The service and the partial index keep the two in step |
| **The account number is a string** | `account_number` is `VARCHAR(64)`, because a bank account number may carry leading zeros, and a leading zero dropped by an integer round-trip is an account that no longer exists |

**Nothing is invented.** The table starts empty and the service never
seeds a row. The shop's banking details are the owner's to type in, and a
seeded account number would put a stranger's bank details on a pharmacy's
invoice.

**An empty list is a valid answer.** It means the shop has not typed in
its banking details, and the endpoint does not invent one.

**A retired account is never listed; an inactive one is listed only on
request.** `GET /settings/bank-accounts` returns the **live** accounts,
the default first. `?include_inactive=true` adds the accounts that are
still the shop's but that they do not take payments into. A **retired**
account is in neither list — it survives for the paper that references
it, and it is not one of the shop's accounts any more.

**An omitted field is left alone.** The `PATCH` body carries only the
fields being changed, and the server applies only those. A `PATCH` that
sent `null` for everything would wipe the account number because somebody
corrected the branch.

**An empty string clears an optional field.** A browser sends `""` for a
field the operator emptied, not `null`, so `""` is stored as `NULL` for
`routing_number` and `branch`. `bank_name`, `account_name` and
`account_number` are **not** nullable and cannot be emptied — an empty
required field is a `422 validation.failed` at the edge rather than a
`NOT NULL` violation with a generic message.

**An unknown field is refused**, not ignored: the schemas are
`extra="forbid"`, so a typo is a `422` rather than a silent drop.

**The account number is in the answer, and out of the audit row.** The
owner typed it in and needs to read it back to check it against the
bank's own paper, so it is carried **whole**. It is redacted from the
**logs** — `REDACTED_KEYS` in `app/core/logging.py` carries
`account_number` and `routing_number` — and it is **not** in the audit
row at all: the audit trail is read back by whoever investigates a
transaction and is retained for years, and the shop's bank account number
does not belong in it. The `POST` and the `DELETE` name the bank and the
account's holder instead; the `PATCH` names the fields that **moved**,
and the number is excluded from those even when the number is one of the
fields that moved.

**The write is audited.** The `POST`, the `PATCH` and the `DELETE` record
audit rows with the actions `bank_account.created`,
`bank_account.updated` and `bank_account.deleted`. The `PATCH` carries
**only the fields that actually moved**, not the whole row.

**Error codes**

| Code | Status | Meaning |
|---|---|---|
| `bank_account.not_found` | 404 | No such account, or it has been retired |
| `bank_account.inactive` | 409 | An account that is not in use cannot be the default — put it back in use first |

---

### 12.5 `GET`/`PUT /api/v1/settings/appearance`

**Permission:** `settings.general_settings` (both) · **CSRF required on
the `PUT`**

The shop's colour palette, held in the one-row table `appearance_settings`
as a **JSONB map** of CSS custom properties to hex colours — for example
`{"--brand": "#2f6b4a"}`.

**The palette is an override, not the palette.** The design system's
colours are compiled into `frontend/src/app/globals.css` and stay there —
the build must not depend on a database to be legible. A shop whose
database is down still needs screens it can read. What the server holds
is what the shop has **changed**, and the frontend applies it as a
CSS-variable override **on top of** the compiled palette.

**A map, not a column per colour.** The token list is the design
system's, and a field per colour would mean a contract change for every
new colour the design system grows. The row is seeded by the migration
with an **empty** palette — the state every shop starts in.

**The whole map is replaced, not merged.** The `PUT` carries the complete
map the shop wants, so a token the operator has removed from the palette
is removed from the override too. A merge would leave a colour behind
that the operator believes they have taken off — and the screen would
disagree with the list beside it.

**An empty map is allowed**, and it means "use the application's own
colours": that is how an operator takes an override off entirely.

**An unknown token is refused**, not ignored. The tokens are a **closed
set** of the design system's colour custom properties, and a palette that
could set *any* custom property could set `--radius` to a number, or
`--sidebar-ring` to a non-colour, and the screen would break in a way
nothing reported. An unknown token is a `422 validation.failed`.

**A value that is not a hex colour is refused.** `#rgb` and `#rrggbb` are
accepted; anything else is a `422`, because a custom property set to
`chartreuse` renders nothing at all and the screen falls back to whatever
the browser decides — a broken screen that looks like it worked.

**The row is not created.** The migration seeds it. A missing row is a
corrupted installation, and the service fails loudly rather than painting
a pharmacy's screens with a palette nobody chose.

**The write is audited**, with the action `appearance.updated` and the
sorted list of the palette's tokens — the colours themselves are not in
the audit row, for the same reason the bank account number is not.

---

### 12.6 `PATCH /api/v1/payment-methods/{id}`

**Permission:** `settings.payment_settings` · **CSRF required**

Turns one of the shop's tenders on or off.

**The read and the write are different rights, deliberately.** `GET
/payment-methods` is `sales.access`, because the till must know which
tenders it accepts. **Changing** the shop's tender configuration is the
owner's decision, and it is `settings.payment_settings` — the same right
that governs the bank accounts. A cashier passes the first and fails the
second.

**The body is `{"is_active": true | false}`.** Nothing else may be sent:
the route's schema is `extra="forbid"`, so a client that tried to rename a
tender or change its code is refused at the edge.

**A tender is switched off, never deleted.** A tender used on a posted
sale is **paper**: `sale_payments.payment_method_id` points at it and the
receipt names it. Deleting it would leave that paper pointing at a tender
that no longer exists. There is no delete route for a tender, and the
only way a tender leaves the till is `is_active = false`.

**The last tender cannot be switched off.** It is refused with
`409 payment_method.last_tender`, because a till that accepts nothing
cannot take money, and the operator switches another tender on first.
This is a guard on the shop locking itself out of its own till.

**The switch is read back from the server.** The response is the tender
with its new flag, and the frontend re-reads the list rather than
flipping the row in local state — a switch that shows a change the server
refused would be a lie about the till's configuration.

**Error codes**

| Code | Status | Meaning |
|---|---|---|
| `payment_method.not_found` | 404 | No such tender |
| `payment_method.in_use` | 409 | The tender has been used on a posted sale — switch it off instead of deleting it |
| `payment_method.last_tender` | 409 | This is the shop's last active tender — switch another one on first |

---

## 13. Devices and sync

### 13.1 `POST /api/v1/devices`

**Permission:** `devices.approve`

Registers a terminal. The client sends a device credential; the server stores
**only its hash** in `device_key_hash`. The device is created with `status =
'pending'` and `is_offline_enabled = false` — **registration alone does not
make a device offline-eligible**.

```json
{
  "device_name": "Till 01 — Front Counter",
  "device_type": "pos",
  "serial_number": null
}
```

**Response `201`** returns the one-time device credential. It is shown once
and never retrievable again.

### 13.2 `GET /api/v1/devices` · `GET /api/v1/devices/{id}`

**Permission:** `devices.approve` / `devices.view`

Never returns `device_key_hash`.

### 13.3 `POST /api/v1/devices/{id}/approve`

**Permission:** `devices.approve`

Sets `status = 'active'`, `approved_by`, `approved_at`. `is_offline_enabled`
is set here — **owner or administrator approval is required before a device
may operate offline**.

### 13.4 `POST /api/v1/devices/{id}/revoke`

**Permission:** `devices.revoke`

Sets `status = 'revoked'`, `revoked_at`, `revoked_by`, `revocation_reason`.
The device is **denied sync immediately** and instructed to purge its local
cache. Revocation is audited.

### 13.5 `POST /api/v1/sync/push`

**Permission:** authenticated, on a **registered, active** device ·
**`Idempotency-Key` required** · **Response `202`**

**Request**

```json
{
  "operations": [
    {
      "operation_id": "uuid",
      "operation_type": "sale.create",
      "schema_version": 1,
      "client_created_at": "2026-12-05T09:15:00Z",
      "idempotency_key": "uuid",
      "payload_hash": "sha256:…",
      "payload": { "local_sale_id": "uuid", "items": [], "payments": [] }
    }
  ]
}
```

The batch is sent **in creation order**. Each operation is processed in **its
own transaction** — one failure does not block the batch.

**Response `202`**

```json
{
  "data": {
    "results": [
      {
        "operation_id": "uuid",
        "result_status": "accepted",
        "server_reference": { "sale_id": "…", "sale_number": "PH2601-0001" }
      },
      {
        "operation_id": "uuid",
        "result_status": "already_processed",
        "server_reference": { "sale_id": "…", "sale_number": "PH2601-0001" }
      },
      {
        "operation_id": "uuid",
        "result_status": "conflict",
        "error_code": "sync.payload_hash_mismatch",
        "error_params": { "expected": "sha256:…", "received": "sha256:…" }
      },
      {
        "operation_id": "uuid",
        "result_status": "rejected",
        "error_code": "stock.insufficient",
        "error_params": { "requested": "10", "available": "4" }
      }
    ],
    "accepted": 1, "already_processed": 1, "rejected": 1, "conflict": 1
  }
}
```

`result_status` ∈ `accepted` \| `already_processed` \| `rejected` \|
`conflict`.

- A **duplicate** returns `already_processed` with the **previous result** —
  never a reprocessing.
- An operation whose `payload_hash` differs from the stored one is a
  **conflict**, never auto-resolved.
- A revoked or unknown device is rejected at the door with `device.revoked`.

### 13.6 `GET /api/v1/sync/pull`

**Permission:** authenticated, on a registered active device

**Query:** `cursor` (a composite cursor), `resource_type` (optional filter).

Returns the changes **since the client's cursor**, per resource type —
`medicines`, `batches`, `stock`, `customers`, `settings`, `permissions`. The
response carries a `next_cursor` and the client records it **only after a
successful apply**.

Pull is **scoped by the caller's permissions** — a cashier's device never
pulls clinical notes it may not read. `device_data_scopes.include_phi`
defaults to `false` and is the enforcement point.

### 13.7 `GET /api/v1/sync/status`

**Permission:** `sync.pull` on a registered device

The permission is the same right as a pull. A staff member who may not sync
must not be able to ask what the sync was doing.

```json
{
  "data": {
    "device_id": "…",
    "status": "active",
    "is_offline_enabled": true,
    "last_sync_at": "2026-12-05T09:10:00Z",
    "pending_operations": 3,
    "failed_operations": 1,
    "conflicted_operations": 0,
    "cursors": [
      { "resource_type": "medicines", "last_version": 482, "last_pulled_at": "2026-12-05T09:10:00Z" }
    ]
  }
}
```

### 13.8 `GET /api/v1/sync/conflicts`

**Permission:** `sync.view_conflicts` · **Response `200`**

The rejected and conflicted operations — the ones that need a **human**
decision. A conflict is **never auto-resolved**, so it stays here until
somebody acts on it.

**Query:** `device_id` (optional) — narrows the list to one terminal.

```json
{
  "data": [
    {
      "id": "uuid",
      "device_id": "uuid",
      "operation_id": "uuid",
      "operation_type": "sale.create",
      "result_status": "conflict",
      "error_code": "sync.payload_hash_mismatch",
      "error_params": { "expected": "sha256:…", "received": "sha256:…" },
      "client_created_at": "2026-12-05T09:15:00Z",
      "processed_at": "2026-12-05T09:15:02Z"
    }
  ]
}
```

**Why reading and resolving are two permissions.** `sync.view_conflicts` is a
supervisor's right; `sync.resolve_conflicts` is a stricter one, because
resolving may **discard** an operation the server has already seen. A
read-only reviewer must not be able to throw one away.

---

## 14. Audit and health

### 14.1 `GET /api/v1/audit-logs`

**Permission:** `audit_logs.view`

**Query:** `actor_id`, `action`, `entity_type`, `entity_id`, `from` / `to`.

The audit trail is **append-only**. A row records `actor_id`, `actor_role`,
`action`, `entity_type`, `entity_id`, `before_data`, `after_data`, `reason`,
`ip_address`, `device_id`, `correlation_id`, `occurred_at`, and the two
hash-chain columns `prev_hash` and `row_hash`.

### 14.1.1 `GET /api/v1/audit-logs/verify`

**Permission:** `audit_logs.verify`

**Query:** `limit` (optional, 1–100000).

Verifies the audit trail's **hash chain** and reports its health. The chain
is what makes the trail tamper-*evident*: the append-only trigger stops an
`UPDATE` and a `DELETE`, but it cannot stop a `TRUNCATE`, a `DROP TRIGGER`
by a superuser, or a row written with a false story.

Each row carries the SHA-256 of its own contents together with the previous
row's hash. The verifier recomputes that hash for every row and compares it
with what the database recorded.

```json
{
  "intact": true,
  "rows_checked": 412,
  "break_count": 0,
  "first_break": null,
  "breaks": [],
  "chain_head": "9ddffec148854a1fbc74e6622399ba9c…",
  "chain_row_count": 412
}
```

When the chain is broken, `first_break` names the row and says why:

| `reason` | What it means |
|---|---|
| `chain_discontinuity` | A row was **removed** — the row's `prev_hash` does not match the previous row's `row_hash` |
| `row_hash_mismatch` | A row was **edited** — the stored hash does not match the row's contents |
| `chain_head_mismatch` | The recorded chain head does not match the last row |
| `unverifiable_payload` | The row's free text makes its payload ambiguous to hash |

The break list is **capped at 100 entries**; `break_count` is the exact
number. A wholesale tamper breaks every row, and returning all of them
would be a denial of service in its own right.

### 14.1.2 `POST /api/v1/audit-logs/verify/rebuild`

**Permission:** `audit_logs.verify` · **CSRF required**

**Body:**

```json
{ "reason": "Investigated the break; it was the 2026-12-02 restore drill." }
```

`reason` is **required** and must be at least 8 characters. The rebuild
recomputes the chain over the rows as they stand, so that the chain
describes the trail that is actually there.

It is not a repair that hides anything: the rebuild is itself audited, as
an `audit.chain_rebuilt` event with the operator's reason attached. An
operator who rebuilds a chain without saying why cannot.

The response is the same shape as the verify response.

### 14.2 `GET /api/v1/health` · `GET /api/v1/readiness`

**Permission:** none

`/health` returns `200` if the process is up. `/readiness` checks the
database connection and returns `503` with a body that names the failing
dependency, but **no credentials and no connection string**.

`/readiness` also returns `503` when the **schema does not match the
running code** — the body names `schema` as the failing dependency. The
application checks this at startup and refuses to serve on a mismatch;
the readiness probe is how the orchestrator finds out.

**Neither endpoint carries the version.** A version number tells an
attacker which advisories apply to this installation, and these two
need no session, so anything on them is public. The version is on
§14.3, which is behind a permission.

### 14.3 `GET /api/v1/system/version`

**Permission:** `settings.general_settings`

What this installation is running. The **application** version and the
**schema** version are two different numbers, and the operator needs
both: the first to know which release they are on, the second to know
whether the database matches it.

```json
{
  "data": {
    "app_version": "1.0.0",
    "schema_version": "0013_seed_view_permissions",
    "expected_schema_version": "0013_seed_view_permissions",
    "schema_matches": true,
    "detail": "Schema 0013_seed_view_permissions matches this build."
  }
}
```

The comparison is made against the **live** database, not against the
value found at startup — the operator is asking the question precisely
when something is wrong, and the answer has to be current.

The response is `503` when `schema_matches` is `false`, and the
`detail` sentence names **which way round** they are wrong:

- *"The database is at schema X, but this build expects Y. Run the
  migrations before starting the application."* — the database is
  behind.
- *"The database is ahead of the application. Roll the application back
  to the version that matches the database, or restore a backup."* —
  the database is ahead.

The two are opposite instructions, and an operator given the wrong one
does the wrong thing to a pharmacy's records.

The body carries the two versions and the comparison. It does **not**
carry the connection string, the credential, or any dependency detail.

---

## 15. Offline client contract

The client stores an operation in IndexedDB **before** any network attempt.
This is the shape the server expects.

```json
{
  "operation_id": "uuid",
  "device_id": "uuid",
  "operation_type": "sale.create",
  "schema_version": 1,
  "client_created_at": "2026-12-05T09:15:00Z",
  "idempotency_key": "uuid",
  "payload_hash": "sha256:…",
  "payload": {
    "local_sale_id": "uuid",
    "customer_id": null,
    "location_id": "uuid",
    "items": [
      { "medicine_id": "uuid", "batch_id": "uuid", "quantity": "10",
        "unit_id": "uuid", "discount_percent": "0.0000" }
    ],
    "payments": [
      { "payment_method_id": "uuid", "amount": "125.00" }
    ]
  },
  "status": "pending"
}
```

| Rule | Where it is enforced |
|---|---|
| `operation_id` is generated **before** the first network request | Client |
| `payload` is **immutable** after creation | Client; the server detects a violation through `payload_hash` |
| `idempotency_key` is reused on **every** retry | Client; the server stores it `UNIQUE` |
| The operation record is written **before** any network attempt | Client (`pending_operations` store) |
| The server is the **deduplication point** | Server (`sync_operations.operation_id` unique) |
| An operation is **never** marked synced until the server confirms it | Client (`status` moves to `synced` only on `accepted` / `already_processed`) |

### 15.1 Provisional receipts

| State | The reference |
|---|---|
| Before sync | `local_sale_id` — the client's local reference |
| After sync | `sale_number` — the server's final invoice number |
| Both retained | The client keeps both, so the trail from provisional to final is auditable |

The offline receipt is marked *"Pending sync — provisional receipt"*. **No
offline path produces something that looks like a final invoice.**

---

## 16. Cross-cutting rules

| Rule | Applies to |
|---|---|
| **The server is the sole authority** on price, discount, tax and totals | Every pricing endpoint. Client-sent values are ignored and recomputed, never compared |
| **Exactly-once** | Every mutation. `UNIQUE` idempotency keys, `UNIQUE (local_sale_id)`, `sync_operations` returns the previous result on a duplicate |
| **Immutable intent** | Every transaction line carries its snapshots — `unit_price`, `unit_cost_snapshot`, `tax_rate_snapshot`, `discount_percent`, and the medicine, batch and expiry names |
| **No silent loss** | A failed sync operation stays visible in `sync_operations`. A conflict is routed to a manager and never auto-resolved |
| **Negative stock is impossible** | Every stock write. `CHECK (quantity_on_hand >= 0)` on `stock_levels` |
| **Every sale line names a batch** | `sale_items.batch_id` is `NOT NULL` |
| **Money is never edited** | Posted `sales`, `sale_payments`, `stock_movements`, `customer_transactions` and `audit_logs`. Corrections are reversals or new transactions |
| **Codes, not prose** | Every status field is a stable lowercase code. The frontend maps code → message-catalogue key |
| **Pagination on every list** | Every `GET` collection endpoint |
| **Permissions on every protected route** | Every endpoint except `/health`, `/readiness`, `/auth/login`, `/auth/password/forgot`, `/auth/password/reset` and the 2FA enrol/verify pair |
| **CORS is an explicit allowlist** | Never `*` |

---

## 17. What this contract does not settle

| Item | Why | Where it is decided |
|---|---|---|
| The exact tax rate | DEC-7's rate is provisional pending the pilot pharmacy. The **treatment** is settled: tax resolves from `tax_rules` server-side, and an empty table resolves to zero tax | `docs/decisions.md` |
| The number of POS terminals | DEC-2 is provisional. It affects only the **size** of the DEC-1 allowance, not any endpoint shape | `docs/decisions.md` |
| The Manager's discount ceiling above the group cap | DEC-6 settles the **authority**; the numeric maximum is a business setting, unset until the pilot sets it | `docs/decisions.md` |
| Whether a purchase needs a second approver | **Settled in Phase 6: one approver.** `purchase_orders.approved_by` is a single column, so a two-person rule would need a workflow table the schema does not have. The revisit trigger is recorded in `docs/decisions.md` | `docs/decisions.md` (Phase 6) |
| Attachment storage | **Settled in Phase 6: the backend filesystem**, under a new `ATTACHMENT_ROOT`, in a per-prescription subdirectory, with a **generated** filename. The bytes are served only through `GET /attachments/{id}/content`, which requires `prescriptions.view` and writes an audit row on every access. `prescription_attachments.stored_path` is the seam if object storage is adopted later | `docs/decisions.md` (Phase 6) |
| The final permission catalogue | 70 keys in 15 groups after the Phase 2 corrections, the Phase 4 batch override, the Phase 5 sync permissions, the Phase 8 audit-integrity and device-revocation permissions and Wave 6's `notifications.view` | Phase 2 (F-07) |

---

## 19. The gap register — and its closures

This section exists because the frontend is wired against the API, and a
page that calls an endpoint the server does not serve has only two honest
outcomes: **say the endpoint is missing**, or **lie**. This project does
the first, and it closed the gaps rather than describing them.

**201 endpoints are live. Every area that was specified but not built is
now built.** The table below records **what each area serves now** and
**which wave closed it**; the write-ups that follow it explain how each
one behaves. The section survives: a future gap needs somewhere to be
recorded, and this table is where a new row goes.

| Area | Now served by | Endpoints | Closed in |
|---|---|---|---|
| `stock_status=low` filter | `stock_status_service` — one definition, read by the filter and by the dashboard | `GET /medicines`, `GET /stock` | Wave 1 |
| Tax rules | `/api/v1/tax-rules` | 5 | Wave 2 |
| Pharmacy profile | `/api/v1/settings/pharmacy` | 2 | Wave 3 |
| Security policy (read) | `/api/v1/settings/security` | 1 | Wave 3 |
| Stock adjustments | `/api/v1/stock-adjustments` | 3 | Wave 4 |
| Stock transfers | `/api/v1/stock-transfers` | 5 | Wave 4 |
| Stock counts | `/api/v1/stock-counts` | 4 | Wave 4 |
| Quotations | `/api/v1/quotations` | 8 | Wave 5 |
| Notifications | `/api/v1/notifications` | 4 | Wave 6 |
| Notification preferences | `/api/v1/notifications/preferences` | 2 | Wave 6 |
| Bank account details | `/api/v1/settings/bank-accounts` | 5 | Wave 7 |
| Appearance palette | `/api/v1/settings/appearance` | 2 | Wave 7 |
| Tender switch | `/api/v1/payment-methods/{method_id}` | 1 | Wave 7 |

> **The endpoint counts are measured, not estimated.** Each figure is
> the number of **operations** the OpenAPI document declares under that
> path — the routes and methods, not the paths. `stock-adjustments` is
> three (`GET` and `POST` on the collection, `GET` on the member), and
> `bank-accounts` is five because the member route carries `GET`, `PATCH`
> and `DELETE` beside the collection's `GET` and `POST`.

**Nothing is left in the "not built" column**, and the frontend's own
list of unbuilt endpoints is gone with it: the `UnavailablePanel` and its
`common.notAvailableInThisBuild` message were removed in Wave 8, when
the last row above was closed. A screen that says "not available in this
build" on a screen that **is** available is a lie in the opposite
direction, and the rule DEC-33 set out — *never mock a missing
endpoint* — now has nothing left to govern.

**The bank-account, appearance and tender-switch gaps were missing
endpoints, and they are now closed.** All three were specified in §12 and
served by nothing: the **bank account details** had no table, no model,
no schema, no service and no route; the **appearance palette** had a
compiled-in palette in `globals.css` and no way to read or change it;
and **changing a tender** was named in the contract but the route was
never built, so the frontend's `/settings/payment` screen showed the
shop's real tenders and offered **no switch**, because a switch that
cannot be turned off is a lie about the shop's configuration.

**What changed.** Migration `0018_bank_and_appearance.py` created two
tables — `bank_accounts` and the one-row `appearance_settings` — and the
router gained **seven** endpoints: the bank-account list, create, detail,
change and retire (§12.4); the appearance read and write (§12.5); and
the tender switch (§12.6).

**The bank accounts are the shop's own row, and nothing is invented.** The
table starts **empty** and the service never seeds a row — the shop's
banking details are the owner's to type in, and a seeded account number
would put a stranger's bank details on a pharmacy's invoice. An empty
list is a valid answer.

**A retired bank account is soft-deleted, because an invoice is paper.**
The bank details appear on an invoice, and an invoice has already been
handed to a customer. A hard delete would leave that paper pointing at an
account that no longer exists, and the shop would be unable to answer
"which account did we print on that invoice?". The row survives with
`deleted_at` set, and it stops appearing in the list (DEC-39).

**The account number is a string.** A bank account number may carry
leading zeros, and a leading zero dropped by an integer round-trip is an
account that no longer exists.

**The account number is in the answer and out of the audit row.** The
owner needs to read it back to check it against the bank's own paper, so
it is carried whole — but it is redacted from the **logs**
(`REDACTED_KEYS` carries `account_number` and `routing_number`) and it
is **not** in the audit row. The `POST` and the `DELETE` name the bank
and the account's holder instead; the `PATCH` names the fields that
**moved**, and the number is excluded from those even when the number is
one of the fields that moved. The audit trail is read back by whoever
investigates a transaction and is retained for years — the shop's bank
account number does not belong in it.

**The palette is an override, and the compiled palette stays compiled
in.** The design system's colours live in `globals.css` and do not
change: the build must not depend on a database to be legible. What the
server holds is what the shop has **changed**, and the frontend applies
it as a CSS-variable override on the document. An **empty** map is the
seeded state and means "the shop uses the application's own colours".

**A palette token outside the design system's set is refused**, and so is
a value that is not a hex colour. A palette that could set any custom
property could set `--radius` to a number, and a custom property set to
`chartreuse` renders nothing at all — a broken screen that looks like it
worked.

**A tender is switched off, never deleted.** A tender used on a posted
sale is paper: `sale_payments.payment_method_id` points at it and the
receipt names it. There is no delete route for a tender, and the last
active tender cannot be switched off either — a till that accepts nothing
cannot take money.

**The old screens' invented figures are gone, not decorated.** The
payment screen typed in "National Bank", an account number `**** 4507` and
a routing number of **`021000021`** — a real **United States** routing
number, for a bank that is not this shop's, on a screen belonging to a
pharmacy in Dhaka. The appearance screen listed five hardcoded hexes
(`#173b2a`, `#c3e06a`, `#2f6fb3`, `#b26a1b`, `#a13b34`) that the server
had never heard of, beside a primary colour of `#0f3d32` — the screen
disagreed with itself — and its colour pickers could not be read back at
all, because `ColorField` had no `onChange`.

**The theme selector was always real and still is.** It writes the same
`bunotiq-theme` key that `public/theme-init.js` reads and the top bar's
sun/moon toggle writes. Only the **palette** was a gap, and only the
palette was changed.

**The security gate was run again, and it found nothing.** The seven new
routes all declare a permission, and all four writes carry the CSRF
dependency. The gate also turned up two **High** findings that Wave 6 had
left open — `GET`/`PATCH /api/v1/notifications/preferences` were
authenticated but declared no permission. They are **self-service**
routes: every member has preferences, and the endpoint takes no member
id, so the row written is the caller's own. They now sit in
`SELF_SERVICE_ROUTES` with their reasons, and the gate reports **no
findings**.


**The notifications gap was a missing endpoint, and it is now closed.** The
permission key `notifications.manage` and the `notification_preferences`
JSONB column on `staff_members` had always existed, but there was **no
model, no table, no service, no generator and no route**, so there was
nothing for a screen to read. The frontend's `/notifications` page said so
on the screen, and its top bar bell showed **three invented notifications**
about a shop that did not exist.

**What changed.** Two tables were created by migration
`0016_notifications.py` — `notifications` and `notification_recipients` —
and the service, the scheduled generator and the router were built on top
of them. The router serves **five** endpoints: the inbox, the unread
count, mark-read, dismiss and the preferences. The frontend's
`/notifications` page and its top bar bell now read **the same endpoint**,
so the two can never disagree about what is in the inbox (F-86).

**The content is a catalogue key, never a sentence.** A notification row
stores `title` and `message_key` as **keys** into the message catalogue
and carries the values in `message_params`. The server never writes
English or Bengali into a row, so a notification can be shown in the
member's language without the server knowing what language it is in
(F-111).

**The inbox is per person, so the right to read it is per person.** The
contract already named `notifications.view`, but the catalogue held only
`notifications.manage` — which **only the Administrator had**, so a
cashier could not read their own alerts. Wave 6 added
`notifications.view` to the catalogue and seeded it for every role,
following the precedent of migration `0013`. `notifications.manage` stays
with the Administrator alone: *generating* notifications for other people
is not the same act as *receiving* them.

**The generator cannot repeat itself.** A notification carries a
`dedupe_key` under a **partial unique index**, so the scheduled job
running twice on the same day does not raise the same alert twice, and a
retry after a crash does not duplicate an alert that was already
delivered.

**The quotations gap was a missing endpoint, and it is now closed.** The
permission key `sales.manage_quotations` and the `QUO-` number-sequence
prefix had always existed — the prefix was seeded in
`0001_initial_schema.py` — and DEC-14 had always settled what a quotation
*means*. What did not exist was the **table, the model, the schema, the
service and the route**, so there was nothing for a screen to read. The
frontend's `/sales/quotations` page said so on the screen.

**What changed.** `backend/app/api/routers/quotations.py` now serves
**eight** endpoints: the list, the detail, the create, the patch and the
four lifecycle moves (`/send`, `/accept`, `/reject` and
`/convert-to-sale`). The two tables were created by migration
`0015_quotations.py`, which also installs the **restricted triggers** that
freeze a quotation's money the moment it leaves `draft`. The frontend's
`/sales/quotations` screen now lists the **server's** quotations, raises
real ones, and offers the lifecycle moves the status allows.

**The server prices the quotation, and the request cannot even try.**
The request schema has no price field, no tax-rate field and no total
field, so a client-sent price is refused at the edge (`extra="forbid"`)
rather than ignored and recomputed. The **discount** is the one figure
the client sends, and it is an *intent* the operator applies rather than a
price — it travels as a **percentage number** (`10.0000` is 10%), because a
discount is not a rate.

**A quotation reserves no stock.** It writes no `stock_movements` row and
touches no `stock_levels`. The `available_quantity` on a line is a
**display snapshot** of what the shelf held when the quote was raised — not
a reservation, and not a live figure — and the screen labels it as such so
nobody reads it as a promise that the stock is still there (DEC-14).

**The money is frozen the moment the quote is sent.** The database
refuses to change it afterwards, so a correction is a **new** quotation and
never an edit of a sent one. The refusal is `quotation.not_editable`, and
it is enforced by a trigger as well as by the service — the service is the
friendly error, the trigger is the truth.

**The conversion is one transaction.** The sale is written by
`sale_service.post_sale()` — the same code that writes every other sale —
so the sale, its lines, its tenders, its stock movements and its stock
levels are written exactly as an ordinary till sale is. A failure part-way
through leaves **zero** rows behind: no sale, no stock movement, and the
quotation still `accepted`. The sale is a **new** document; the quotation
is marked `converted` and `converted_sale_id` names the sale.

**The conversion needs the right to raise a sale.** Turning a quote into a
sale is raising a sale, so it is gated on `sales.create` rather than
`sales.manage_quotations`. A staff member who may work a quotation but
may not ring one up can read the quote and cannot convert it — and the
test proves both halves.

**The three stock documents were a missing endpoint, and it is now closed.**
The tables, the models, the schemas, the services and the routes all
existed only as a **specification** — §4.3–§4.7 above used to say "not
built", and the stock screens said the endpoint was missing. Wave 4 built
them.

**What changed.** `backend/app/api/routers/stock_documents.py` now serves
**twelve** endpoints: three lists, three details, three creates
(`POST /stock-adjustments`, `POST /stock-transfers` and
`POST /stock-counts`), the **two transfer phases** (`/dispatch` and
`/receive`) and the **count posting** (`/post`). The six tables were created
by migration `0014_stock_write_documents.py`, which also seeds the `CNT-`
count-number sequence and installs the append-only triggers. The frontend's
`/inventory/adjustments`, `/inventory/transfers` and `/inventory/counts`
screens now list the **server's** documents and post real ones.

**One transaction per document.** The header, the lines, the
`stock_levels` updates and the `stock_movements` rows land together or not
at all — a failure part-way through a document leaves **zero** rows behind
rather than a header with no lines. The services flush; the router commits.

**The quantity on the wire is positive; the direction comes from the
type.** An adjustment sends `quantity: "2"` with
`adjustment_type: "subtraction"`, never `-2`. A negative quantity would
be asking the server to work out whether it means "remove two" or "add
minus two", and the answer would depend on the type — two readings of one
field is how a sign error becomes a stock error.

**A count snapshots the system at posting, not at opening.** The variance
is the difference between what was counted and what the shelf was believed
to hold at the moment of posting, and it cannot be recomputed later against
a quantity that has since moved.

**The idempotency distinguishes a retry from a mistake.** A repeat of the
*same* `Idempotency-Key` returns the original document with `200` — the
stock is not moved twice. A *different* key against an already-moved
document is a `409`, because the operator meant something else by it.


**The tax-rule gap was a missing endpoint, and it is now closed.** The
`tax_rules` table, model and migration have always existed — migration
`0003_catalogue_and_stock.py` creates them deliberately **empty** — and
`pricing_service` read the active rule internally when it priced a sale.
What was missing was the **schema and the route**, so there was nothing for
a list to read.

**What changed.** Five routes now serve the table under
`settings.general_settings`: `GET /tax-rules`, `POST /tax-rules`,
`GET /tax-rules/{id}`, `PATCH /tax-rules/{id}` and
`DELETE /tax-rules/{id}`. §12.2 records the contract in full. The
frontend's `/settings/tax` screen now **lists the shop's own rules** and
no longer holds four invented ones — the old screen showed four rules at
10%, 5%, 0% and 10% and a "Default Tax Rate (%)" field holding `10`, a
rate the server never chose and DEC-7 explicitly leaves provisional
until the pilot pharmacy sets it. Its "Add rule" button pushed a row onto
local state and its pencil button did nothing at all.

**The rate is a ratio, and it is a string.** The column is
`NUMERIC(7,4)` and the operator thinks in **percent**. The screen shows
`15%` and sends `0.1500`; the server stores `0.1500` and sends `0.1500`
back as a **string**, because a money-shaped number that goes through
`JSON.parse` is a float that does not survive the round trip. The
conversion happens at the screen's edge and only there.

**An empty list is a valid answer.** It means the shop has not
configured a tax rate, and every sale resolves to zero tax — a valid,
tested configuration rather than an error. Nothing invents a rate to
fill the gap.

**The pharmacy-profile gap was a missing schema and a missing route, and
it is now closed.** The `pharmacy_profile` table, model and migration have
always existed — migration `0001_initial_schema.py` creates it and seeds
exactly one row — and `receipt_service.py` has always read it to print
the pharmacy's name, address, phone, licence and logo on the receipt.
What was missing was the **schema** and the **route**, so there was
nothing for a screen to read.

**What changed.** `GET /api/v1/settings/pharmacy` and
`PATCH /api/v1/settings/pharmacy` are served under
`settings.general_settings`, and §12.3 records the contract in full. The
frontend's `/settings/pharmacy` screen now **reads the pharmacy's own
row** and **edits it** — it does not hold a copy of the truth.

**The old screen had invented an entire pharmacy.** It typed in "BunotiQ
Pharmacy", "Dr. James Taylor", an established year of 2020, a licence
number of **`PH-2024-NYC-00123`** — a **New York** licence, on a screen
belonging to a pharmacy in Dhaka — a registration number of
`REG-NY-2024-0456`, a tax ID of `12-3456789` and a licence expiry of
**2025-12-31**, which was in the past. Every one of those was invented
and every one of them was saved nowhere; the "Upload Logo" button had no
handler at all. Those figures are **gone**, not decorated.

**There are two identity rows, and the screen no longer confuses them.**
`business_settings` carries the shop's *trading* name and the receipt's
paper and toggles; `pharmacy_profile` carries the pharmacy's *registered*
identity — the licence, the logo and the owner's signature. Neither
reads the other, and each is now served by its own endpoint. The old
screen pointed at `/settings/business` as "the row that can be edited",
which was true and also the wrong answer: it was pointing away from the
row the screen was about.

**The owner's national ID is not editable from a settings screen.**
`nid_number` is excluded from the response schema, and it is also
excluded from the **request** schema: a `PATCH` that sends it is a
`422 validation.failed`, because the update schema refuses unknown
fields rather than dropping them. A silently-dropped field is the worst
outcome available — the caller is told the change was applied and it was
not.

**The password-policy gap was also a missing schema and a missing route,
and it is now closed.** The policy was never in doubt: it lived in
`security_settings` and was enforced by `passwords.validate_password_strength`,
the rate limiter's `is_locked_out` and `session_service.resolve_session`.
What was missing was a way to **read** it.

**What changed.** `GET /api/v1/settings/security` reports the nine
figures the server enforces, read from the same constants the enforcers
use. §12.3 has the table.

**The old screen typed in a policy of its own.** It showed a minimum
password length of **8**, a session timeout of **30** minutes and **5**
login attempts, and asserted three toggles. Those numbers were near the
truth **by accident**, which is the most dangerous kind of wrong,
because they looked like configuration: a pharmacist reading "Password
length 8" had no way to tell a rule the server enforces from a number
someone typed into a form. The screen now reads the server's own answer
and **offers no switch at all** — the policy is enforced in code, so a
toggle that did nothing would be a lie.

**The report cannot drift from the enforcement.** A test compares the
reported figures against the constants, and a second test feeds the
reported minimum length to the validator and checks that one character
shorter is refused and the minimum itself is not. The number on the
screen is the number the validator uses.

**The password change on that screen was always real and still is.**
`POST /api/v1/auth/password/change` records the security event and the
audit row. Only the policy **read** was missing, and the screen keeps
the working part — DEC-33 says so, and it is what the screen does.

**The `stock_status=low` gap was a different kind of gap, and it is now
closed.** It was never a missing endpoint — the endpoint works. The
**filter** did not. Both `catalogue_service.list_medicines` and
`stock_service.list_stock_levels` declared `STOCK_STATUS_LOW = "low"`
and then branched only on `in_stock` and `out_of_stock`, so `low`
**fell through and returned every row**. The parameter was accepted and
silently ignored.

That was the worst of the three possible answers. An unknown value would
have been a `422` and the caller would have known. A value that filters
*correctly* would be right. A value that is accepted and does nothing
looks exactly like a filter that works, and the caller will believe it.

**What changed.** The definition of "low stock" now lives in one place —
`backend/app/services/stock_status_service.py` — and the dashboard's
`low_stock_count`, the medicine list's filter and the stock list's filter
all read **it**. The rule is the medicine's total available (summed over
every batch and location) against **its own** `reorder_level`:

```text
available <= reorder_level  OR  on_hand <= 0
```

Both clauses, because a medicine down to its reorder level needs
reordering **now**, and a medicine with nothing physically on hand needs
reordering whatever its reorder level says. `<=`, not `<`: a medicine
sitting **exactly** at its reorder level is due to be reordered.

The parameter is now a **closed set** at the router, so an unrecognised
value is a `422` at the edge rather than a no-op. That is the real fix
for the class of bug: **a filter that cannot silently do nothing.** The
frontend offers `low` as a real filter option on both the Medicines page
and the Stock Levels page.

The two lists have different grains, and the difference is deliberate
rather than accidental. The medicine list is one line per medicine, so
`low` is a verdict. The stock list is one line per (batch, location) —
the shelf, not the summary — so `low` returns the **rows** of a low
medicine.

**One gap was a missing seed rather than a missing endpoint.** Phase 8's
security review added two rights to the catalogue — `devices.view` and
`settings.view_roles` — and both are **enforced** by live routers
(`routers/devices.py` and `routers/roles.py`). But no migration ever
wrote them into the `permissions` table, so the catalogue held 69 keys
while the seeded table held 67. The guards resolve a permission by
joining the member's grants through `permissions.id`, and a grant for a
key that is not in the table cannot exist — so those two screens were
reachable only by a member who was granted the key by some other route,
and for everyone else the guard had no row to match. **The right was
documented and unenforced.**

Migration `0013_seed_view_permissions` seeds the two keys and the grants
that follow from `ROLE_SEEDS`, and the test that used to compare the
catalogue to a frontend mirror now compares it to the **seeded table** —
the rows the guards actually read (DEC-34). The catalogue and the table
now agree exactly: 70 keys, 15 groups, 184 grants.

**Wave 6 hit the same seam a third time.** The contract named
`notifications.view` for the inbox, but the catalogue held only
`notifications.manage`, and no migration ever wrote a `notifications.view`
row into the `permissions` table. The guards join the member's grants
through `permissions.id`, so a grant for a key that is not in the table
cannot exist — the inbox was unreachable for every role except the
Administrator. Migration `0017_seed_notifications_view` seeds the key and
the grants that follow from `ROLE_SEEDS`, exactly as `0013` did for
Phase 8.

**Why the frontend kept the pages, and what happened to them.** A page
that reports a missing endpoint is a **specification** the backend team
can read, and a page that is deleted is a page someone has to remember
to rebuild. So the screens stayed, they said what was missing, and they
named the endpoint — and then, one by one, the endpoint was built and the
screen was rewritten to read the server's own answer. The panel that
carried that message is **gone**: with the last gap closed in Wave 7,
there is nothing left for it to say. `common.notAvailableInThisBuild`
and `common.notAvailableInThisBuild.detail` were removed from **both**
locales in Wave 8, so the two bundles stayed in step — a message that
claims a screen does not exist on a screen that does is a lie, and
`npm run check:messages` is what keeps that from happening quietly.

**What is deliberately not done.** No endpoint was faked, no response was
mocked in the client, and no control was left on a page that does
nothing. A "Save" button that shows a tick and changes nothing is worse
than an honest refusal: it teaches the staff that the screen is telling
the truth.

---

## 20. Next

The contract is settled. The work it feeds:

1. ~~Populate `backend/requirements.txt`.~~ **Done.**
2. ~~Rewrite `backend/app/config.py` — the JWT config becomes opaque
   server-side sessions, and the committed secret is regenerated.~~ **Done.**
3. ~~Create the Phase 1 models: `number_sequences`, `locations`,
   `business_settings`, `pharmacy_profile`, `audit_logs`.~~ **Done**, except
   `audit_logs`: it foreign-keys `staff_members` and `devices`, so it moves to
   Phase 2 with the tables it references rather than shipping without them.
4. ~~**Import every new model in `backend/alembic/env.py`.**~~ **Done** —
   `alembic/env.py` imports `app.models`, and `alembic check` confirms the
   models and the migrations have not drifted.
5. ~~Generate and run the first Alembic migration against PostgreSQL 16.~~
   **Done** — `0001_initial_schema`, hand-written to match the data
   dictionary exactly.
6. ~~Prove the migration runs on a clean database **and** from the previous
   schema version.~~ **Done** — upgrade, downgrade to base and upgrade again
   are exercised in CI against a `postgres:16` service container.

The endpoint order follows the roadmap in `docs/product-specifications.md` §13.
**Phase 4 (the online POS slice) is the gate** — §5 is the contract that must
be proven first.
