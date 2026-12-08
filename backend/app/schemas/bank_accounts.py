"""The bank accounts' wire shapes.

**The account number is carried whole.** The owner typed it in and
needs to read it back to check it against the bank's own paper, so it
is in the response. It is redacted from the **logs**
(`REDACTED_KEYS` in `app/core/logging.py`), not from the owner.

**An unknown field is refused, not ignored.** `extra="forbid"`, for
the same reason the pharmacy profile refuses one: a request naming a
field that does not exist is a typo, and a typo that is silently
dropped is the worst kind of failure — the caller sees a `200` and
believes the change was applied.

**An empty string clears an optional field.** A browser sends `""` for
a field the operator emptied, not `null`, so `""` is stored as `NULL`
for the optional text fields. `bank_name`, `account_name` and
`account_number` are **not** nullable and cannot be emptied.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BankAccountResponse(BaseModel):
    """One bank account, as the server holds it."""

    id: str = Field(description="The account's own identifier.")
    bank_name: str = Field(description="The bank's name.")
    account_name: str = Field(description="The name the account is held in.")
    account_number: str = Field(description="The account number.")
    routing_number: str | None = Field(
        default=None, description="The Bangladesh routing identifier."
    )
    branch: str | None = Field(default=None, description="The branch.")
    is_default: bool = Field(
        description="Whether this is the account printed on an invoice."
    )
    is_active: bool = Field(description="Whether the account is still in use.")
    deleted_at: datetime | None = Field(
        default=None, description="When the account was retired."
    )
    created_at: datetime = Field(description="When the account was added.")
    updated_at: datetime = Field(description="When the account was last changed.")


class BankAccountCreate(BaseModel):
    """A bank account to add.

    **The account number is required and is a string.** A bank account
    number may carry leading zeros, and a leading zero dropped by an
    integer round-trip is an account that no longer exists.
    """

    model_config = ConfigDict(extra="forbid")

    bank_name: str = Field(min_length=1, max_length=120)
    account_name: str = Field(min_length=1, max_length=200)
    account_number: str = Field(min_length=1, max_length=64)
    routing_number: str | None = Field(default=None, max_length=32)
    branch: str | None = Field(default=None, max_length=120)
    is_default: bool = Field(
        default=False, description="Whether this is the account printed on an invoice."
    )

    @field_validator("bank_name", "account_name")
    @classmethod
    def _trim_required(cls, value: str) -> str:
        return value.strip()

    @field_validator("account_number", "routing_number", "branch")
    @classmethod
    def _trim_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        # An empty string is **kept** as `""`, not collapsed to `None`.
        # The service turns `""` into `NULL` — that is how a browser
        # clears a field — and `None` means "not sent".
        return value.strip()


class BankAccountUpdate(BaseModel):
    """A change to a bank account.

    **Every field is optional, and an omitted field is left alone.**
    A `PATCH` that sent `null` for everything would wipe the account
    number because somebody corrected the branch.

    **The account number may not be emptied**, because the account
    number is the account.
    """

    model_config = ConfigDict(extra="forbid")

    bank_name: str | None = Field(default=None, min_length=1, max_length=120)
    account_name: str | None = Field(default=None, min_length=1, max_length=200)
    account_number: str | None = Field(default=None, min_length=1, max_length=64)
    routing_number: str | None = Field(default=None, max_length=32)
    branch: str | None = Field(default=None, max_length=120)
    is_default: bool | None = Field(
        default=None, description="Whether this is the account printed on an invoice."
    )
    is_active: bool | None = Field(
        default=None, description="Whether the account is still in use."
    )

    @field_validator("bank_name", "account_name", "account_number")
    @classmethod
    def _trim_required(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        # A required field may not be emptied. An empty string is
        # refused at the edge rather than stored as `NULL` and blowing up
        # on the `NOT NULL` constraint with a generic error.
        if not stripped:
            raise ValueError("This field cannot be emptied.")
        return stripped

    @field_validator("routing_number", "branch")
    @classmethod
    def _trim_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        # An empty string is **kept** as `""`, not collapsed to `None`.
        # The service turns `""` into `NULL` — that is how a browser
        # clears a field — and `None` means "not sent". The two are
        # different instructions, so the validator must not merge them.
        return value.strip()
