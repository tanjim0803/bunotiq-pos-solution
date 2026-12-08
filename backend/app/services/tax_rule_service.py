"""The tax rules — the shop's tax configuration.

The rules live in **one table**, and `pricing_service` resolves the
active rule from it when it prices a sale. This module is the only
thing that writes to that table.

Four rules govern it, and each of them exists because the alternative
loses money or loses the receipt:

- **The code is unique among the _active_ rules.** The table's partial
  unique index (`uq_tax_rules_one_code`) makes it so. A **deactivated**
  rule **releases** its code, so the shop can retire `VAT-15` and use
  `VAT-15` again for a different rule later — and the history of the
  old one stays intact.

- **Exactly one rule is the default at a time.** Setting a new default
  demotes the old one **in the same transaction**, so
  `pricing_service`'s resolution can never find two defaults or none.
  The default is per `tax_type`: a shop may have one default sales rule
  and one default purchase rule, and each is the default of its own
  type.

- **A rule is deactivated, never deleted.** `sale_items.tax_rule_id`
  points at it and the receipt's tax snapshot must keep its reference:
  a receipt printed in March must still be able to say which rule
  priced it, years later. A rule that has been used on a sale is
  therefore retired with `is_active = false`, and a delete of a
  referenced rule is **refused**.

- **The rate is a ratio and the rate is provisional.** `0.1500` is 15%,
  at the column's own scale (`NUMERIC(7,4)`). DEC-7 leaves the rate
  pending the pilot pharmacy, so nothing here invents one: an empty
  table resolves every sale to zero tax, which is a valid, tested
  configuration.
"""

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.sale_items import SaleItem
from app.models.tax_rules import TaxRule
from app.services import pricing_service

#: The tax types a rule may carry — the table's `CHECK` allows exactly
#: these three.
TAX_TYPES: tuple[str, ...] = ("sales", "exempt", "purchase")

#: The type a rule carries when the client does not name one.
DEFAULT_TAX_TYPE = "sales"


def _parse_rate(value: Any, field: str = "rate") -> Decimal:
    """A rate from a request field, checked against its range.

    The wire format is a **string**, because a JSON number becomes a
    float on the way to the client and a float cannot hold every rate
    exactly.

    The range is the table's own `CHECK`: `0 <= rate <= 1`. A rate of
    `15` is refused, because it reads as 15% but would be stored as
    1500% — the single most likely way to get a tax figure wrong.
    """
    if value is None:
        return pricing_service.rate(None)

    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            "The rate is not a valid number.",
            params={"field": field},
        ) from exc

    if parsed < 0 or parsed > 1:
        raise ApiError(
            "validation.failed",
            "The rate must be between 0 and 1 — 0.1500 is 15%.",
            params={"field": field},
        )

    return pricing_service.rate(parsed)


def tax_rule_payload(rule: TaxRule) -> dict[str, Any]:
    """One rule, as the wire sees it.

    The rate is a **string** at the column's scale, like every other
    money and rate figure in the system.
    """
    return {
        "id": rule.id,
        "code": rule.code,
        "name": rule.name,
        "rate": pricing_service.rate_str(rule.rate),
        "tax_type": rule.tax_type,
        "tax_included_in_price": rule.tax_included_in_price,
        "applies_to_medicine_category_id": rule.applies_to_medicine_category_id,
        "is_default": rule.is_default,
        "is_active": rule.is_active,
        "effective_from": rule.effective_from.isoformat()
        if rule.effective_from
        else None,
        "effective_to": rule.effective_to.isoformat() if rule.effective_to else None,
        "created_by": rule.created_by,
        "created_at": rule.created_at.isoformat(),
        "updated_at": rule.updated_at.isoformat(),
    }


async def list_tax_rules(
    session: AsyncSession,
    *,
    is_active: bool | None = None,
    tax_type: str | None = None,
    code: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The tax rules, the default first.

    Returns the page of payloads and the total row count.

    The **default comes first** because that is the rule the server
    applies, and a list that buries it under the alphabetically-first
    code makes the operator hunt for the one that matters.
    """
    query = select(TaxRule)

    if is_active is not None:
        query = query.where(TaxRule.is_active.is_(is_active))
    if tax_type:
        query = query.where(TaxRule.tax_type == tax_type)
    if code:
        query = query.where(TaxRule.code == code.strip().upper())

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(
            TaxRule.is_default.desc(),
            TaxRule.is_active.desc(),
            TaxRule.code,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    rules = list(result.scalars().all())
    return [tax_rule_payload(rule) for rule in rules], int(total or 0)


async def get_tax_rule(session: AsyncSession, rule_id: uuid.UUID) -> TaxRule:
    """One tax rule, or `404 tax_rule.not_found`."""
    rule = (
        await session.execute(select(TaxRule).where(TaxRule.id == rule_id))
    ).scalar_one_or_none()

    if rule is None:
        raise ApiError(
            "tax_rule.not_found",
            "That tax rule does not exist.",
            params={"tax_rule_id": str(rule_id)},
        )

    return rule


async def get_default_tax_rule(
    session: AsyncSession,
    tax_type: str = DEFAULT_TAX_TYPE,
) -> TaxRule | None:
    """The default rule for a tax type, when one is set."""
    return (
        await session.execute(
            select(TaxRule).where(
                TaxRule.is_default.is_(True),
                TaxRule.tax_type == tax_type,
                TaxRule.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()


async def _code_is_taken(
    session: AsyncSession,
    code: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    """Whether an **active** rule already holds a code.

    A deactivated rule does **not** count: the table's partial unique
    index only covers the active rules, so a retired rule releases its
    code and the shop may use it again.
    """
    query = select(TaxRule.id).where(
        TaxRule.code == code,
        TaxRule.is_active.is_(True),
    )
    if exclude_id is not None:
        query = query.where(TaxRule.id != exclude_id)

    return (await session.execute(query)).first() is not None


async def create_tax_rule(
    session: AsyncSession,
    *,
    code: str,
    name: str,
    rate: Any,
    tax_type: str = DEFAULT_TAX_TYPE,
    tax_included_in_price: bool = False,
    applies_to_medicine_category_id: str | None = None,
    is_default: bool = False,
    effective_from: Any = None,
    effective_to: Any = None,
    created_by: uuid.UUID | None = None,
) -> TaxRule:
    """Create a tax rule.

    Two rules are enforced here rather than left to the database,
    because the database would reject them with a generic error the
    frontend cannot render:

    - **The code is unique among the active rules.** A second rule
      with the same code is `409 tax_rule.code_taken`.
    - **Exactly one default per type.** Creating a rule as the default
      **demotes** the previous default in the same transaction, rather
      than refusing the create — the shop is changing which rule
      applies, and refusing would leave it with the old one while the
      operator believed they had changed it.

    The **effective window** is checked here as well as by the table's
    `CHECK`, so the error names the field instead of arriving as a
    constraint violation.
    """
    if tax_type not in TAX_TYPES:
        raise ApiError(
            "validation.failed",
            "The tax type is not one of the allowed values.",
            params={"field": "tax_type", "allowed": list(TAX_TYPES)},
        )

    normalised_code = code.strip().upper()
    parsed_rate = _parse_rate(rate)

    if await _code_is_taken(session, normalised_code):
        raise ApiError(
            "tax_rule.code_taken",
            "An active tax rule already uses that code.",
            params={"code": normalised_code},
        )

    if (
        effective_from is not None
        and effective_to is not None
        and effective_to < effective_from
    ):
        raise ApiError(
            "validation.failed",
            "The end of the effective window cannot be before its start.",
            params={"field": "effective_to"},
        )

    if is_default:
        await _demote_default(session, tax_type)

    rule = TaxRule(
        code=normalised_code,
        name=name.strip(),
        rate=parsed_rate,
        tax_type=tax_type,
        tax_included_in_price=tax_included_in_price,
        applies_to_medicine_category_id=applies_to_medicine_category_id,
        is_default=is_default,
        is_active=True,
        effective_from=effective_from,
        effective_to=effective_to,
        created_by=created_by,
    )
    session.add(rule)
    await session.flush()
    # The timestamps come from server defaults, so the ORM has to fetch them.
    await session.refresh(rule)
    return rule


async def update_tax_rule(
    session: AsyncSession,
    rule: TaxRule,
    *,
    name: str | None = None,
    rate: Any = None,
    tax_type: str | None = None,
    tax_included_in_price: bool | None = None,
    applies_to_medicine_category_id: str | None = None,
    is_default: bool | None = None,
    is_active: bool | None = None,
    effective_from: Any = None,
    effective_to: Any = None,
) -> TaxRule:
    """Change a tax rule.

    The rule's **code is not editable**. It is the key the shop's own
    vocabulary is built on — `VAT-15` appears on receipts and on
    paperwork — and a rule whose code changed underneath the history
    would make the history unreadable. A rule with the wrong code is
    retired and a new one created.
    """
    if tax_type is not None and tax_type not in TAX_TYPES:
        raise ApiError(
            "validation.failed",
            "The tax type is not one of the allowed values.",
            params={"field": "tax_type", "allowed": list(TAX_TYPES)},
        )

    if name is not None:
        rule.name = name.strip()

    if rate is not None:
        rule.rate = _parse_rate(rate)

    if tax_type is not None:
        rule.tax_type = tax_type

    if tax_included_in_price is not None:
        rule.tax_included_in_price = tax_included_in_price

    if applies_to_medicine_category_id is not None:
        rule.applies_to_medicine_category_id = applies_to_medicine_category_id

    if effective_from is not None:
        rule.effective_from = effective_from
    if effective_to is not None:
        rule.effective_to = effective_to

    if (
        rule.effective_from is not None
        and rule.effective_to is not None
        and rule.effective_to < rule.effective_from
    ):
        raise ApiError(
            "validation.failed",
            "The end of the effective window cannot be before its start.",
            params={"field": "effective_to"},
        )

    if is_default is not None:
        if is_default:
            # Demote the current default of the rule's type, so there is
            # never more than one. The demotion happens **before** the
            # rule is marked as the default, and in the same
            # transaction.
            await _demote_default(session, rule.tax_type, exclude_id=rule.id)
        else:
            rule.is_default = False

    if is_default:
        rule.is_default = True

    if is_active is not None and is_active != rule.is_active:
        if not is_active:
            # Retiring the rule. The **default** cannot simply be
            # retired — that would leave the shop with no default at
            # all, and the next sale would resolve no tax without
            # anybody having decided that.
            if rule.is_default:
                raise ApiError(
                    "tax_rule.is_default",
                    "This is the default rule. Make another rule the default before retiring this one.",
                    params={"tax_rule_id": str(rule.id), "code": rule.code},
                )
            rule.is_active = False
        else:
            # Reactivating a rule. Its **code** must be free again: the
            # partial unique index only covers the active rules, so
            # reactivating a rule whose code another active rule has
            # taken would fail at the database with a generic error.
            if await _code_is_taken(session, rule.code, exclude_id=rule.id):
                raise ApiError(
                    "tax_rule.code_taken",
                    "An active tax rule already uses that code.",
                    params={"code": rule.code},
                )
            rule.is_active = True

    await session.flush()
    # `updated_at` is a server-side `onupdate`, so the ORM expires it on
    # the UPDATE and would lazy-load it later — outside the greenlet,
    # which raises `MissingGreenlet`. Refresh here, while the session is
    # still usable, so the caller gets a fully populated row.
    await session.refresh(rule)
    return rule


async def _demote_default(
    session: AsyncSession,
    tax_type: str,
    *,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """Clear the default flag from every rule of a type that holds it."""
    query = update(TaxRule).where(
        TaxRule.is_default.is_(True),
        TaxRule.tax_type == tax_type,
    )
    if exclude_id is not None:
        query = query.where(TaxRule.id != exclude_id)

    await session.execute(query.values(is_default=False))


async def deactivate_tax_rule(
    session: AsyncSession,
    rule: TaxRule,
) -> TaxRule:
    """Retire a tax rule.

    A rule is **deactivated, never deleted**: `sale_items.tax_rule_id`
    points at it, and a receipt printed last month must still be able
    to say which rule priced it. Deactivating also **releases the
    code**, so the shop may use it again.

    A rule that is the default cannot simply be retired — that would
    leave the shop with no default at all, and the next sale would
    resolve no tax without anybody having decided that. Retiring the
    default is refused, and the operator is told to move the default
    first.
    """
    if rule.is_default:
        raise ApiError(
            "tax_rule.is_default",
            "This is the default rule. Make another rule the default before retiring this one.",
            params={"tax_rule_id": str(rule.id), "code": rule.code},
        )

    rule.is_active = False

    await session.flush()
    await session.refresh(rule)
    return rule


async def rule_is_referenced(session: AsyncSession, rule_id: uuid.UUID) -> bool:
    """Whether a rule has been used on a sale.

    A referenced rule cannot be deleted, because the sale line's
    `tax_rule_id` would be left pointing at nothing and the receipt
    would lose the rule that priced it.
    """
    return (
        await session.execute(
            select(SaleItem.id).where(SaleItem.tax_rule_id == rule_id).limit(1)
        )
    ).first() is not None


async def delete_tax_rule(session: AsyncSession, rule: TaxRule) -> None:
    """Delete a rule that has never been used on a sale.

    A rule that **has** been used is refused with `409
    tax_rule.in_use` — it is deactivated instead, so the receipts that
    reference it keep their reference.
    """
    if rule.is_default:
        raise ApiError(
            "tax_rule.is_default",
            "This is the default rule. Make another rule the default before deleting this one.",
            params={"tax_rule_id": str(rule.id), "code": rule.code},
        )

    if await rule_is_referenced(session, rule.id):
        raise ApiError(
            "tax_rule.in_use",
            "This rule has been used on a sale, so it cannot be deleted. Deactivate it instead.",
            params={"tax_rule_id": str(rule.id), "code": rule.code},
        )

    await session.delete(rule)
    await session.flush()
