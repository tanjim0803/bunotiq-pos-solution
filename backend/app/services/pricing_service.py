"""The pricing service — the server's sole authority on money.

**The server is the sole authority on price, discount, tax and totals**
(spec §16). A client-sent price is *ignored and recomputed*, never
compared, and never accepted. A tampered client total does not change the
recorded sale (ACC-16).

The calculation order is fixed, and it is **identical on the server, in the
receipt and in the reports**:

```
unit price → line discount → tax base → tax → line total
           → invoice discount → rounding → grand total
```

Rounding is applied **once**, at the defined point, with the configured
rule, and the adjustment is recorded in `rounding_amount` so the receipt can
show it.

Two things this module deliberately does **not** do:

- It does not read a price from the request. The price comes from the
  batch's `selling_price`, falling back to the medicine's
  `default_selling_price` (spec §5.5).
- It does not hardcode a tax rate. The POS's `TAX_RATE = 0.1` constant is
  gone (F-33): tax resolves from `tax_rules`, and an **empty table resolves
  to zero tax**, which is a valid tested configuration (DEC-7).
"""

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.business_settings import BusinessSettings
from app.models.customer_groups import CustomerGroup
from app.models.medicine_batches import MedicineBatch
from app.models.medicines import Medicine
from app.models.tax_rules import TaxRule

#: Money is `NUMERIC(14,2)`. Two decimal places, always.
MONEY_QUANTUM = Decimal("0.01")

#: Rates are `NUMERIC(7,4)` — a ratio, so `0.1500` is 15%.
RATE_QUANTUM = Decimal("0.0001")

#: The rounding rules `business_settings.rounding_rule` may name.
ROUNDING_RULE_NEAREST_0_01 = "nearest_0.01"
ROUNDING_RULE_NEAREST_0_05 = "nearest_0.05"
ROUNDING_RULE_NEAREST_0_10 = "nearest_0.10"
ROUNDING_RULE_NONE = "none"

#: The step each rounding rule rounds to.
_ROUNDING_STEP: dict[str, Decimal] = {
    ROUNDING_RULE_NEAREST_0_01: Decimal("0.01"),
    ROUNDING_RULE_NEAREST_0_05: Decimal("0.05"),
    ROUNDING_RULE_NEAREST_0_10: Decimal("0.10"),
}

#: The tax types a rule may carry (data-dictionary §3.3).
TAX_TYPE_SALES = "sales"
TAX_TYPE_EXEMPT = "exempt"
TAX_TYPE_PURCHASE = "purchase"


def money(value: Decimal | None) -> Decimal:
    """A `NUMERIC(14,2)` value, rounded to the column's scale.

    Money is never a float. `12.50` is not `12.5`, and a float would round
    the amount the customer actually pays.
    """
    if value is None:
        return Decimal("0.00")
    return Decimal(value).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def quantity(value: Decimal | int | str | None, *, field: str = "quantity") -> int:
    """An integer quantity — a whole number of units.

    A quantity is `INTEGER` (data-dictionary §2): the shelf holds whole
    units, so `20.500` is not a quantity this system records. A
    fractional value reaching here means a client sent something the
    contract forbids, and it is **refused rather than rounded** —
    rounding would silently record a different amount from the one
    asked for, and the caller has a field name to report.
    """
    if value is None:
        return 0
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            f"The {field} is not a valid number.",
            params={"field": field},
        ) from exc
    if parsed != parsed.to_integral_value():
        raise ApiError(
            "validation.failed",
            f"The {field} must be a whole number.",
            params={"field": field},
        )
    return int(parsed)


def rate(value: Decimal | None) -> Decimal:
    """A `NUMERIC(7,4)` value, rounded to the column's scale.

    A **rate** is a ratio: `0.1500` is 15%. It is the scale the tax
    columns use — `tax_rules.rate` and `tax_rate_snapshot` are both
    CHECK-constrained to `<= 1`.
    """
    if value is None:
        return Decimal("0.0000")
    return Decimal(value).quantize(RATE_QUANTUM, rounding=ROUND_HALF_UP)


def percent(value: Decimal | None) -> Decimal:
    """A `NUMERIC(7,4)` percentage, at the column's scale.

    A **percent** is a percentage number, not a ratio: `10.0000` is 10%,
    not 1000%. It is the scale the discount columns use —
    `customer_groups.discount_percent`, `sale_items.discount_percent`
    and the request's `discount_percent` are all CHECK-constrained to
    `<= 100`.

    The two scales meet only here: `percent_to_ratio` is the single
    place a discount becomes a multiplier.
    """
    if value is None:
        return Decimal("0.0000")
    return Decimal(value).quantize(RATE_QUANTUM, rounding=ROUND_HALF_UP)


def percent_to_ratio(value: Decimal | None) -> Decimal:
    """A percentage as a ratio: `10.0000` → `0.1000`.

    This is the **only** place the two scales are converted. Keeping the
    conversion in one place is what stops a 10% discount from being
    applied as 1000%.
    """
    return percent(value) / Decimal("100")


def money_str(value: Decimal | None) -> str:
    """A `NUMERIC(14,2)` as the string the contract shows."""
    return f"{money(value):.2f}"


def quantity_str(value: Decimal | int | str | None) -> str:
    """A quantity as the string the contract shows — a whole number."""
    return str(quantity(value))


def rate_str(value: Decimal | None) -> str:
    """A `NUMERIC(7,4)` ratio as the string the contract shows."""
    return f"{rate(value):.4f}"


def percent_str(value: Decimal | None) -> str:
    """A `NUMERIC(7,4)` percentage as the string the contract shows."""
    return f"{percent(value):.4f}"


@dataclass(frozen=True)
class ResolvedTax:
    """The tax that applies to one line.

    `rule_id` is NULL when no rule applied — which is the normal state
    until the pilot pharmacy confirms a rate (DEC-7). A zero tax is a valid
    outcome, not an error.
    """

    rule_id: uuid.UUID | None
    rate: Decimal
    tax_included_in_price: bool
    tax_type: str


@dataclass
class PricedLine:
    """One line of a cart, priced.

    Every figure here is **server-computed**. The client's numbers are not
    in this structure because they are never read.
    """

    medicine_id: uuid.UUID
    #: The batch the line is drawn from. It is never null: a priced line
    #: always comes from a `BatchAllocation`, and an allocation always
    #: names a batch.
    batch_id: uuid.UUID
    #: The quantity, in whole units.
    quantity: int
    unit_id: uuid.UUID
    unit_price: Decimal
    unit_cost: Decimal
    #: The line's discount, as a **percentage number** — `10.0000` is 10%.
    discount_percent: Decimal
    discount_amount: Decimal
    tax: ResolvedTax
    tax_amount: Decimal
    line_total: Decimal
    #: The medicine name and generic name, for the receipt.
    medicine_name: str
    generic_name: str | None
    batch_number: str | None = None
    expiry_date: date | None = None
    manufacturer: str | None = None
    unit_name: str = ""
    #: The quantity available in this batch, for the cart's display.
    available_quantity: int = 0
    #: Whether the medicine requires a prescription.
    requires_prescription: bool = False
    #: The line's position in the cart.
    line_index: int = 0
    #: The problems found on this line, as machine-readable codes.
    problems: list[dict[str, Any]] = field(default_factory=list)

    @property
    def tax_rate(self) -> Decimal:
        """The rate applied, at the column's scale."""
        return self.tax.rate


@dataclass
class PricedCart:
    """A whole cart, priced.

    The totals follow the fixed order: the subtotal is the sum of the line
    totals before tax and before the invoice discount; the invoice discount
    is applied after tax; and the rounding is applied last, once.
    """

    lines: list[PricedLine]
    subtotal: Decimal
    line_discount_total: Decimal
    tax_total: Decimal
    invoice_discount_amount: Decimal
    rounding_amount: Decimal
    grand_total: Decimal
    currency_code: str = "BDT"

    @property
    def is_valid(self) -> bool:
        """Whether every line is free of problems."""
        return not any(line.problems for line in self.lines)


def resolve_unit_price(batch: MedicineBatch | None, medicine: Medicine) -> Decimal:
    """The unit price for a line.

    The batch's selling price, falling back to the medicine's default
    selling price (spec §5.5). The batch price wins because two batches of
    the same medicine can be sold at different prices, and the cashier is
    selling *that* batch.
    """
    if batch is not None and batch.selling_price is not None:
        candidate = Decimal(batch.selling_price)
        if candidate > 0:
            return money(candidate)
    return money(medicine.default_selling_price)


async def resolve_tax(
    session: AsyncSession,
    medicine: Medicine,
    business_date: date,
    tax_type: str = TAX_TYPE_SALES,
) -> ResolvedTax:
    """The tax that applies to a medicine, resolved from `tax_rules`.

    The rate is **configuration, never a constant** (DEC-7). With no active
    rule the resolved tax is zero, which is a valid tested configuration
    rather than an error state.

    A medicine may name its own rule (`medicines.tax_rule_id`); otherwise
    the default rule for the `tax_type` applies. A rule that is inactive,
    out of its effective window, or of the `exempt` type contributes no
    tax.

    `tax_type` selects **which** rule applies: a sale line resolves the
    `sales` rule and a purchase line resolves the `purchase` rule. It
    defaults to `sales`, so the sale path is unchanged.
    """
    rules = (
        (
            await session.execute(
                select(TaxRule)
                .where(TaxRule.is_active.is_(True))
                .order_by(TaxRule.is_default.desc(), TaxRule.code)
            )
        )
        .scalars()
        .all()
    )

    if not rules:
        return ResolvedTax(
            rule_id=None,
            rate=Decimal("0.0000"),
            tax_included_in_price=False,
            tax_type=tax_type,
        )

    chosen: TaxRule | None = None

    # A rule named by the medicine wins over the default.
    if medicine.tax_rule_id is not None:
        chosen = next((rule for rule in rules if rule.id == medicine.tax_rule_id), None)

    if chosen is None and medicine.category_id is not None:
        # A category-specific rule wins over the general default.
        chosen = next(
            (
                rule
                for rule in rules
                if rule.applies_to_medicine_category_id == medicine.category_id
                and rule.tax_type == tax_type
            ),
            None,
        )

    if chosen is None:
        chosen = next(
            (rule for rule in rules if rule.is_default and rule.tax_type == tax_type),
            None,
        )

    if chosen is None:
        return ResolvedTax(
            rule_id=None,
            rate=Decimal("0.0000"),
            tax_included_in_price=False,
            tax_type=tax_type,
        )

    if not _rule_is_effective(chosen, business_date):
        return ResolvedTax(
            rule_id=None,
            rate=Decimal("0.0000"),
            tax_included_in_price=False,
            tax_type=tax_type,
        )

    if chosen.tax_type == TAX_TYPE_EXEMPT:
        # An exempt rule is still the rule that applies — it is recorded on
        # the line as a snapshot, with a zero rate.
        return ResolvedTax(
            rule_id=chosen.id,
            rate=Decimal("0.0000"),
            tax_included_in_price=chosen.tax_included_in_price,
            tax_type=TAX_TYPE_EXEMPT,
        )

    return ResolvedTax(
        rule_id=chosen.id,
        rate=rate(chosen.rate),
        tax_included_in_price=chosen.tax_included_in_price,
        tax_type=chosen.tax_type,
    )


def _rule_is_effective(rule_row: TaxRule, business_date: date) -> bool:
    """Whether a rule is in force on a business date."""
    if rule_row.effective_from is not None and business_date < rule_row.effective_from:
        return False
    return not (
        rule_row.effective_to is not None and business_date > rule_row.effective_to
    )


def line_tax_amount(
    *,
    gross_amount: Decimal,
    discount_amount: Decimal,
    tax: ResolvedTax,
) -> tuple[Decimal, Decimal]:
    """The tax on one line, and the base it was computed on.

    The base is the line's value **after** its discount and **before** the
    tax (spec §5.5).

    A tax-inclusive rule extracts the tax from the shelf price rather than
    adding to it: the tax is already inside the price the customer pays, so
    the base is the price divided by `(1 + rate)` and the tax is the
    difference.
    """
    base = money(gross_amount - discount_amount)

    if tax.rate <= 0:
        return Decimal("0.00"), base

    if tax.tax_included_in_price:
        divisor = Decimal("1") + tax.rate
        extracted_base = money(base / divisor)
        return money(base - extracted_base), extracted_base

    return money(base * tax.rate), base


def apply_line_discount(
    *,
    gross_amount: Decimal,
    discount_percent: Decimal,
) -> Decimal:
    """The discount on one line.

    The percentage is a **percentage number**, so `10.0000` is 10%. It
    is converted to a ratio here, at the single place the two scales
    meet. The amount is rounded to the money scale **once**, here, so
    the line total adds up exactly.
    """
    if discount_percent <= 0:
        return Decimal("0.00")
    return money(gross_amount * percent_to_ratio(discount_percent))


def apply_rounding(
    amount: Decimal,
    rounding_rule: str,
) -> tuple[Decimal, Decimal]:
    """The rounded amount, and the adjustment that was applied.

    Rounding is applied **once**, at the defined point — after the invoice
    discount — and the adjustment is recorded so the receipt can show it
    (spec §5.5).

    The adjustment is what the rounded amount is **away from** the original,
    so `rounded - original`. A receipt that shows a total but not the
    adjustment leaves the customer unable to reconcile it.
    """
    step = _ROUNDING_STEP.get(rounding_rule)
    if step is None:
        # `none` — and any rule this build does not know — leave the
        # amount alone rather than guessing a rounding the shop did not
        # ask for.
        return money(amount), Decimal("0.00")

    # The step is a **multiple** to round to, not a number of decimal
    # places: `nearest_0.05` means the nearest five cents, and
    # `nearest_0.10` the nearest ten. `Decimal.quantize` reads its
    # argument as an exponent, so `quantize(Decimal("0.05"))` would round
    # to two places and quietly round to the nearest cent instead.
    quotient = (Decimal(amount) / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    rounded = money(quotient * step)
    return rounded, money(rounded - amount)


async def resolve_customer_group(
    session: AsyncSession,
    customer_group_id: uuid.UUID | None,
) -> CustomerGroup | None:
    """The customer's group, if they have one."""
    if customer_group_id is None:
        return None
    return (
        await session.execute(
            select(CustomerGroup).where(CustomerGroup.id == customer_group_id)
        )
    ).scalar_one_or_none()


def group_discount_percent(group: CustomerGroup | None) -> Decimal:
    """The automatic discount the group carries.

    The group's `discount_percent` is a **customer benefit**, applied by
    the system at line level before tax. It is not a privilege: every role
    that can sell may apply it (DEC-6).

    It is capped by the group's own `max_discount_percent`, so a group
    whose cap is lower than its discount still only gets the cap.

    The value is a **percentage number** — `5.0000` is 5%.
    """
    if group is None:
        return Decimal("0.0000")

    discount = percent(group.discount_percent)
    cap = percent(group.max_discount_percent)
    if cap > 0 and discount > cap:
        return cap
    return discount


def group_discount_cap(group: CustomerGroup | None) -> Decimal:
    """The ceiling a **cashier** may not exceed on this group.

    DEC-6: a cashier may discount up to the group's cap; a manager may
    exceed it, up to a configured maximum that is **unset until the pilot
    sets it** — so the group's own cap binds everyone for now.

    The value is a **percentage number** — `5.0000` is 5%.
    """
    if group is None:
        return Decimal("0.0000")
    return percent(group.max_discount_percent)


async def load_business_settings(session: AsyncSession) -> BusinessSettings:
    """The single business-settings row."""
    settings = (
        await session.execute(select(BusinessSettings).limit(1))
    ).scalar_one_or_none()
    if settings is None:
        # The migration seeds it, so this is a corrupted installation rather
        # than a normal state. Failing loudly beats pricing against
        # defaults that the shop never chose.
        raise RuntimeError("The business_settings row is missing. Run the migrations.")
    return settings


def currency_code(settings: BusinessSettings) -> str:
    """The currency the shop trades in."""
    return (settings.currency_code or "BDT").strip() or "BDT"
