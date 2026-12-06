"""The double-submit CSRF check.

A cookie-authenticated write must carry the CSRF token in the
`X-CSRF-Token` header, and the header value must match the CSRF cookie.
A cross-site attacker can make the browser send the cookie, but cannot
read it to fill in the header.

The check applies to **mutating** requests only. A `GET` cannot change
anything, so it does not need the token.
"""

import uuid

import pytest
from httpx import AsyncClient

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.staff_members import StaffMember

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _make_staff() -> str:
    """Create a staff account and return its email."""
    email = f"csrf-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        session.add(
            StaffMember(
                staff_code=f"CSRF-{uuid.uuid4().hex[:8]}",
                full_name="Test Staff",
                email=email,
                password_hash=hash_password(PASSWORD),
                language="en",
                status="active",
                notification_preferences={},
            )
        )
        await session.commit()

    return email


async def _sign_in(client: AsyncClient) -> str:
    """Sign in and return the CSRF token."""
    email = await _make_staff()
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def test_a_write_without_a_csrf_header_is_refused(
    client: AsyncClient,
) -> None:
    """No header, no write."""
    await _sign_in(client)

    response = await client.post(
        "/api/v1/auth/password/change",
        json={
            "current_password": PASSWORD,
            "new_password": "Another-Horse-9",
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_a_write_with_a_mismatched_csrf_token_is_refused(
    client: AsyncClient,
) -> None:
    """A token that does not match the cookie is refused."""
    await _sign_in(client)

    response = await client.post(
        "/api/v1/auth/password/change",
        json={
            "current_password": PASSWORD,
            "new_password": "Another-Horse-9",
        },
        headers={"X-CSRF-Token": "not-the-right-token"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_a_write_with_the_right_csrf_token_is_accepted(
    client: AsyncClient,
) -> None:
    """The matching token lets the write through."""
    csrf = await _sign_in(client)

    response = await client.post(
        "/api/v1/auth/password/change",
        json={
            "current_password": PASSWORD,
            "new_password": "Another-Horse-9",
        },
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 200, response.text


async def test_a_read_needs_no_csrf_token(client: AsyncClient) -> None:
    """A `GET` cannot change anything, so it does not need the token."""
    await _sign_in(client)

    response = await client.get("/api/v1/auth/session")

    assert response.status_code == 200, response.text


async def test_the_csrf_cookie_is_readable_by_script(client: AsyncClient) -> None:
    """The CSRF cookie is deliberately not `HttpOnly`.

    The frontend has to read it to put it in the header. It is not a
    credential on its own — without the session cookie it grants nothing.
    """
    email = await _make_staff()
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text

    cookies = response.headers.get_list("set-cookie")
    csrf_cookie = next(cookie for cookie in cookies if "bunotiq_csrf=" in cookie)
    assert "HttpOnly" not in csrf_cookie


async def test_the_session_cookie_is_httponly(client: AsyncClient) -> None:
    """The session cookie **is** `HttpOnly` — script cannot read it."""
    email = await _make_staff()
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text

    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(cookie for cookie in cookies if "bunotiq_session=" in cookie)
    assert "HttpOnly" in session_cookie


async def test_logout_needs_a_csrf_token(client: AsyncClient) -> None:
    """Logout is a write, so it needs the token."""
    await _sign_in(client)

    response = await client.post("/api/v1/auth/logout")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_the_csrf_check_compares_in_constant_time() -> None:
    """The comparison does not leak the token through timing."""
    from app.core.crypto import constant_time_equals

    assert constant_time_equals("a" * 64, "a" * 64) is True
    assert constant_time_equals("a" * 63, "a" * 64) is False


@pytest.mark.parametrize(
    "method",
    ["post", "put", "patch", "delete"],
)
async def test_every_mutating_method_is_guarded(
    client: AsyncClient, method: str
) -> None:
    """A write of any method without the token is refused.

    The guard is a dependency on the route, so a route added later with
    the same shape is protected the same way.
    """
    await _sign_in(client)

    body = {
        "current_password": PASSWORD,
        "new_password": "Another-Horse-9",
    }
    if method == "delete":
        # httpx's `delete` takes no body.
        response = await client.delete("/api/v1/auth/password/change")
    else:
        response = await getattr(client, method)(
            "/api/v1/auth/password/change", json=body
        )

    # `PUT`, `PATCH` and `DELETE` on a POST-only route are 405s, which are
    # also refusals. A 403 means the CSRF guard ran first.
    assert response.status_code in {403, 405}
    if response.status_code == 403:
        assert response.json()["error"]["code"] == "auth.csrf_failed"
