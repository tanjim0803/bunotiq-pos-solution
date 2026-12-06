"""TOTP two-factor enrolment and verification.

The secret is stored **encrypted** at rest — the server has to read it back
to generate and verify codes, so hashing it would not work.

2FA is **disabled by default** and toggled per member from settings (F-06).
`secret_encrypted` and `recovery_codes_hash` never appear in a response
schema.

Recovery codes are single-use: each is stored hashed, and using one
consumes it.
"""

import base64
import uuid
from datetime import UTC, datetime
from io import BytesIO

import pyotp
import qrcode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import hash_secret, seal, unseal
from app.core.errors import ApiError
from app.models.staff_2fa import StaffTwoFactor

# The number of recovery codes issued at enrolment.
RECOVERY_CODE_COUNT = 10

# The number of digits in a recovery code.
RECOVERY_CODE_LENGTH = 10


def _now() -> datetime:
    return datetime.now(UTC)


async def get_two_factor(
    session: AsyncSession, staff_member_id: uuid.UUID
) -> StaffTwoFactor | None:
    """The member's 2FA record, if they have one."""
    result = await session.execute(
        select(StaffTwoFactor).where(StaffTwoFactor.staff_member_id == staff_member_id)
    )
    return result.scalar_one_or_none()


async def enrol(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    full_name: str,
    email: str,
) -> tuple[StaffTwoFactor, str, str, list[str]]:
    """Start enrolment and return the record, the URI, the QR payload and the
    recovery codes.

    The secret is generated here and returned to the caller **in this
    response only**. It is stored encrypted, so the plain secret never
    reaches the database.
    """
    existing = await get_two_factor(session, staff_member_id)

    secret = pyotp.random_base32()
    provisioning_uri = pyotp.TOTP(secret).provisioning_uri(
        name=email, issuer_name="BunotiQ Pharmacy POS"
    )

    qr_payload = _qr_payload(provisioning_uri)

    recovery_codes = [_generate_recovery_code() for _ in range(RECOVERY_CODE_COUNT)]
    recovery_codes_hash = "\n".join(hash_secret(code) for code in recovery_codes)

    if existing is None:
        record = StaffTwoFactor(
            staff_member_id=staff_member_id,
            secret_encrypted=seal(secret),
            algorithm="SHA1",
            digits=6,
            period_seconds=30,
            is_enabled=False,
            recovery_codes_hash=recovery_codes_hash,
        )
        session.add(record)
    else:
        # Re-enrolling replaces the secret and the recovery codes. The old
        # enrolment is not enabled until it is verified again.
        record = existing
        record.secret_encrypted = seal(secret)
        record.recovery_codes_hash = recovery_codes_hash
        record.is_enabled = False
        record.confirmed_at = None

    await session.flush()
    return record, provisioning_uri, qr_payload, recovery_codes


async def verify(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    code: str,
) -> StaffTwoFactor:
    """Verify a code and activate 2FA.

    Raises `auth.two_factor_invalid` when the code does not match. The
    record stays disabled until a code verifies.
    """
    record = await get_two_factor(session, staff_member_id)
    if record is None:
        raise ApiError(
            "auth.two_factor_invalid",
            "Two-factor enrolment was not found.",
        )

    secret = _read_secret(record)
    totp = pyotp.TOTP(secret, digits=record.digits, interval=record.period_seconds)

    if not totp.verify(code, valid_window=1):
        raise ApiError(
            "auth.two_factor_invalid",
            "The two-factor code is not valid.",
        )

    record.is_enabled = True
    record.confirmed_at = _now()
    await session.flush()
    return record


async def disable(session: AsyncSession, staff_member_id: uuid.UUID) -> None:
    """Turn 2FA off for a member."""
    record = await get_two_factor(session, staff_member_id)
    if record is None:
        return
    record.is_enabled = False
    record.confirmed_at = None
    record.recovery_codes_hash = None
    await session.flush()


async def check_code(
    session: AsyncSession,
    *,
    staff_member_id: uuid.UUID,
    code: str,
) -> bool:
    """Whether a code verifies for a member with 2FA enabled.

    Accepts a TOTP code or a recovery code. A recovery code is consumed
    when it is used.
    """
    record = await get_two_factor(session, staff_member_id)
    if record is None or not record.is_enabled:
        return False

    secret = _read_secret(record)
    totp = pyotp.TOTP(secret, digits=record.digits, interval=record.period_seconds)
    if totp.verify(code, valid_window=1):
        return True

    return _consume_recovery_code(record, code)


def _read_secret(record: StaffTwoFactor) -> str:
    """Decrypt the stored TOTP secret.

    A secret that cannot be decrypted means the `SECRET` setting was
    rotated. That is a configuration error, not a bad request, so it
    surfaces as a 500 rather than pretending the code was wrong.
    """
    try:
        return unseal(record.secret_encrypted)
    except ValueError as exc:
        raise ApiError(
            "internal.error",
            "The stored two-factor secret could not be read.",
        ) from exc


def _consume_recovery_code(record: StaffTwoFactor, code: str) -> bool:
    """Consume a recovery code, if it is one and it has not been used."""
    if not record.recovery_codes_hash:
        return False

    candidate = hash_secret(code)
    remaining: list[str] = []
    matched = False

    for stored in record.recovery_codes_hash.split("\n"):
        if not stored:
            continue
        if not matched and stored == candidate:
            matched = True
            continue
        remaining.append(stored)

    if not matched:
        return False

    record.recovery_codes_hash = "\n".join(remaining)
    return True


def _generate_recovery_code() -> str:
    """A single-use recovery code."""
    raw = base64.b32encode(uuid.uuid4().bytes).decode("ascii").rstrip("=")
    return raw[:RECOVERY_CODE_LENGTH]


def _qr_payload(provisioning_uri: str) -> str:
    """The QR code for the provisioning URI, as base64 PNG data.

    The API returns the payload rather than an image file so that the
    frontend can render it however it likes — the secret is in the URI
    either way.
    """
    image = qrcode.make(provisioning_uri)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")
