"""The API error shape and the error-code registry.

Every non-2xx response carries the same body (api-contracts §1.3):

```json
{
  "error": {
    "code": "batch.expired",
    "message": "The selected batch expired on 2026-11-30.",
    "params": { "batch_id": "…", "expiry_date": "2026-11-30" },
    "details": []
  }
}
```

The `code` is the contract. The `message` is a developer-facing English
fallback; the frontend renders the code through the message catalogue, so the
message is never translated by the API and never carries a display string
(api-contracts §1.3).

Codes are stable lowercase dotted identifiers. A code is never removed or
renamed — a new code is added instead (api-contracts §1.7).
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

# Every code the API can return, with the HTTP status it travels with.
# Phase 1 defines the generic codes; the domain codes land with the modules
# that raise them, and the registry is the one place to look to confirm a
# code is already taken.
ERROR_CODES: dict[str, int] = {
    # Generic
    "validation.failed": 422,
    "validation.page_size_too_large": 422,
    "not_found": 404,
    "conflict.duplicate": 409,
    "internal.error": 500,
    # Authentication and session
    "auth.invalid_credentials": 401,
    "auth.account_disabled": 403,
    "auth.account_inactive": 403,
    "auth.session_expired": 401,
    "auth.session_revoked": 401,
    "auth.two_factor_required": 401,
    "auth.two_factor_invalid": 401,
    "auth.rate_limited": 429,
    "auth.password_weak": 422,
    "auth.password_mismatch": 422,
    "auth.csrf_failed": 403,
    "auth.origin_refused": 403,
    # Authorisation
    "permission.denied": 403,
    "permission.phi_denied": 403,
    # Catalogue
    "medicine.not_found": 404,
    "medicine.inactive": 422,
    "barcode.not_found": 404,
    "barcode.duplicate": 409,
    "unit_conversion.missing": 422,
    "reference.duplicate": 409,
    # Batch and stock
    "batch.not_found": 404,
    "batch.expired": 422,
    "batch.recalled": 422,
    "batch.quarantined": 422,
    "batch.not_sellable": 422,
    "batch.duplicate": 409,
    "batch.override_denied": 403,
    "batch.override_not_allowed": 422,
    "batch.override_reason_required": 422,
    "stock.insufficient": 422,
    "stock.negative_blocked": 422,
    "stock.version_conflict": 409,
    "stock.location_mismatch": 422,
    "stock.count_not_counted": 422,
    # The three stock write documents (api-contracts 4.3-4.7)
    "stock_adjustment.not_found": 404,
    "stock_transfer.not_found": 404,
    "stock_transfer.not_dispatchable": 409,
    "stock_transfer.not_receivable": 409,
    "stock_count.not_found": 404,
    "stock_count.already_posted": 409,
    "stock_count.not_postable": 409,
    # Sale, pricing and payment
    "sale.not_found": 404,
    "sale.already_posted": 409,
    "sale.not_voidable": 409,
    "sale.prescription_required": 422,
    "sale.discount_exceeds_cap": 422,
    "sale.discount_requires_permission": 403,
    "sale.credit_exceeds_balance": 422,
    "sale.credit_requires_customer": 422,
    "sale.register_session_required": 422,
    "sale.overpayment_not_allowed": 422,
    "sale.cash_refund_requires_approval": 422,
    "payment.method_inactive": 422,
    "payment.reference_required": 422,
    "payment.amount_invalid": 422,
    "payment.method_not_cash": 422,
    # The tender switch (api-contracts §12)
    "payment_method.not_found": 404,
    "payment_method.in_use": 409,
    "payment_method.last_tender": 409,
    # The bank's account details (api-contracts §12)
    "bank_account.not_found": 404,
    "bank_account.inactive": 409,
    # Prescription
    "prescription.not_found": 404,
    "prescription.expired": 422,
    "prescription.cancelled": 422,
    "prescription.already_dispensed": 409,
    "prescription.quantity_exceeded": 422,
    "prescription.attachment_too_large": 422,
    "prescription.attachment_type_rejected": 422,
    "prescription.attachment_not_found": 404,
    # Quotation
    "quotation.not_found": 404,
    "quotation.not_editable": 409,
    "quotation.not_sendable": 409,
    "quotation.not_acceptable": 409,
    "quotation.not_rejectable": 409,
    "quotation.not_convertible": 409,
    "quotation.expired": 409,
    # Purchase and supplier
    "purchase.not_found": 404,
    "purchase.not_posted": 422,
    "purchase.approval_required": 422,
    "purchase.receipt_exceeds_ordered": 422,
    "purchase.credit_not_approved": 422,
    "supplier.not_found": 404,
    # Customer
    "customer.not_found": 404,
    "customer.inactive": 422,
    "customer.group_not_found": 404,
    "customer.group_default_exists": 409,
    # Tax
    "tax_rule.not_found": 404,
    "tax_rule.code_taken": 409,
    "tax_rule.in_use": 409,
    "tax_rule.is_default": 409,
    # Finance
    "register.not_found": 404,
    "register.session_already_open": 409,
    "register.session_not_open": 422,
    "register.session_already_closed": 409,
    "expense.invalid_category": 422,
    "income.invalid_source": 422,
    # Reports
    "report.not_found": 404,
    # Notification
    "notification.not_found": 404,
    # Device and sync
    "device.not_found": 404,
    "device.not_approved": 403,
    "device.revoked": 403,
    "device.offline_not_enabled": 403,
    "sync.payload_hash_mismatch": 409,
    "sync.schema_version_unsupported": 422,
    "sync.operation_unknown": 422,
    "sync.device_mismatch": 403,
}

# The subset Phase 1 actually raises. A code that is not in the registry is a
# programming error and is caught by the test suite.
Phase1ErrorCode = Literal[
    "validation.failed",
    "validation.page_size_too_large",
    "not_found",
    "conflict.duplicate",
    "internal.error",
]


class ErrorDetail(BaseModel):
    """One item of a multi-item failure.

    Carries the `line_index` (a cart) or `operation_id` (a batch of sync
    operations) that it belongs to, so the caller can point at the offending
    row (api-contracts §1.3).
    """

    line_index: int | None = None
    operation_id: str | None = None
    code: str
    params: dict[str, Any] = Field(default_factory=dict)


class ErrorBody(BaseModel):
    """The `error` member of an error response."""

    code: str
    message: str
    params: dict[str, Any] = Field(default_factory=dict)
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """The whole error response body."""

    error: ErrorBody


class ApiError(Exception):
    """An error that maps onto the API error shape.

    Raise it from a service; the handler in `app/main.py` turns it into the
    response body. The `code` must already exist in `ERROR_CODES`.
    """

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int | None = None,
        params: dict[str, Any] | None = None,
        details: list[ErrorDetail] | None = None,
    ) -> None:
        if code not in ERROR_CODES:
            raise ValueError(
                f"Unknown error code {code!r}. Add it to ERROR_CODES in "
                f"app/core/errors.py before using it."
            )
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code if status_code is not None else ERROR_CODES[code]
        self.params = params or {}
        self.details = details or []

    def to_response(self) -> ErrorResponse:
        """The response body for this error."""
        return ErrorResponse(
            error=ErrorBody(
                code=self.code,
                message=self.message,
                params=self.params,
                details=self.details,
            )
        )


class NotFoundError(ApiError):
    """A resource does not exist."""

    def __init__(
        self, message: str = "The requested resource was not found.", **kwargs: Any
    ) -> None:
        super().__init__("not_found", message, **kwargs)


class ValidationError(ApiError):
    """The request body failed schema validation."""

    def __init__(
        self,
        message: str = "The request failed validation.",
        *,
        details: list[ErrorDetail] | None = None,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("validation.failed", message, details=details, params=params)
