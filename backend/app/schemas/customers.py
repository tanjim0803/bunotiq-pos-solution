"""Customer, customer-group and ledger request and response bodies.

Three things this module is careful about:

- **`customer_code` is never client-writable.** The server mints it from
  the `customer` sequence; the client never sends one.
- **`current_balance` and `total_purchases` are derived, not stored.** They
  appear in the list response because the customers page needs them, and
  they are computed from the ledger at read time (F-58, F-60).
- **No date of birth.** `patients.date_of_birth` exists on the model but
  the DTO does not carry it — an age is collected on a prescription, never
  a birth date on a customer (DEC-8).
"""

import uuid
from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator


class CustomerGroupSummary(BaseModel):
    """One customer group."""

    id: uuid.UUID
    code: str
    name: str
    #: The automatic discount applied at line level, before tax.
    discount_percent: str
    #: The ceiling a cashier may not exceed.
    max_discount_percent: str
    credit_limit: str
    is_default: bool
    is_active: bool
    created_at: str
    updated_at: str


class CustomerGroupCreate(BaseModel):
    """A new customer group."""

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    discount_percent: str = Field(default="0")
    max_discount_percent: str = Field(default="0")
    credit_limit: str = Field(default="0")
    is_default: bool = False
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def _upper_code(cls, value: str) -> str:
        return value.strip().upper()


class CustomerGroupUpdate(BaseModel):
    """A change to a customer group. Every field is optional."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    discount_percent: str | None = None
    max_discount_percent: str | None = None
    credit_limit: str | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class CustomerSummary(BaseModel):
    """One customer, as the customers page lists them."""

    id: uuid.UUID
    customer_code: str
    name: str
    customer_type: str
    customer_group_id: uuid.UUID | None
    phone: str | None
    email: str | None
    address: str | None
    credit_limit: str
    is_active: bool
    #: **Derived** from the ledger at read time, never stored.
    current_balance: str
    #: **Derived** from the ledger at read time, never stored.
    total_purchases: str
    created_at: str
    updated_at: str


class CustomerDetail(CustomerSummary):
    """One customer, in full."""

    gender: str | None
    notes: str | None
    deleted_at: str | None


class CustomerCreate(BaseModel):
    """A new customer.

    `customer_code` is **absent by design** — the server mints it.
    """

    name: str = Field(min_length=1, max_length=200)
    customer_type: str = Field(default="customer")
    customer_group_id: uuid.UUID | None = None
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    gender: str | None = Field(default=None, max_length=20)
    credit_limit: str = Field(default="0")
    notes: str | None = None
    is_active: bool = True


class CustomerUpdate(BaseModel):
    """A change to a customer. Every field is optional."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    customer_type: str | None = None
    customer_group_id: uuid.UUID | None = None
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    gender: str | None = Field(default=None, max_length=20)
    credit_limit: str | None = None
    notes: str | None = None
    is_active: bool | None = None


class CustomerTransactionSummary(BaseModel):
    """One row of the customer ledger."""

    id: uuid.UUID
    transaction_number: str
    customer_id: uuid.UUID
    transaction_type: str
    debit_amount: str
    credit_amount: str
    balance_after: str
    reference_type: str
    reference_id: str | None
    reference_number: str | None
    business_date: date
    occurred_at: str
    notes: str | None
    created_by: uuid.UUID | None
