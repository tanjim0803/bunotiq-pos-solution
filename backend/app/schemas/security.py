"""The security policy's wire shape.

**This is a report, not a setting.** The password policy and the
session lifetimes are enforced in code and in the server's
configuration. They are read here so the screen can show the rule the
server actually applies — a screen that typed its own numbers would be
describing a policy that does not exist.

**There is no write endpoint, deliberately.** A `PATCH` here would
accept a number and not change the enforcement, which is the one thing
a settings screen must never do: the operator would believe the policy
they set is the policy in force. The policy is the server's, and the
only honest thing to show is the server's own answer.

Every field is read from the same `security_settings` object the
password validator, the rate limiter and the session service enforce
it with, so the report cannot drift from the enforcement.
"""

from pydantic import BaseModel, Field


class SecurityPolicyResponse(BaseModel):
    """The policy the server enforces, as the server reports it."""

    # -- The password policy -------------------------------------------------

    password_min_length: int = Field(
        description="The shortest password the server accepts."
    )
    password_require_uppercase: bool = Field(
        description="Whether a password must carry an upper-case letter."
    )
    password_require_digit: bool = Field(
        description="Whether a password must carry a digit."
    )
    password_require_special: bool = Field(
        description="Whether a password must carry a character that is neither a letter nor a digit."
    )
    password_reset_ttl_minutes: int = Field(
        description="How long a password-reset token stays usable."
    )

    # -- The login backoff ----------------------------------------------------

    login_max_attempts: int = Field(
        description=(
            "How many failed sign-in attempts are allowed before the "
            "identifier is locked out."
        )
    )
    login_lockout_minutes: int = Field(description="How long the lockout lasts.")

    # -- The session lifetimes ------------------------------------------------

    session_idle_timeout_minutes: int = Field(
        description=(
            "How long a session may sit unused before it is refused. "
            "Enforced against the session's last-seen time."
        )
    )
    session_absolute_timeout_minutes: int = Field(
        description="How long a session may live in total, however much it is used."
    )
