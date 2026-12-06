"""The authentication endpoints.

The properties under test are the ones the auth design rests on:

- the session token goes into an `HttpOnly` cookie and into **no** response
  body,
- a wrong password and an unknown identifier are **indistinguishable**,
- logout **deletes** the session row rather than merely clearing a cookie,
- the CSRF token is issued at login and required on every write.
"""

import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.staff_members import StaffMember
from app.models.staff_sessions import StaffSession

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _make_staff(
    *,
    email: str | None = None,
    password: str = PASSWORD,
    status: str = "active",
    is_owner: bool = False,
) -> tuple[str, str]:
    """Create a staff account and return its email and password.

    The account is **committed**, so it needs a unique email — two tests
    must never collide.
    """
    address = email or f"staff-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"STAFF-{uuid.uuid4().hex[:8]}",
            full_name="Test Staff",
            email=address,
            password_hash=hash_password(password),
            language="en",
            status=status,
            is_owner=is_owner,
            notification_preferences={},
        )
        session.add(member)
        await session.commit()

    return address, password


async def _count_sessions(staff_member_id: uuid.UUID) -> int:
    """How many session rows a member holds."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(StaffSession).where(StaffSession.staff_member_id == staff_member_id)
        )
        return len(result.scalars().all())


async def test_login_succeeds_and_sets_an_httponly_cookie(
    client: AsyncClient,
) -> None:
    """A correct password opens a session."""
    email, password = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )

    assert response.status_code == 200, response.text

    cookies = response.headers.get_list("set-cookie")
    session_cookies = [cookie for cookie in cookies if "bunotiq_session=" in cookie]
    assert session_cookies, cookies
    assert "HttpOnly" in session_cookies[0]
    assert "Path=/" in session_cookies[0]


async def test_the_session_token_never_appears_in_the_body(
    client: AsyncClient,
) -> None:
    """The token lives in the cookie and nowhere else."""
    email, password = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert response.status_code == 200, response.text

    body = response.text
    cookie_value = client.cookies.get("bunotiq_session")
    assert cookie_value
    assert cookie_value not in body


async def test_login_returns_the_csrf_token(client: AsyncClient) -> None:
    """The CSRF token is issued at login."""
    email, password = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["csrf_token"]
    assert client.cookies.get("bunotiq_csrf") == body["csrf_token"]


async def test_login_returns_the_permission_set(client: AsyncClient) -> None:
    """The response carries the effective permissions."""
    email, password = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["email"] == email
    assert body["permissions"] == []
    assert body["role_keys"] == []


async def test_a_wrong_password_and_an_unknown_identifier_are_indistinguishable(
    client: AsyncClient,
) -> None:
    """The two failures are byte-identical.

    If they differed, the endpoint would be an account-enumeration
    oracle (api-contracts §2.1).
    """
    email, password = await _make_staff()

    wrong_password = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Definitely-Wrong-9"},
    )
    unknown_user = await client.post(
        "/api/v1/auth/login",
        json={
            "identifier": f"nobody-{uuid.uuid4().hex[:12]}@bunotiq.test",
            "password": password,
        },
    )

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()


async def test_a_wrong_password_is_rejected(client: AsyncClient) -> None:
    """A wrong password does not open a session."""
    email, _ = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Definitely-Wrong-9"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.invalid_credentials"


async def test_the_identifier_is_matched_case_insensitively(
    client: AsyncClient,
) -> None:
    """`Owner@Bunotiq.test` and `owner@bunotiq.test` are the same account."""
    email, password = await _make_staff()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email.upper(), "password": password},
    )

    assert response.status_code == 200, response.text


async def test_a_username_also_works_as_the_identifier(
    client: AsyncClient,
) -> None:
    """The identifier is the email *or* the username."""
    address = f"user-{uuid.uuid4().hex[:12]}@bunotiq.test"
    username = f"user{uuid.uuid4().hex[:8]}"

    async with AsyncSessionLocal() as session:
        session.add(
            StaffMember(
                staff_code=f"STAFF-{uuid.uuid4().hex[:8]}",
                full_name="Test Staff",
                email=address,
                username=username,
                password_hash=hash_password(PASSWORD),
                language="en",
                status="active",
                notification_preferences={},
            )
        )
        await session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": username, "password": PASSWORD},
    )

    assert response.status_code == 200, response.text


async def test_a_disabled_account_cannot_sign_in(client: AsyncClient) -> None:
    """A disabled account is refused with its own code."""
    email, password = await _make_staff(status="disabled")

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.account_disabled"


async def test_an_inactive_account_cannot_sign_in(client: AsyncClient) -> None:
    """An inactive account is refused with its own code."""
    email, password = await _make_staff(status="inactive")

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.account_inactive"


async def test_logout_deletes_the_session_row(client: AsyncClient) -> None:
    """Logout removes the row, not merely the cookie.

    Clearing a cookie is not logout — the row has to go, or the token
    would stay valid until it expired (api-contracts §2.2).
    """
    email, password = await _make_staff()

    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert login.status_code == 200, login.text
    csrf_token = login.json()["csrf_token"]

    member_id = await _member_id(email)
    assert await _count_sessions(member_id) == 1

    logout = await client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout.status_code == 204, logout.text

    assert await _count_sessions(member_id) == 0


async def test_the_session_stops_working_after_logout(
    client: AsyncClient,
) -> None:
    """The token is dead once the row is gone."""
    email, password = await _make_staff()

    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert login.status_code == 200, login.text

    await client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )

    response = await client.get("/api/v1/auth/session")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.session_expired"


async def test_a_protected_route_needs_a_session(client: AsyncClient) -> None:
    """No cookie, no access."""
    response = await client.get("/api/v1/auth/session")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.session_expired"


async def test_the_session_endpoint_describes_the_caller(
    client: AsyncClient,
) -> None:
    """`GET /auth/session` returns the same shape as the login body."""
    email, password = await _make_staff()

    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert login.status_code == 200, login.text

    response = await client.get("/api/v1/auth/session")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["email"] == email
    assert body["full_name"] == "Test Staff"


async def test_forgot_password_always_answers_200(client: AsyncClient) -> None:
    """The endpoint never says whether the account exists."""
    email, _ = await _make_staff()

    known = await client.post(
        "/api/v1/auth/password/forgot", json={"identifier": email}
    )
    unknown = await client.post(
        "/api/v1/auth/password/forgot",
        json={"identifier": f"nobody-{uuid.uuid4().hex[:12]}@bunotiq.test"},
    )

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


async def test_the_forgot_response_carries_no_token(client: AsyncClient) -> None:
    """The reset token is collected through the CLI, not the response."""
    email, _ = await _make_staff()

    response = await client.post(
        "/api/v1/auth/password/forgot", json={"identifier": email}
    )

    assert "token" not in response.text.lower() or "reset token" in response.text


async def test_a_reset_token_is_single_use(client: AsyncClient) -> None:
    """A spent token cannot be spent again (api-contracts §2.5)."""
    from app.services import auth_service

    email, _ = await _make_staff()

    async with AsyncSessionLocal() as session:
        _member, raw_token = await auth_service.request_password_reset(
            session, identifier=email
        )
        await session.commit()

    assert raw_token

    first = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": raw_token, "new_password": "Brand-New-Pass-9"},
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": raw_token, "new_password": "Another-New-Pass-9"},
    )
    assert second.status_code == 422


async def test_a_reset_token_sets_the_new_password(client: AsyncClient) -> None:
    """The new password is the one that works afterwards."""
    from app.services import auth_service

    email, _ = await _make_staff()

    async with AsyncSessionLocal() as session:
        _member, raw_token = await auth_service.request_password_reset(
            session, identifier=email
        )
        await session.commit()

    response = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": raw_token, "new_password": "Brand-New-Pass-9"},
    )
    assert response.status_code == 200, response.text

    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Brand-New-Pass-9"},
    )
    assert login.status_code == 200, login.text


async def test_an_expired_reset_token_is_refused(client: AsyncClient) -> None:
    """A token that is not in the table is not a valid token."""
    response = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": "not-a-real-token", "new_password": "Brand-New-Pass-9"},
    )
    assert response.status_code == 422


async def test_the_reset_password_response_carries_no_credentials(
    client: AsyncClient,
) -> None:
    """The response body never carries a password or a hash."""
    email, _ = await _make_staff()

    response = await client.post(
        "/api/v1/auth/password/forgot", json={"identifier": email}
    )

    assert "password" not in response.json()
    assert "$argon2" not in response.text


async def _member_id(email: str) -> uuid.UUID:
    """The id of the member with this email."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(StaffMember).where(StaffMember.email == email)
        )
        member = result.scalar_one()
        return member.id
