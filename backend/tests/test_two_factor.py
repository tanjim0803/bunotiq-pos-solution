"""TOTP two-factor enrolment and verification.

The rules under test:

- the secret is **encrypted at rest** — the server has to read it back to
  verify a code, so it cannot be hashed, but it must not sit in the
  database in the clear,
- an enrolment stays **disabled** until a code verifies,
- a recovery code is **single-use**,
- turning 2FA off needs the **current password**,
- the plain secret and the recovery-code hashes never appear in a
  response body.
"""

import base64
import uuid

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.crypto import unseal
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.staff_2fa import StaffTwoFactor
from app.models.staff_members import StaffMember
from app.services import two_factor_service

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _make_staff() -> tuple[str, uuid.UUID]:
    """Create a staff account; return its email and id."""
    from app.core.passwords import hash_password

    email = f"tfa-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"TFA-{uuid.uuid4().hex[:8]}",
            full_name="Two Factor Staff",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            notification_preferences={},
        )
        session.add(member)
        await session.commit()
        return email, member.id


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _enrol(client: AsyncClient, headers: dict[str, str]) -> dict:
    """Enrol 2FA and return the enrolment body."""
    response = await client.post("/api/v1/auth/2fa/enrol", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _secret_from_uri(provisioning_uri: str) -> str:
    """Pull the TOTP secret out of an `otpauth://` URI."""
    from urllib.parse import parse_qs, urlparse

    query = parse_qs(urlparse(provisioning_uri).query)
    return query["secret"][0]


async def test_enrolling_returns_the_uri_and_the_recovery_codes() -> None:
    """The enrolment body carries the URI, the QR payload and the codes."""
    email, _member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        assert body["provisioning_uri"].startswith("otpauth://totp/")
        assert body["qr_payload"]
        assert len(body["recovery_codes"]) == two_factor_service.RECOVERY_CODE_COUNT


async def test_the_stored_secret_is_encrypted() -> None:
    """The database holds ciphertext, not the secret."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

    secret = _secret_from_uri(body["provisioning_uri"])

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()

        assert secret not in record.secret_encrypted
        # The server can read it back — that is the whole point of
        # encrypting rather than hashing.
        assert unseal(record.secret_encrypted) == secret


async def test_an_enrolment_starts_disabled() -> None:
    """Enrolling alone does not turn 2FA on."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        await _enrol(client, {"X-CSRF-Token": csrf})

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()
        assert record.is_enabled is False
        assert record.confirmed_at is None


async def test_verifying_a_code_activates_two_factor() -> None:
    """A correct code turns 2FA on."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        secret = _secret_from_uri(body["provisioning_uri"])
        code = pyotp.TOTP(secret).now()

        verified = await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": code},
            headers={"X-CSRF-Token": csrf},
        )
        assert verified.status_code == 200, verified.text

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()
        assert record.is_enabled is True
        assert record.confirmed_at is not None


async def test_verifying_a_wrong_code_is_refused() -> None:
    """A wrong code does not activate anything."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        await _enrol(client, {"X-CSRF-Token": csrf})

        refused = await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": "000000"},
            headers={"X-CSRF-Token": csrf},
        )
        assert refused.status_code == 401
        assert refused.json()["error"]["code"] == "auth.two_factor_invalid"

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()
        assert record.is_enabled is False


async def test_disabling_needs_the_current_password() -> None:
    """A wrong password cannot turn 2FA off."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        secret = _secret_from_uri(body["provisioning_uri"])
        await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": pyotp.TOTP(secret).now()},
            headers={"X-CSRF-Token": csrf},
        )

        refused = await client.post(
            "/api/v1/auth/2fa/disable",
            json={"current_password": "Definitely-Wrong-9"},
            headers={"X-CSRF-Token": csrf},
        )
        assert refused.status_code == 401

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()
        assert record.is_enabled is True


async def test_disabling_with_the_right_password_turns_it_off() -> None:
    """The owner of the account can turn 2FA off."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        secret = _secret_from_uri(body["provisioning_uri"])
        await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": pyotp.TOTP(secret).now()},
            headers={"X-CSRF-Token": csrf},
        )

        disabled = await client.post(
            "/api/v1/auth/2fa/disable",
            json={"current_password": PASSWORD},
            headers={"X-CSRF-Token": csrf},
        )
        assert disabled.status_code == 200, disabled.text

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()
        assert record.is_enabled is False
        assert record.recovery_codes_hash is None


async def test_a_recovery_code_is_single_use() -> None:
    """A recovery code works once and is then gone."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        secret = _secret_from_uri(body["provisioning_uri"])
        await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": pyotp.TOTP(secret).now()},
            headers={"X-CSRF-Token": csrf},
        )

    code = body["recovery_codes"][0]

    async with AsyncSessionLocal() as session:
        assert await two_factor_service.check_code(
            session, staff_member_id=member_id, code=code
        )
        await session.commit()

        # The same code does not work a second time.
        assert not await two_factor_service.check_code(
            session, staff_member_id=member_id, code=code
        )
        await session.commit()


async def test_the_recovery_codes_are_stored_hashed() -> None:
    """The codes are not in the database in the clear."""
    email, member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

    async with AsyncSessionLocal() as session:
        record = (
            await session.execute(
                select(StaffTwoFactor).where(
                    StaffTwoFactor.staff_member_id == member_id
                )
            )
        ).scalar_one()

        assert record.recovery_codes_hash is not None
        for code in body["recovery_codes"]:
            assert code not in record.recovery_codes_hash


async def test_login_needs_the_code_once_two_factor_is_on() -> None:
    """With 2FA on, the password alone is not enough."""
    email, _member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

        secret = _secret_from_uri(body["provisioning_uri"])
        await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": pyotp.TOTP(secret).now()},
            headers={"X-CSRF-Token": csrf},
        )

    # A fresh client — no session of its own.
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        without_code = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": PASSWORD},
        )
        assert without_code.status_code == 401

        with_code = await client.post(
            "/api/v1/auth/login",
            json={
                "identifier": email,
                "password": PASSWORD,
                "totp_code": pyotp.TOTP(secret).now(),
            },
        )
        assert with_code.status_code == 200, with_code.text


async def test_the_qr_payload_is_a_png() -> None:
    """The QR payload decodes to a PNG image."""
    email, _member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

    raw = base64.b64decode(body["qr_payload"])
    assert raw.startswith(b"\x89PNG")


async def test_the_enrolment_response_has_no_hashed_secret() -> None:
    """The response carries the secret, not the stored ciphertext."""
    email, _member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        body = await _enrol(client, {"X-CSRF-Token": csrf})

    assert "secret_encrypted" not in body
    assert "recovery_codes_hash" not in body


async def test_enrolling_needs_a_session() -> None:
    """No session, no enrolment."""
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        response = await client.post("/api/v1/auth/2fa/enrol")

        assert response.status_code == 401


async def test_the_recovery_codes_are_unique() -> None:
    """Two enrolments do not hand out the same code twice."""
    email, member_id = await _make_staff()

    async with AsyncSessionLocal() as session:
        _record, _uri, _qr, codes = await two_factor_service.enrol(
            session,
            staff_member_id=member_id,
            full_name="Two Factor Staff",
            email=email,
        )
        await session.commit()

        assert len(set(codes)) == len(codes)
        assert all(
            len(code) == two_factor_service.RECOVERY_CODE_LENGTH for code in codes
        )


@pytest.mark.parametrize("bad_code", ["", "abc", "1234567"])
async def test_a_malformed_code_is_refused(bad_code: str) -> None:
    """The schema rejects a code that is not six digits."""
    email, _member_id = await _make_staff()

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        await _enrol(client, {"X-CSRF-Token": csrf})

        response = await client.post(
            "/api/v1/auth/2fa/verify",
            json={"code": bad_code},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 422
