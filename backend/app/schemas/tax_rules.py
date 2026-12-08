"""The tax rules' request and response bodies.

Three things this module is careful about:

- **The rate is a ratio, and it is a string.** `0.1500` is 15%, and it
  travels at the column's own scale (`NUMERIC(7,4)`) — the same scale
  every other rate and money figure in the system uses. It is a
  **string** on the wire because a JSON number becomes a float on the
  way to the client, and a float cannot hold every rate exactly.

- **`tax_type` is a closed set.** The table's `CHECK` allows exactly
  `sales`, `exempt` and `purchase`, and the schema allows the same
  three. An unknown type is refused at the edge with a `422` rather
  than being written and discovered by the next sale.

- **The rate stays provisional.** DEC-7 leaves the rate pending the
  pilot pharmacy, so nothing here invents one. An empty table resolves
  to zero tax, which is a valid, tested configuration.

- **Unknown fields are refused, not dropped.** Both request schemas are
  `extra="forbid"`, the way every other schema in this project is. It
  matters most for `TaxRuleUpdate`, which has **no `code` field at
  all**: the code is immutable (DEC-35), so a `PATCH` that sends one
  must be *refused*. Without `extra="forbid"` Pydantic drops the
  unknown field, the `PATCH` returns `200` as a no-op, and the client
  believes the code changed when it did not — the "accepted and
  silently ignored" bug class DEC-33 exists to prevent.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

#: The tax types the table's `CHECK` constraint allows.
TaxType = Literal["sales", "exempt", "purchase"]

#: The tax types, as a list — for a query filter's `allowed` parameter
#: and for the frontend's type.
TAX_TYPES: tuple[str, ...] = ("sales", "exempt", "purchase")


class TaxRuleResponse(BaseModel):
    """One tax rule.

    Every field is named explicitly, so the internal identifiers do not
    leak onto the wire by accident.
    """

    id: uuid.UUID
    #: The rule's short code. Unique among the **active** rules.
    code: str
    name: str
    #: The rate, as a **ratio** at `NUMERIC(7,4)`: `"0.1500"` is 15%.
    rate: str
    tax_type: str
    #: Whether the tax is already inside the shelf price.
    tax_included_in_price: bool
    #: The category this rule applies to, when it applies to one.
    applies_to_medicine_category_id: uuid.UUID | None
    #: Whether this is **the** default rule for its type.
    is_default: bool
    #: Whether the rule is in force. A retired rule is deactivated, not
    #: deleted — a sale already priced with it still points at it.
    is_active: bool
    effective_from: date | None
    effective_to: date | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class TaxRuleCreate(BaseModel):
    """A new tax rule.

    The `code` is **not** server-minted: the tax codes are the shop's
    own vocabulary (`VAT-15`, `EXEMPT-PRESCRIPTION`), and a code the
    server invented would be meaningless to the pharmacist who reads it.
    It is normalised to upper case, and it is unique among the
    **active** rules — a deactivated rule releases its code.
    """

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    #: The rate, as a **ratio**: `"0.1500"` is 15%.
    rate: str = Field(default="0.0000", min_length=1, max_length=8)
    tax_type: TaxType = "sales"
    tax_included_in_price: bool = False
    applies_to_medicine_category_id: uuid.UUID | None = None
    #: Whether this rule is **the** default for its `tax_type`. Setting
    #: it demotes the previous default in the same transaction.
    is_default: bool = False
    effective_from: date | None = None
    effective_to: date | None = None

    @field_validator("code")
    @classmethod
    def _normalise_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name")
    @classmethod
    def _trim_name(cls, value: str) -> str:
        return value.strip()


class TaxRuleUpdate(BaseModel):
    """A change to a tax rule.

    **Every field is optional, and an omitted field is left alone.** A
    `PATCH` that cleared everything would retire the shop's tax
    configuration because somebody corrected a rule's name.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    rate: str | None = Field(default=None, min_length=1, max_length=8)
    tax_type: TaxType | None = None
    tax_included_in_price: bool | None = None
    applies_to_medicine_category_id: uuid.UUID | None = None
    is_default: bool | None = None
    #: Whether the rule is in force. Setting it to `false` **retires**
    #: the rule: it releases its code and stops applying, but the sale
    #: lines that reference it keep their reference.
    is_active: bool | None = None
    effective_from: date | None = None
    effective_to: date | None = None

    @field_validator("name")
    @classmethod
    def _trim_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None
