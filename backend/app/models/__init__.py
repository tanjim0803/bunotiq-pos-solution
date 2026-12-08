"""The ORM models.

Every model is imported here so that Alembic's autogenerate sees the whole
schema. A model that is not imported into `Base.metadata` is silently missing
from the next migration (spec §3, data-dictionary §8).

Phase 1 added the Config tables. Phase 2 adds the Access group
(authentication, sessions, roles and permissions) and the audit tables the
Access group depends on. Phase 3 adds the Catalogue group (reference data,
the medicine master, barcodes and unit conversions) and the Stock reads
(batches, the stock projection and the movement ledger). Phase 4 adds the
Sales group (sales, sale items, payments and returns), the Customers group
(customers, groups and the customer ledger) and the tenders the till
accepts. Phase 5 adds the Sync group (`sync_operations`, `sync_cursors`
and `device_data_scopes`) — the server's record of the offline outbox.
Phase 6 adds the Purchasing and Prescriptions groups. Phase 7 adds the
Finance group's remaining three tables — `expenses`, `income_entries` and
`financial_transactions` — the register sessions, movements and the
financial ledger the reports read. Phase 9 adds the **three stock write
documents** — `stock_adjustments`, `stock_transfers` and `stock_counts`,
with their line tables — and, in Wave 5, the **quotations** —
`quotations` and `quotation_items`, a priced draft that reserves no stock
— and, in Wave 6, the **notifications** — `notifications` and
`notification_recipients`, the per-person inbox — and, in Wave 7, the
**bank accounts** — `bank_accounts`, the shop's own banking details,
soft-deleted so that a printed invoice keeps its reference — and the
**appearance** — `appearance_settings`, the shop's palette override on
top of the compiled-in one.
"""

from app.models.appearance_settings import AppearanceSettings
from app.models.audit_chain_state import AuditChainState
from app.models.audit_logs import AuditLog
from app.models.bank_accounts import BankAccount
from app.models.base import (
    Base,
    CreatedAtMixin,
    TimestampAndUpdateMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.models.brands import Brand
from app.models.business_settings import BusinessSettings
from app.models.cash_movements import CashMovement
from app.models.cash_register_sessions import CashRegisterSession
from app.models.cash_registers import CashRegister
from app.models.categories import Category
from app.models.customer_groups import CustomerGroup
from app.models.customer_transactions import CustomerTransaction
from app.models.customers import Customer
from app.models.device_data_scopes import DeviceDataScope
from app.models.devices import Device
from app.models.dispensing_items import DispensingItem
from app.models.dispensings import Dispensing
from app.models.expenses import Expense
from app.models.financial_transactions import FinancialTransaction
from app.models.goods_receipt_items import GoodsReceiptItem
from app.models.goods_receipts import GoodsReceipt
from app.models.income_entries import IncomeEntry
from app.models.locations import Location
from app.models.login_attempts import LoginAttempt
from app.models.manufacturers import Manufacturer
from app.models.medicine_barcodes import MedicineBarcode
from app.models.medicine_batches import MedicineBatch
from app.models.medicine_forms import MedicineForm
from app.models.medicine_unit_conversions import MedicineUnitConversion
from app.models.medicines import Medicine
from app.models.notifications import Notification, NotificationRecipient
from app.models.number_sequences import NumberSequence
from app.models.payment_methods import PaymentMethod
from app.models.permissions import Permission
from app.models.pharmacy_profile import PharmacyProfile
from app.models.prescription_attachments import PrescriptionAttachment
from app.models.prescription_items import PrescriptionItem
from app.models.prescriptions import Prescription
from app.models.purchase_items import PurchaseItem
from app.models.purchase_order_items import PurchaseOrderItem
from app.models.purchase_orders import PurchaseOrder
from app.models.purchase_return_items import PurchaseReturnItem
from app.models.purchase_returns import PurchaseReturn
from app.models.purchases import Purchase
from app.models.quotations import Quotation, QuotationItem
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.sale_items import SaleItem
from app.models.sale_payments import SalePayment
from app.models.sale_return_items import SaleReturnItem
from app.models.sale_returns import SaleReturn
from app.models.sales import Sale
from app.models.security_events import SecurityEvent
from app.models.staff_2fa import StaffTwoFactor
from app.models.staff_members import StaffMember
from app.models.staff_password_resets import StaffPasswordReset
from app.models.staff_roles import StaffRole
from app.models.staff_sessions import StaffSession
from app.models.stock_adjustment_items import StockAdjustmentItem
from app.models.stock_adjustments import StockAdjustment
from app.models.stock_count_items import StockCountItem
from app.models.stock_counts import StockCount
from app.models.stock_levels import StockLevel
from app.models.stock_movements import StockMovement
from app.models.stock_transfer_items import StockTransferItem
from app.models.stock_transfers import StockTransfer
from app.models.suppliers import Supplier
from app.models.sync_cursors import SyncCursor
from app.models.sync_operations import SyncOperation
from app.models.tax_rules import TaxRule
from app.models.units import Unit

__all__ = [
    "AppearanceSettings",
    "AuditChainState",
    "AuditLog",
    "BankAccount",
    "Base",
    "Brand",
    "BusinessSettings",
    "CashMovement",
    "CashRegister",
    "CashRegisterSession",
    "Category",
    "CreatedAtMixin",
    "Customer",
    "CustomerGroup",
    "CustomerTransaction",
    "Device",
    "DeviceDataScope",
    "Dispensing",
    "DispensingItem",
    "Expense",
    "FinancialTransaction",
    "GoodsReceipt",
    "GoodsReceiptItem",
    "IncomeEntry",
    "Location",
    "LoginAttempt",
    "Manufacturer",
    "Medicine",
    "MedicineBarcode",
    "MedicineBatch",
    "MedicineForm",
    "MedicineUnitConversion",
    "Notification",
    "NotificationRecipient",
    "NumberSequence",
    "PaymentMethod",
    "Permission",
    "PharmacyProfile",
    "Prescription",
    "PrescriptionAttachment",
    "PrescriptionItem",
    "Purchase",
    "PurchaseItem",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "PurchaseReturn",
    "PurchaseReturnItem",
    "Quotation",
    "QuotationItem",
    "Role",
    "RolePermission",
    "Sale",
    "SaleItem",
    "SalePayment",
    "SaleReturn",
    "SaleReturnItem",
    "SecurityEvent",
    "StaffMember",
    "StaffPasswordReset",
    "StaffRole",
    "StaffSession",
    "StaffTwoFactor",
    "StockAdjustment",
    "StockAdjustmentItem",
    "StockCount",
    "StockCountItem",
    "StockLevel",
    "StockMovement",
    "StockTransfer",
    "StockTransferItem",
    "Supplier",
    "SyncCursor",
    "SyncOperation",
    "TaxRule",
    "TimestampAndUpdateMixin",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "Unit",
]
