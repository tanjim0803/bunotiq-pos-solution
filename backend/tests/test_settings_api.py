"""The business settings.

The settings are read by the till, the printer and the dashboard, and
they are changed on the Settings screen. The rules under test:

- **Reading the settings needs the permission.** A cashier may not
  read the shop's tax and invoice configuration.
- **Changing them needs the same permission.** The tax rate and the
  invoice format are the owner's decisions.
- **An omitted field is left alone.** A partial update that cleared
  everything would wipe the shop's name and its receipt footer.
- **Money is a string.** The rounding amount is a `Decimal` on the
  server and a string on the wire, so no float is ever involved.
"""

import uuid
from datetime import UTC, datetime

import pytest

from app.database.session import AsyncSessionLocal


@pytest.mark.asyncio
async def test_the_business_settings_are_served(owner_client):
    """The settings are read, with every field named."""
    client, _headers = owner_client

    response = await client.get("/api/v1/settings/business")
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["business_name"]
    assert data["currency_code"]
    assert data["invoice_prefix"]
    assert data["timezone"] == "Asia/Dhaka"


@pytest.mark.asyncio
async def test_the_money_fields_are_strings(owner_client):
    """The rounding amount is a string, not a number.

    A `Decimal` that becomes a JSON number becomes a float on the way
    to the client, and a float cannot hold every amount of money
    exactly.
    """
    client, _headers = owner_client

    response = await client.get("/api/v1/settings/business")
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert isinstance(data["rounding_amount"], str)
    assert isinstance(data["default_credit_limit"], str)


@pytest.mark.asyncio
async def test_a_change_is_applied(owner_client):
    """A field that was sent is changed."""
    client, headers = owner_client

    response = await client.put(
        "/api/v1/settings/business",
        json={"receipt_footer": "Thank you for your visit."},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["receipt_footer"] == "Thank you for your visit."

    # And it is still there on the next read.
    again = await client.get("/api/v1/settings/business")
    assert again.json()["data"]["receipt_footer"] == "Thank you for your visit."

    # Put it back, so the next test does not inherit it.
    await client.put(
        "/api/v1/settings/business",
        json={"receipt_footer": None},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_an_omitted_field_is_left_alone(owner_client):
    """A partial update does not clear the fields it did not mention.

    This is the one that matters: the receipt footer, the shop's name
    and the invoice format are all set once, by the owner, and a
    settings screen that sent the whole row on every save would wipe
    them the first time somebody changed the tax rate.
    """
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/business")).json()["data"]

    await client.put(
        "/api/v1/settings/business",
        json={"expiry_alert_days": 45},
        headers=headers,
    )

    after = (await client.get("/api/v1/settings/business")).json()["data"]

    assert after["expiry_alert_days"] == 45
    assert after["business_name"] == before["business_name"]
    assert after["invoice_prefix"] == before["invoice_prefix"]
    assert after["invoice_number_format"] == before["invoice_number_format"]
    assert after["rounding_rule"] == before["rounding_rule"]
    assert after["currency_code"] == before["currency_code"]


@pytest.mark.asyncio
async def test_the_paper_size_is_served_and_can_be_changed(owner_client):
    """The receipt's paper is the shop's decision, and it is saved.

    The paper is a property of the document — a 58 mm roll and an A4
    sheet are different receipts, not the same receipt scaled down — so
    it is a setting, not a client-side choice.
    """
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/business")).json()["data"]
    assert before["paper_size"] in ("thermal-80", "thermal-58", "a4", "letter")

    response = await client.put(
        "/api/v1/settings/business",
        json={"paper_size": "thermal-58"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["paper_size"] == "thermal-58"

    again = (await client.get("/api/v1/settings/business")).json()["data"]
    assert again["paper_size"] == "thermal-58"

    # Put it back, so the next test does not inherit it.
    await client.put(
        "/api/v1/settings/business",
        json={"paper_size": before["paper_size"]},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_a_paper_size_that_does_not_exist_is_refused(owner_client):
    """The database constrains the paper size, and so does the API.

    A receipt cannot be laid out for a paper that does not exist, so a
    bad value is refused at the boundary rather than being written and
    discovered at the printer.
    """
    client, headers = owner_client

    response = await client.put(
        "/api/v1/settings/business",
        json={"paper_size": "thermal-42"},
        headers=headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_the_receipt_toggles_are_served_and_can_be_changed(owner_client):
    """The Invoice Settings toggles are the shop's, and they are saved."""
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/business")).json()["data"]
    for field in (
        "receipt_show_logo",
        "receipt_show_tax_breakdown",
        "receipt_show_discount_lines",
        "receipt_show_signature",
        "receipt_auto_print",
    ):
        assert isinstance(before[field], bool), field

    response = await client.put(
        "/api/v1/settings/business",
        json={
            "receipt_show_logo": True,
            "receipt_show_tax_breakdown": False,
            "receipt_show_discount_lines": False,
            "receipt_show_signature": True,
            "receipt_auto_print": True,
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["receipt_show_logo"] is True
    assert data["receipt_show_tax_breakdown"] is False
    assert data["receipt_show_discount_lines"] is False
    assert data["receipt_show_signature"] is True
    assert data["receipt_auto_print"] is True

    # Put them back, so the next test does not inherit them.
    await client.put(
        "/api/v1/settings/business",
        json={
            "receipt_show_logo": before["receipt_show_logo"],
            "receipt_show_tax_breakdown": before["receipt_show_tax_breakdown"],
            "receipt_show_discount_lines": before["receipt_show_discount_lines"],
            "receipt_show_signature": before["receipt_show_signature"],
            "receipt_auto_print": before["receipt_auto_print"],
        },
        headers=headers,
    )


@pytest.mark.asyncio
async def test_the_settings_need_the_permission(client):
    """A staff member without the permission is refused.

    The settings carry the shop's tax configuration and its invoice
    format — the owner's decisions, not the cashier's.
    """
    from httpx import ASGITransport, AsyncClient

    from app.core.passwords import hash_password
    from app.main import create_app
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"settings-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"no-settings-{uuid.uuid4().hex[:8]}",
            name="No Settings",
            description="Holds no permissions at all.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"NOSET-{uuid.uuid4().hex[:8]}",
            full_name="Settings Nobody",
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

        read = await http_client.get("/api/v1/settings/business")
        write = await http_client.put(
            "/api/v1/settings/business",
            json={"business_name": "Not My Shop"},
        )

    assert read.status_code == 403, read.text
    assert write.status_code == 403, write.text
    assert read.json()["error"]["code"] == "permission.denied"
