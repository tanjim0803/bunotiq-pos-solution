"""The tax rules.

The tax configuration was the one screen that had **no endpoint** — the
table existed, `pricing_service` read it internally, and the frontend
said so instead of showing a list. These tests hold the new endpoints to
the rules the table and DEC-7 already implied.

The rules under test:

- **The rate is a ratio, and it is a string.** `0.1500` is 15%, at the
  column's own scale (`NUMERIC(7,4)`). A rate of `15` is refused — it
  reads as 15% but would be stored as 1500%, and that is the single most
  likely way to get a tax figure wrong.

- **The code is unique among the _active_ rules.** The table's partial
  unique index only covers the active rules, so a deactivated rule
  **releases** its code and the shop may use it again.

- **Exactly one rule is the default at a time.** Setting a new default
  demotes the old one in the same transaction, so `pricing_service`'s
  resolution can never find two defaults or none.

- **A rule is deactivated, never deleted.** `sale_items.tax_rule_id`
  points at it and the receipt's tax snapshot must keep its reference.
  Deleting a referenced rule is refused.

- **The rate is provisional.** DEC-7 leaves it pending the pilot
  pharmacy, so nothing invents one: an empty table resolves every sale
  to zero tax, and `pricing_service` picks up a newly created default
  on the next sale.

- **Reading and writing both need `settings.general_settings`**, and
  every write needs the CSRF token.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.database.session import AsyncSessionLocal
from app.models.medicines import Medicine
from app.models.units import Unit


def _today() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


async def _seed_medicine() -> str:
    """Create a medicine, and return its id."""
    async with AsyncSessionLocal() as session:
        units = {
            row.code: row.id
            for row in (await session.execute(select(Unit))).scalars().all()
        }
        medicine = Medicine(
            medicine_code=f"MED-T{uuid.uuid4().hex[:6].upper()}",
            name=f"Tax{uuid.uuid4().hex[:8]} 500mg",
            generic_name="Paracetamol",
            base_unit_id=units["PCS"],
            sale_unit_id=units["BOX"],
            pack_size=20,
            default_purchase_price=8.20,
            default_selling_price=12.50,
            default_mrp=15.00,
            reorder_level="10",
        )
        session.add(medicine)
        await session.commit()
        return str(medicine.id)


async def _create_rule(
    client,
    headers,
    *,
    code: str | None = None,
    name: str = "VAT",
    rate: str = "0.1500",
    tax_type: str = "sales",
    is_default: bool = False,
) -> dict:
    """Create a rule through the API, and return its body."""
    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": code or f"VAT-{uuid.uuid4().hex[:6].upper()}",
            "name": name,
            "rate": rate,
            "tax_type": tax_type,
            "is_default": is_default,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _deactivate(client, headers, rule_id: str) -> None:
    """Deactivate a rule through the API."""
    response = await client.patch(
        f"/api/v1/tax-rules/{rule_id}",
        json={"is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text


# --- the CRUD ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_rules_are_listed(owner_client):
    """The list is served, and it is a list even when it is empty.

    An empty `tax_rules` table is a **valid** configuration — DEC-7
    leaves the rate pending the pilot pharmacy — so an empty list is an
    answer, not a failure.
    """
    client, _headers = owner_client

    response = await client.get("/api/v1/tax-rules")
    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_a_rule_is_created(owner_client):
    """A rule is created and comes back."""
    client, headers = owner_client

    rule = await _create_rule(
        client, headers, code=f"VAT-{uuid.uuid4().hex[:6].upper()}"
    )

    assert rule["name"] == "VAT"
    assert rule["tax_type"] == "sales"
    assert rule["is_active"] is True
    assert rule["is_default"] is False


@pytest.mark.asyncio
async def test_a_rule_is_read_back(owner_client):
    """One rule is read by its id."""
    client, headers = owner_client

    created = await _create_rule(client, headers)

    response = await client.get(f"/api/v1/tax-rules/{created['id']}")
    assert response.status_code == 200, response.text
    assert response.json()["data"]["id"] == created["id"]


@pytest.mark.asyncio
async def test_a_rule_that_does_not_exist_is_a_404(owner_client):
    """A missing rule is a `404`, not an empty response."""
    client, _headers = owner_client

    response = await client.get(f"/api/v1/tax-rules/{uuid.uuid4()}")
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "tax_rule.not_found"


@pytest.mark.asyncio
async def test_a_rule_is_changed(owner_client):
    """A field that was sent is changed."""
    client, headers = owner_client

    created = await _create_rule(client, headers)

    response = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"name": "VAT 15%", "rate": "0.2000"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["name"] == "VAT 15%"
    assert data["rate"] == "0.2000"


@pytest.mark.asyncio
async def test_an_omitted_field_is_left_alone(owner_client):
    """A partial change does not clear the fields it did not mention.

    The rate is the shop's tax position. A `PATCH` that sent `null`
    for everything would zero it because somebody corrected a rule's
    name.
    """
    client, headers = owner_client

    created = await _create_rule(client, headers, rate="0.1500")

    await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"name": "Renamed"},
        headers=headers,
    )

    again = await client.get(f"/api/v1/tax-rules/{created['id']}")
    data = again.json()["data"]
    assert data["name"] == "Renamed"
    assert data["rate"] == "0.1500"
    assert data["tax_type"] == "sales"


@pytest.mark.asyncio
async def test_a_patch_that_sends_a_code_is_refused(owner_client):
    """The code is immutable, so a `PATCH` that sends one is a `422`.

    `TaxRuleUpdate` has **no `code` field at all**, so a request that
    carries one is refused at the edge rather than dropped. It was
    dropped before: the schema did not forbid unknown fields, the
    `PATCH` returned `200` as a no-op, and the client believed the code
    had changed when it had not — the "accepted and silently ignored"
    bug class, on the one field whose whole purpose is immutability.
    """
    client, headers = owner_client

    created = await _create_rule(client, headers, code="VAT-IMM")

    response = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"code": "VAT-CHANGED"},
        headers=headers,
    )
    assert response.status_code == 422, response.text

    again = await client.get(f"/api/v1/tax-rules/{created['id']}")
    assert again.json()["data"]["code"] == "VAT-IMM"


@pytest.mark.asyncio
async def test_a_create_that_sends_an_unknown_field_is_refused(owner_client):
    """The same rule on the way in: an unknown field is a `422`."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": "VAT-EXTRA",
            "name": "VAT 15%",
            "rate": "0.1500",
            "not_a_field": "surprise",
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text


# --- the rate ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_rate_is_a_string(owner_client):
    """The rate travels as a string, at the column's own scale.

    A `Decimal` that becomes a JSON number becomes a float on the way to
    the client, and a float cannot hold every rate exactly.
    """
    client, headers = owner_client

    created = await _create_rule(client, headers, rate="0.1500")

    response = await client.get("/api/v1/tax-rules")
    rule = next(r for r in response.json() if r["id"] == created["id"])

    assert isinstance(rule["rate"], str)
    assert rule["rate"] == "0.1500"


@pytest.mark.asyncio
async def test_a_rate_that_is_not_a_ratio_is_refused(owner_client):
    """`15` is refused: it reads as 15% but would be stored as 1500%.

    The table's `CHECK` allows `0 <= rate <= 1`, and the API refuses it
    at the edge with a message that names the field.
    """
    client, headers = owner_client

    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": f"BAD-{uuid.uuid4().hex[:6].upper()}",
            "name": "Bad rate",
            "rate": "15",
            "tax_type": "sales",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_negative_rate_is_refused(owner_client):
    """A negative rate is refused."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": f"NEG-{uuid.uuid4().hex[:6].upper()}",
            "name": "Negative rate",
            "rate": "-0.1000",
            "tax_type": "sales",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_an_unknown_tax_type_is_refused(owner_client):
    """`tax_type` is a closed set, matching the table's `CHECK`.

    An unknown type is refused at the boundary rather than written and
    discovered by the next sale.
    """
    client, headers = owner_client

    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": f"ODD-{uuid.uuid4().hex[:6].upper()}",
            "name": "Odd type",
            "rate": "0.1500",
            "tax_type": "withholding",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_tax_types_the_table_allows_are_accepted(owner_client):
    """All three of the table's types are accepted."""
    client, headers = owner_client

    for tax_type in ("sales", "exempt", "purchase"):
        created = await _create_rule(
            client,
            headers,
            code=f"T-{tax_type}-{uuid.uuid4().hex[:4].upper()}",
            tax_type=tax_type,
        )
        assert created["tax_type"] == tax_type


# --- the code ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_active_rule_holds_its_code(owner_client):
    """A second active rule with the same code is refused."""
    client, headers = owner_client

    code = f"VAT-{uuid.uuid4().hex[:6].upper()}"
    await _create_rule(client, headers, code=code)

    response = await client.post(
        "/api/v1/tax-rules",
        json={"code": code, "name": "Duplicate", "rate": "0.1000"},
        headers=headers,
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "tax_rule.code_taken"


@pytest.mark.asyncio
async def test_a_deactivated_rule_releases_its_code(owner_client):
    """A retired rule frees its code, and the code may be used again.

    The table's partial unique index only covers the **active** rules.
    That is what lets a shop retire `VAT-15` and use the code for a
    different rule later, without the history of the old one being
    disturbed.
    """
    client, headers = owner_client

    code = f"VAT-{uuid.uuid4().hex[:6].upper()}"
    first = await _create_rule(client, headers, code=code, rate="0.1500")

    # Retire it.
    retired = await client.patch(
        f"/api/v1/tax-rules/{first['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert retired.status_code == 200, retired.text
    assert retired.json()["data"]["is_active"] is False

    # The code is free again.
    second = await _create_rule(client, headers, code=code, rate="0.1000")
    assert second["code"] == code
    assert second["id"] != first["id"]


@pytest.mark.asyncio
async def test_the_code_is_normalised_to_upper_case(owner_client):
    """`vat-15` and `VAT-15` are the same code."""
    client, headers = owner_client

    created = await _create_rule(client, headers, code=f"vat-{uuid.uuid4().hex[:6]}")
    assert created["code"] == created["code"].upper()


# --- the default -------------------------------------------------------------


@pytest.mark.asyncio
async def test_there_is_exactly_one_default(owner_client):
    """Setting a new default demotes the old one, in the same transaction.

    `pricing_service` resolves the default, and it must never find two
    defaults or none.
    """
    client, headers = owner_client

    first = await _create_rule(
        client,
        headers,
        code=f"D1-{uuid.uuid4().hex[:6].upper()}",
        is_default=True,
    )
    second = await _create_rule(
        client,
        headers,
        code=f"D2-{uuid.uuid4().hex[:6].upper()}",
        is_default=True,
    )

    assert first["is_default"] is True
    assert second["is_default"] is True

    # The first one was demoted.
    again = await client.get(f"/api/v1/tax-rules/{first['id']}")
    assert again.json()["data"]["is_default"] is False


@pytest.mark.asyncio
async def test_a_default_can_be_moved_with_a_patch(owner_client):
    """Moving the default demotes the old one."""
    client, headers = owner_client

    first = await _create_rule(
        client,
        headers,
        code=f"D1-{uuid.uuid4().hex[:6].upper()}",
        is_default=True,
    )
    second = await _create_rule(
        client,
        headers,
        code=f"D2-{uuid.uuid4().hex[:6].upper()}",
    )

    response = await client.patch(
        f"/api/v1/tax-rules/{second['id']}",
        json={"is_default": True},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["is_default"] is True

    again = await client.get(f"/api/v1/tax-rules/{first['id']}")
    assert again.json()["data"]["is_default"] is False


@pytest.mark.asyncio
async def test_the_default_is_per_tax_type(owner_client):
    """A shop may have a default sales rule and a default purchase rule.

    They are defaults of **different types**, so neither demotes the
    other.
    """
    client, headers = owner_client

    sales = await _create_rule(
        client,
        headers,
        code=f"S-{uuid.uuid4().hex[:6].upper()}",
        tax_type="sales",
        is_default=True,
    )
    purchase = await _create_rule(
        client,
        headers,
        code=f"P-{uuid.uuid4().hex[:6].upper()}",
        tax_type="purchase",
        is_default=True,
    )

    assert sales["is_default"] is True
    assert purchase["is_default"] is True


# --- deactivation, not deletion ----------------------------------------------


@pytest.mark.asyncio
async def test_a_rule_is_deactivated_not_deleted(owner_client):
    """A rule that has been used on a sale is deactivated, never deleted.

    `sale_items.tax_rule_id` points at it and the receipt's tax
    snapshot must keep its reference: a receipt printed last month must
    still be able to say which rule priced it.
    """
    client, headers = owner_client

    created = await _create_rule(client, headers)

    response = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["is_active"] is False

    # It is still there — deactivated, not gone.
    again = await client.get(f"/api/v1/tax-rules/{created['id']}")
    assert again.status_code == 200, again.text
    assert again.json()["data"]["is_active"] is False


@pytest.mark.asyncio
async def test_the_default_cannot_be_deactivated(owner_client):
    """Retiring the default is refused.

    It would leave the shop with no default at all, and the next sale
    would resolve no tax without anybody having decided that.
    """
    client, headers = owner_client

    created = await _create_rule(
        client,
        headers,
        code=f"D-{uuid.uuid4().hex[:6].upper()}",
        is_default=True,
    )

    response = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"is_active": False},
        headers=headers,
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "tax_rule.is_default"


@pytest.mark.asyncio
async def test_an_unused_rule_can_be_deleted(owner_client):
    """A rule that has never been used on a sale may be deleted."""
    client, headers = owner_client

    created = await _create_rule(client, headers)

    response = await client.delete(
        f"/api/v1/tax-rules/{created['id']}", headers=headers
    )
    assert response.status_code == 204, response.text

    again = await client.get(f"/api/v1/tax-rules/{created['id']}")
    assert again.status_code == 404, again.text


@pytest.mark.asyncio
async def test_a_referenced_rule_cannot_be_deleted(owner_client):
    """A rule a sale points at is refused, and is deactivated instead.

    The `sale_items.tax_rule_id` column points at it, so a delete would
    leave the sale line pointing at nothing and the receipt would lose
    the rule that priced it.
    """
    from tests.finance_fixtures import owner_id
    from tests.pos_fixtures import default_location_id, seed_batch, unit_ids

    from app.models.sale_items import SaleItem
    from app.models.sales import Sale

    client, headers = owner_client

    created = await _create_rule(client, headers)

    # Stand in for a sale that used the rule.
    medicine_id = await _seed_medicine()
    batch_id = await seed_batch(medicine_id)
    units = await unit_ids()

    async with AsyncSessionLocal() as session:
        sale = Sale(
            sale_number=f"TAX-T-{uuid.uuid4().hex[:10].upper()}",
            status="posted",
            payment_status="paid",
            grand_total=Decimal("12.50"),
            subtotal=Decimal("12.50"),
            line_discount_total=Decimal("0"),
            invoice_discount_amount=Decimal("0"),
            tax_total=Decimal("1.88"),
            rounding_amount=Decimal("0"),
            paid_amount=Decimal("12.50"),
            balance_due=Decimal("0"),
            location_id=await default_location_id(),
            posted_at=datetime.now(UTC),
            created_by=await owner_id(),
        )
        session.add(sale)
        await session.flush()

        session.add(
            SaleItem(
                sale_id=sale.id,
                medicine_id=uuid.UUID(medicine_id),
                batch_id=uuid.UUID(batch_id),
                unit_id=uuid.UUID(units["BOX"]),
                quantity=Decimal("1.000"),
                unit_price=Decimal("12.50"),
                unit_cost_snapshot=Decimal("8.20"),
                discount_percent=Decimal("0"),
                discount_amount=Decimal("0"),
                tax_rule_id=uuid.UUID(created["id"]),
                tax_rate_snapshot=Decimal("0.1500"),
                tax_amount=Decimal("1.88"),
                line_total=Decimal("14.38"),
                medicine_name_snapshot="Tax Probe 500mg",
                generic_name_snapshot="Probe",
                batch_number_snapshot="B-1",
                expiry_date_snapshot=_today() + timedelta(days=200),
                manufacturer_snapshot="Probe",
                unit_name_snapshot="Box",
                is_prescription_item=False,
                line_index=0,
            )
        )
        await session.commit()

    response = await client.delete(
        f"/api/v1/tax-rules/{created['id']}", headers=headers
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "tax_rule.in_use"

    # The rule is still there, so the sale line still points at it.
    again = await client.get(f"/api/v1/tax-rules/{created['id']}")
    assert again.status_code == 200, again.text


# --- the pricing service picks it up -----------------------------------------


@pytest.mark.asyncio
async def test_pricing_picks_up_a_newly_created_default(owner_client):
    """A new default is the rule the next sale is priced with.

    The tax rate is **configuration, never a constant** (DEC-7): the
    rule the shop configures is the rule the server applies, with no
    restart and no code change.
    """
    from app.services import pricing_service

    client, headers = owner_client

    medicine_id = await _seed_medicine()

    await _create_rule(
        client,
        headers,
        code=f"VAT-{uuid.uuid4().hex[:6].upper()}",
        rate="0.1500",
        is_default=True,
    )

    async with AsyncSessionLocal() as session:
        medicine = (
            await session.execute(
                select(Medicine).where(Medicine.id == uuid.UUID(medicine_id))
            )
        ).scalar_one()

        resolved = await pricing_service.resolve_tax(session, medicine, _today())

    assert resolved.rule_id is not None
    assert resolved.rate == Decimal("0.1500")
    assert resolved.tax_type == "sales"


@pytest.mark.asyncio
async def test_a_deactivated_rule_stops_applying(owner_client):
    """A retired rule is no longer the rule the server applies.

    The rule must stop being the default **first** — retiring the
    default is refused, because it would leave the shop with no default
    at all.
    """
    from app.services import pricing_service

    client, headers = owner_client

    medicine_id = await _seed_medicine()

    created = await _create_rule(
        client,
        headers,
        code=f"VAT-{uuid.uuid4().hex[:6].upper()}",
        rate="0.1500",
        is_default=True,
    )

    async with AsyncSessionLocal() as session:
        medicine = (
            await session.execute(
                select(Medicine).where(Medicine.id == uuid.UUID(medicine_id))
            )
        ).scalar_one()

        resolved = await pricing_service.resolve_tax(session, medicine, _today())
        assert resolved.rate == Decimal("0.1500")

    # Stop it being the default, then retire it.
    demoted = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"is_default": False},
        headers=headers,
    )
    assert demoted.status_code == 200, demoted.text

    retired = await client.patch(
        f"/api/v1/tax-rules/{created['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert retired.status_code == 200, retired.text

    async with AsyncSessionLocal() as session:
        medicine = (
            await session.execute(
                select(Medicine).where(Medicine.id == uuid.UUID(medicine_id))
            )
        ).scalar_one()

        resolved = await pricing_service.resolve_tax(session, medicine, _today())

    assert resolved.rate == Decimal("0.0000")


# --- the guards --------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_rules_need_the_permission(client):
    """A staff member without `settings.general_settings` is refused.

    The tax configuration changes every receipt in the shop, so it is
    the owner's decision — not the cashier's.
    """
    from httpx import ASGITransport, AsyncClient

    from app.core.passwords import hash_password
    from app.main import create_app
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"tax-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"no-tax-{uuid.uuid4().hex[:8]}",
            name="No Tax",
            description="Holds no permissions at all.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"NOTAX-{uuid.uuid4().hex[:8]}",
            full_name="Tax Nobody",
            email=email,
            password_hash=hash_password("Correct-Horse-9"),
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
            language="en",
            status="active",
            is_owner=False,
            two_factor_enabled=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=member.id,
            )
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as http_client:
        login = await http_client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Correct-Horse-9"},
        )
        assert login.status_code == 200, login.text

        read = await http_client.get("/api/v1/tax-rules")
        write = await http_client.post(
            "/api/v1/tax-rules",
            json={"code": "NOPE", "name": "No", "rate": "0.1000"},
        )

    assert read.status_code == 403, read.text
    assert write.status_code == 403, write.text
    assert read.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_write_without_the_csrf_token_is_refused(owner_client):
    """Every write needs the double-submit CSRF token."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/tax-rules",
        json={
            "code": f"NOCSRF-{uuid.uuid4().hex[:6].upper()}",
            "name": "No CSRF",
            "rate": "0.1000",
        },
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


@pytest.mark.asyncio
async def test_the_list_is_filtered(owner_client):
    """The list takes `is_active` and `tax_type` filters."""
    client, headers = owner_client

    code = f"FILT-{uuid.uuid4().hex[:6].upper()}"
    created = await _create_rule(client, headers, code=code, tax_type="purchase")

    matching = await client.get("/api/v1/tax-rules", params={"tax_type": "purchase"})
    assert matching.status_code == 200, matching.text
    assert any(r["id"] == created["id"] for r in matching.json())

    other = await client.get("/api/v1/tax-rules", params={"tax_type": "sales"})
    assert all(r["tax_type"] == "sales" for r in other.json())


@pytest.mark.asyncio
async def test_the_default_comes_first(owner_client):
    """The default is the rule the server applies, so it leads the list."""
    client, headers = owner_client

    await _create_rule(
        client,
        headers,
        code=f"DEF-{uuid.uuid4().hex[:6].upper()}",
        is_default=True,
    )

    response = await client.get("/api/v1/tax-rules")
    assert response.status_code == 200, response.text

    rules = response.json()
    if any(r["is_default"] for r in rules):
        assert rules[0]["is_default"] is True
