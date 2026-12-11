"""The pricing rules — the server's sole authority on money.

The calculation order is fixed and identical on the server, in the receipt
and in the reports (spec §5.5):

```
unit price → line discount → tax base → tax → line total
           → invoice discount → rounding → grand total
```

Rounding is applied **once**, at the defined point. Money is never a
float, and the types are kept apart: money is `NUMERIC(14,2)`, quantities
are `INTEGER` and rates are `NUMERIC(7,4)`.
"""

from decimal import Decimal

import pytest

from app.core.errors import ApiError
from app.services import pricing_service
from app.services.pricing_service import (
    ResolvedTax,
    apply_line_discount,
    apply_rounding,
    line_tax_amount,
    money,
    money_str,
    quantity,
    quantity_str,
    rate,
    rate_str,
)

# --- the scales ---------------------------------------------------------------


def test_money_keeps_two_decimal_places() -> None:
    """`12.5` is not `12.50` — the money scale is two places."""
    assert money(Decimal("12.5")) == Decimal("12.50")
    assert money_str(Decimal("12.5")) == "12.50"
    assert money_str(Decimal("12.505")) == "12.51"


def test_quantity_is_a_whole_number_of_units() -> None:
    """The shelf holds units, so a quantity has no fraction digits."""
    assert quantity(Decimal("20")) == 20
    assert quantity("20") == 20
    assert quantity_str(Decimal("20")) == "20"
    assert quantity_str(10) == "10"


def test_a_fractional_quantity_is_refused_not_rounded() -> None:
    """`0.5` units is not a quantity this system records.

    Rounding it to `1` would record a different amount from the one the
    client asked for, which is the silent loss the rule exists to stop.
    """
    with pytest.raises(ApiError) as refused:
        quantity(Decimal("0.5"))

    assert refused.value.code == "validation.failed"


def test_rate_keeps_four_decimal_places() -> None:
    """A rate is a ratio, so `0.1500` is 15%."""
    assert rate(Decimal("0.15")) == Decimal("0.1500")
    assert rate_str(Decimal("0.15")) == "0.1500"


def test_money_rounds_half_up() -> None:
    """A half rounds away from zero, so the customer is never short."""
    assert money(Decimal("2.005")) == Decimal("2.01")
    assert money(Decimal("2.015")) == Decimal("2.02")


def test_none_becomes_a_zero_at_the_right_scale() -> None:
    """A missing figure is a zero, at its column's scale."""
    assert money(None) == Decimal("0.00")
    assert quantity(None) == Decimal("0")
    assert rate(None) == Decimal("0.0000")


# --- the line discount --------------------------------------------------------


def test_a_line_discount_is_the_gross_times_the_percentage() -> None:
    """`10.0000` is 10%, and the amount is rounded once, here."""
    amount = apply_line_discount(
        gross_amount=Decimal("125.00"), discount_percent=Decimal("10.0000")
    )
    assert amount == Decimal("12.50")


def test_a_discount_of_a_hundred_percent_is_the_whole_gross() -> None:
    """The ceiling of the scale is a free medicine — not a negative one."""
    amount = apply_line_discount(
        gross_amount=Decimal("125.00"), discount_percent=Decimal("100.0000")
    )
    assert amount == Decimal("125.00")


def test_no_discount_is_no_amount() -> None:
    """A zero discount never produces a negative amount."""
    amount = apply_line_discount(
        gross_amount=Decimal("125.00"), discount_percent=Decimal("0.0000")
    )
    assert amount == Decimal("0.00")


def test_a_line_discount_is_rounded_to_the_money_scale() -> None:
    """The line total adds up exactly, so the discount is rounded once."""
    amount = apply_line_discount(
        gross_amount=Decimal("33.33"), discount_percent=Decimal("15.0000")
    )
    assert amount == Decimal("5.00")


# --- the two scales ----------------------------------------------------------


def test_a_discount_is_a_percentage_and_a_tax_rate_is_a_ratio() -> None:
    """The two scales are different, and the contract says so.

    A **discount** is a percentage number — `10.0000` is 10%, and the
    column is CHECK-constrained to `<= 100`. A **tax rate** is a ratio —
    `0.1000` is 10%, and the column is CHECK-constrained to `<= 1`. The
    two meet only in `percent_to_ratio`.
    """
    assert pricing_service.percent_to_ratio(Decimal("10.0000")) == Decimal("0.1000")
    assert pricing_service.percent_to_ratio(Decimal("100.0000")) == Decimal("1.0000")
    assert pricing_service.percent_to_ratio(None) == Decimal("0.0000")

    # The same number means ten percent in one scale and a thousand in
    # the other — which is why they cannot share a helper.
    assert pricing_service.percent(Decimal("10.0000")) == Decimal("10.0000")
    assert pricing_service.rate(Decimal("0.1000")) == Decimal("0.1000")


# --- the tax ------------------------------------------------------------------


def test_a_tax_exclusive_rule_adds_to_the_base() -> None:
    """The tax is added on top of the discounted price."""
    tax = ResolvedTax(
        rule_id=None,
        rate=Decimal("0.1000"),
        tax_included_in_price=False,
        tax_type="sales",
    )
    amount, base = line_tax_amount(
        gross_amount=Decimal("125.00"),
        discount_amount=Decimal("12.50"),
        tax=tax,
    )
    assert base == Decimal("112.50")
    assert amount == Decimal("11.25")


def test_a_tax_inclusive_rule_extracts_from_the_price() -> None:
    """The tax is already inside the shelf price, so it is extracted.

    The base that is returned is the **extracted** base — the price with
    the tax taken out of it — not the shelf price the customer paid.
    """
    tax = ResolvedTax(
        rule_id=None,
        rate=Decimal("0.1000"),
        tax_included_in_price=True,
        tax_type="sales",
    )
    amount, base = line_tax_amount(
        gross_amount=Decimal("110.00"),
        discount_amount=Decimal("0.00"),
        tax=tax,
    )
    assert base == Decimal("100.00")
    assert amount == Decimal("10.00")


def test_a_zero_rate_contributes_no_tax() -> None:
    """An empty tax table resolves to zero tax, which is a valid config."""
    tax = ResolvedTax(
        rule_id=None,
        rate=Decimal("0.0000"),
        tax_included_in_price=False,
        tax_type="sales",
    )
    amount, base = line_tax_amount(
        gross_amount=Decimal("125.00"),
        discount_amount=Decimal("0.00"),
        tax=tax,
    )
    assert amount == Decimal("0.00")
    assert base == Decimal("125.00")


def test_the_tax_base_is_the_price_after_the_discount() -> None:
    """The discount comes off before the tax (spec §5.5)."""
    tax = ResolvedTax(
        rule_id=None,
        rate=Decimal("0.0500"),
        tax_included_in_price=False,
        tax_type="sales",
    )
    _amount, base = line_tax_amount(
        gross_amount=Decimal("100.00"),
        discount_amount=Decimal("10.00"),
        tax=tax,
    )
    assert base == Decimal("90.00")


# --- the rounding -------------------------------------------------------------


def test_the_rounding_adjustment_is_the_difference_from_the_original() -> None:
    """The receipt shows the adjustment, so the customer can reconcile it."""
    rounded, adjustment = apply_rounding(
        Decimal("112.53"), pricing_service.ROUNDING_RULE_NEAREST_0_05
    )
    assert rounded == Decimal("112.55")
    assert adjustment == Decimal("0.02")


def test_the_rounding_adjustment_may_be_negative() -> None:
    """Rounding down is still an adjustment, and it is recorded."""
    rounded, adjustment = apply_rounding(
        Decimal("112.51"), pricing_service.ROUNDING_RULE_NEAREST_0_05
    )
    assert rounded == Decimal("112.50")
    assert adjustment == Decimal("-0.01")


def test_no_rounding_leaves_the_amount_alone() -> None:
    """The `none` rule does not guess a rounding the shop did not ask for."""
    rounded, adjustment = apply_rounding(
        Decimal("112.53"), pricing_service.ROUNDING_RULE_NONE
    )
    assert rounded == Decimal("112.53")
    assert adjustment == Decimal("0.00")


def test_an_unknown_rounding_rule_leaves_the_amount_alone() -> None:
    """An unknown rule is not silently treated as the nearest cent."""
    rounded, adjustment = apply_rounding(Decimal("112.537"), "nearest_0.07")
    assert rounded == Decimal("112.54")
    assert adjustment == Decimal("0.00")


def test_the_rounding_is_applied_once_at_the_defined_point() -> None:
    """Rounding a rounded amount is a different number."""
    once, _ = apply_rounding(Decimal("112.53"), "nearest_0.05")
    twice, _ = apply_rounding(once, "nearest_0.05")
    assert once == Decimal("112.55")
    assert twice == Decimal("112.55")


# --- the customer group discount ----------------------------------------------


class _Group:
    """A stand-in for a customer group, for the pure discount helpers."""

    def __init__(self, discount: str, cap: str) -> None:
        self.discount_percent = Decimal(discount)
        self.max_discount_percent = Decimal(cap)


def test_a_group_discount_is_a_customer_benefit() -> None:
    """The group's own discount applies to everyone who can sell."""
    assert pricing_service.group_discount_percent(
        _Group("5.0000", "10.0000")
    ) == Decimal("5.0000")


def test_a_group_discount_is_capped_by_its_own_cap() -> None:
    """A group whose cap is lower than its discount still only gets the cap."""
    assert pricing_service.group_discount_percent(
        _Group("15.0000", "10.0000")
    ) == Decimal("10.0000")


def test_no_group_means_no_discount() -> None:
    """A walk-in pays the shelf price."""
    assert pricing_service.group_discount_percent(None) == Decimal("0.0000")
    assert pricing_service.group_discount_cap(None) == Decimal("0.0000")


def test_the_group_cap_is_the_ceiling_a_cashier_may_not_exceed() -> None:
    """DEC-6: the group's cap binds everyone until the pilot sets a maximum."""
    assert pricing_service.group_discount_cap(_Group("5.0000", "10.0000")) == Decimal(
        "10.0000"
    )
