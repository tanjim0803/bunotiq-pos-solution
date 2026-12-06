"""Authentication request and response bodies.

Nothing here ever carries a credential. The session token goes into an
`HttpOnly` cookie and is not in any response body; the CSRF token is
issued at login and echoed back on every mutating request.
"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common_types import EmailAddress


class LoginRequest(BaseModel):
    """The login body.

    `identifier` is the email **or** the username — the same field, matched
    case-insensitively against both columns.
    """

    identifier: str = Field(
        min_length=1,
        max_length=255,
        description="The email address or username to sign in with",
    )
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(
        default=None,
        max_length=32,
        description="The two-factor code, when the account has 2FA enabled",
    )


class SessionInfo(BaseModel):
    """Who the caller is and what they may do.

    The permission list is the **effective** set for this request. It is
    the frontend's hint for what to show; the server re-checks every
    request regardless.
    """

    staff_member_id: str
    full_name: str
    email: EmailAddress
    language: str
    is_owner: bool
    role_keys: list[str]
    permissions: list[str]
    session_expires_at: datetime
    must_change_password: bool = False


class LoginResponse(BaseModel):
    """The login body.

    The session token is **not** here — it is set as an `HttpOnly` cookie.
    """

    staff_member_id: str
    full_name: str
    email: EmailAddress
    language: str
    is_owner: bool
    role_keys: list[str]
    permissions: list[str]
    session_expires_at: datetime
    csrf_token: str
    must_change_password: bool = False


class PasswordForgotRequest(BaseModel):
    """The forgot-password body.

    The response is always `200` and never says whether the account
    exists (api-contracts §2.4).
    """

    identifier: str = Field(min_length=1, max_length=255)


class PasswordForgotResponse(BaseModel):
    """The forgot-password body.

    Deliberately carries no token: there is no SMTP in v1, so the reset
    token is collected through the CLI rather than emailed.
    """

    message: str


class PasswordResetRequest(BaseModel):
    """The reset-password body."""

    token: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class ChangePasswordRequest(BaseModel):
    """The change-own-password body."""

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class TwoFactorEnrolResponse(BaseModel):
    """The 2FA enrolment body.

    The secret is in the provisioning URI and in the QR payload, and it is
    returned **in this response only**. The stored copy is encrypted, so
    the plain secret never reaches the database.
    """

    provisioning_uri: str
    qr_payload: str = Field(
        description="The QR code as base64-encoded PNG data",
    )
    recovery_codes: list[str]


class TwoFactorVerifyRequest(BaseModel):
    """The 2FA activation body."""

    code: str = Field(min_length=6, max_length=6)


class TwoFactorDisableRequest(BaseModel):
    """The 2FA disable body.

    The current password is required — turning 2FA off must not be
    possible by somebody who merely walked up to an unlocked terminal.
    """

    current_password: str = Field(min_length=1, max_length=256)
