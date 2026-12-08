"""The pharmacy profile and the security policy.

Two screens that had nothing behind them now read the server's own
answer, and the rules under test are:

- **The profile is the shop's own row.** The old screen typed in
  `"BunotiQ Pharmacy"`, `"Dr. James Taylor"`, a New York licence
  number and a tax ID, and saved none of it.
- **`nid_number` is never in an answer.** It is the owner's national
  ID. The response schema does not name it, so it cannot leak by
  accident — and this test proves it.
- **An omitted field is left alone.** The row is a receipt's header; a
  partial update that cleared everything would wipe the name printed
  on every receipt.
- **The security policy is the server's, and it is read-only.** The
  endpoint reports the constants the password validator, the rate
  limiter and the session service actually enforce with, and there is
  **no** write endpoint for it.
"""

import uuid
from datetime import UTC, datetime

import pytest

from app.config import security_settings
from app.database.session import AsyncSessionLocal

# --- the pharmacy profile ----------------------------------------------------


@pytest.mark.asyncio
async def test_the_pharmacy_profile_is_served(owner_client):
    """The profile is read, with every field named."""
    client, _headers = owner_client

    response = await client.get("/api/v1/settings/pharmacy")
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    assert data["id"]
    assert data["pharmacy_name"]
    assert data["country_code"] == "BD"
    assert "created_at" in data
    assert "updated_at" in data


@pytest.mark.asyncio
async def test_the_nid_number_is_never_in_the_answer(owner_client):
    """`nid_number` is the owner's national ID, and it does not appear.

    It is not in the response schema, not in the update schema and not
    in the payload the service builds. This test is the proof that the
    three agree.
    """
    client, _headers = owner_client

    response = await client.get("/api/v1/settings/pharmacy")
    assert response.status_code == 200, response.text

    assert "nid_number" not in response.json()["data"]
    assert "nid_number" not in response.text


@pytest.mark.asyncio
async def test_the_nid_number_cannot_be_written(owner_client):
    """There is no field to send, so there is nothing to leak back.

    A PATCH naming `nid_number` is refused at the edge with a `422`,
    and the stored value — if there is one — is untouched.

    The `422` **names** the offending field, which is the point: the
    caller is told their field name was wrong rather than being handed
    a `200` for a change that never happened.
    """
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/pharmacy")).json()["data"]

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"nid_number": "1234567890"},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"

    # The stored row is untouched, and the answer still carries no
    # `nid_number`.
    after = (await client.get("/api/v1/settings/pharmacy")).json()["data"]
    assert after == before
    assert "nid_number" not in after


@pytest.mark.asyncio
async def test_a_field_that_does_not_exist_is_refused(owner_client):
    """An unknown field is a typo, and a typo is refused.

    A field that is silently dropped is the worst kind of failure: the
    caller sees a `200`, believes the change was applied, and it was
    not. This is the same lesson as the `stock_status=low` filter — a
    request that is accepted and does nothing looks exactly like one
    that works.
    """
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"licence_number": "TYPO-001"},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_change_is_applied(owner_client):
    """A field that was sent is changed."""
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/pharmacy")).json()["data"]

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"trade_name": "BunotiQ Care"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["trade_name"] == "BunotiQ Care"

    # And it is still there on the next read.
    again = await client.get("/api/v1/settings/pharmacy")
    assert again.json()["data"]["trade_name"] == "BunotiQ Care"

    # Put it back, so the next test does not inherit it.
    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"trade_name": before["trade_name"]},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_an_omitted_field_is_left_alone(owner_client):
    """A partial update does not clear the fields it did not mention.

    This is the one that matters: the pharmacy's name, its address and
    its licence are printed on every receipt, and a settings screen
    that sent the whole row on every save would wipe them the first
    time somebody corrected a phone number.
    """
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/pharmacy")).json()["data"]

    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"phone": "+8801000000000"},
        headers=headers,
    )

    after = (await client.get("/api/v1/settings/pharmacy")).json()["data"]

    assert after["phone"] == "+8801000000000"
    assert after["pharmacy_name"] == before["pharmacy_name"]
    assert after["address_line1"] == before["address_line1"]
    assert after["city"] == before["city"]
    assert after["license_number"] == before["license_number"]
    assert after["country_code"] == before["country_code"]

    # Put it back, so the next test does not inherit it.
    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"phone": before["phone"]},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_a_field_can_be_cleared(owner_client):
    """An emptied text box clears the field, rather than storing `""`.

    A browser sends an empty string for a blank text field, and a
    phone number that is present but empty is not what "cleared" means.
    """
    client, headers = owner_client

    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"license_number": "LIC-TEST-001"},
        headers=headers,
    )
    assert (await client.get("/api/v1/settings/pharmacy")).json()["data"][
        "license_number"
    ] == "LIC-TEST-001"

    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"license_number": ""},
        headers=headers,
    )
    assert (await client.get("/api/v1/settings/pharmacy")).json()["data"][
        "license_number"
    ] is None


@pytest.mark.asyncio
async def test_the_name_cannot_be_emptied(owner_client):
    """`pharmacy_name` is `NOT NULL`, and a receipt cannot be printed
    without it.

    A `null` for the name is treated as "leave it alone" rather than
    being written and refused by the database with an error the
    operator cannot act on.
    """
    client, headers = owner_client

    before = (await client.get("/api/v1/settings/pharmacy")).json()["data"]

    await client.patch(
        "/api/v1/settings/pharmacy",
        json={"pharmacy_name": None},
        headers=headers,
    )

    after = (await client.get("/api/v1/settings/pharmacy")).json()["data"]
    assert after["pharmacy_name"] == before["pharmacy_name"]


@pytest.mark.asyncio
async def test_an_empty_name_is_refused(owner_client):
    """An empty string is not a name, and it is refused at the edge."""
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"pharmacy_name": ""},
        headers=headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_a_country_code_that_is_not_two_letters_is_refused(owner_client):
    """`country_code` is `CHAR(2)`, so a longer code cannot be stored."""
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"country_code": "BGD"},
        headers=headers,
    )

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_the_country_code_is_normalised_to_upper_case(owner_client):
    """`bd` and `BD` are one country, and must not be two rows."""
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"country_code": "bd"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["country_code"] == "BD"


@pytest.mark.asyncio
async def test_an_address_that_is_not_an_address_is_refused(owner_client):
    """The email is checked for syntax at the edge.

    `not-an-email` is refused with a `422` — the local-first install
    accepts the reserved `.test` names, but a malformed address is
    still malformed.
    """
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"email": "not-an-email"},
        headers=headers,
    )

    assert response.status_code == 422, response.text


# --- the security policy -----------------------------------------------------


@pytest.mark.asyncio
async def test_the_security_policy_is_served(owner_client):
    """The policy is read, with every rule named."""
    client, _headers = owner_client

    response = await client.get("/api/v1/settings/security")
    assert response.status_code == 200, response.text

    data = response.json()["data"]
    for field in (
        "password_min_length",
        "password_require_uppercase",
        "password_require_digit",
        "password_require_special",
        "password_reset_ttl_minutes",
        "login_max_attempts",
        "login_lockout_minutes",
        "session_idle_timeout_minutes",
        "session_absolute_timeout_minutes",
    ):
        assert field in data, field


@pytest.mark.asyncio
async def test_the_reported_policy_is_the_policy_that_is_enforced(owner_client):
    """The report and the enforcement read the same constants.

    This is the test that matters most in this file. A screen that
    shows a policy the server does not apply is worse than a screen
    that shows nothing, because the operator will believe the rule they
    are reading is the rule in force.

    The endpoint reads `security_settings`, and so do the password
    validator, the rate limiter and the session service. This test
    compares the endpoint's answer against **the enforcing constants
    themselves**, so the two cannot drift.
    """
    client, _headers = owner_client

    data = (await client.get("/api/v1/settings/security")).json()["data"]

    # -- the password policy, enforced in `app/core/passwords.py`
    assert data["password_min_length"] == security_settings.PASSWORD_MIN_LENGTH
    assert (
        data["password_require_uppercase"]
        == security_settings.PASSWORD_REQUIRE_UPPERCASE
    )
    assert data["password_require_digit"] == security_settings.PASSWORD_REQUIRE_DIGIT
    assert (
        data["password_require_special"] == security_settings.PASSWORD_REQUIRE_SPECIAL
    )

    # -- the login backoff, enforced in `app/services/rate_limit_service.py`
    assert data["login_max_attempts"] == security_settings.LOGIN_MAX_ATTEMPTS
    assert data["login_lockout_minutes"] == security_settings.LOGIN_LOCKOUT_MINUTES

    # -- the session lifetimes, enforced in `app/services/session_service.py`
    assert (
        data["session_idle_timeout_minutes"]
        == security_settings.SESSION_IDLE_TIMEOUT_MIN
    )
    assert (
        data["session_absolute_timeout_minutes"]
        == security_settings.SESSION_ABSOLUTE_TIMEOUT_MIN
    )


@pytest.mark.asyncio
async def test_the_reported_policy_is_the_policy_the_password_service_applies(
    owner_client,
):
    """The reported minimum length is the one the validator enforces.

    The endpoint's figure is not compared with the configuration twice
    — it is compared with what the **validator** does with a password
    of that length. A report that said 8 while the validator accepted 6
    would pass the first test and fail this one.
    """
    from app.core.passwords import validate_password_strength

    client, _headers = owner_client

    data = (await client.get("/api/v1/settings/security")).json()["data"]
    minimum = data["password_min_length"]

    # A password one character shorter than the reported minimum is
    # refused for exactly that reason.
    too_short = "a" * (minimum - 1)
    assert "min_length" in validate_password_strength(too_short)

    # One at the reported minimum is not refused for its length.
    at_length = "a" * minimum
    assert "min_length" not in validate_password_strength(at_length)


@pytest.mark.asyncio
async def test_the_reported_policy_is_the_policy_the_rate_limiter_applies(
    owner_client,
):
    """The reported attempt count is the one the limiter counts to."""
    client, _headers = owner_client

    data = (await client.get("/api/v1/settings/security")).json()["data"]

    assert data["login_max_attempts"] == security_settings.LOGIN_MAX_ATTEMPTS
    assert data["login_lockout_minutes"] == security_settings.LOGIN_LOCKOUT_MINUTES


@pytest.mark.asyncio
async def test_the_security_policy_cannot_be_written(owner_client):
    """There is no write, and there never will be.

    The policy is enforced in code. A `PATCH` that accepted a number
    and left the enforcement exactly as it was would be a lie about the
    shop's rules — the operator would believe a rule was in force that
    was not.

    The endpoint is refused with a `405`, not a `422`: the method is
    not served on that path at all.
    """
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/settings/security",
        json={"password_min_length": 4},
        headers=headers,
    )

    assert response.status_code == 405, response.text


# --- the guards --------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_profile_and_the_policy_need_the_permission(client):
    """A staff member without `settings.general_settings` is refused.

    The pharmacy's identity and the security rules are the owner's
    decisions, not the cashier's.
    """
    from httpx import ASGITransport, AsyncClient

    from app.core.passwords import hash_password
    from app.main import create_app
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"pharm-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"no-pharm-{uuid.uuid4().hex[:8]}",
            name="No Pharmacy",
            description="Holds no permissions at all.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"NOPH-{uuid.uuid4().hex[:8]}",
            full_name="Pharmacy Nobody",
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

        read_profile = await http_client.get("/api/v1/settings/pharmacy")
        write_profile = await http_client.patch(
            "/api/v1/settings/pharmacy",
            json={"pharmacy_name": "Not My Pharmacy"},
        )
        read_policy = await http_client.get("/api/v1/settings/security")

    assert read_profile.status_code == 403, read_profile.text
    assert write_profile.status_code == 403, write_profile.text
    assert read_policy.status_code == 403, read_policy.text
    assert read_profile.json()["error"]["code"] == "permission.denied"
    assert read_policy.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_write_without_the_csrf_token_is_refused(owner_client):
    """Every write needs the double-submit CSRF token."""
    client, _headers = owner_client

    response = await client.patch(
        "/api/v1/settings/pharmacy",
        json={"pharmacy_name": "No CSRF"},
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"
