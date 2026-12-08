"""The security policy the server enforces.

**One source, read by everybody.** The password policy, the login
backoff and the session lifetimes live in `security_settings`, and they
are read here from that same object — not from a second set of
constants written next to this function, which would be a definition
that could disagree with the enforcement.

The enforcement itself lives in three places, and this module reads the
same values they do:

| Rule | Enforced in | Setting |
|---|---|---|
| The password's strength | `app/core/passwords.py` | `PASSWORD_*` |
| The failed-sign-in backoff | `app/services/rate_limit_service.py` | `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCKOUT_MINUTES` |
| The session's lifetimes | `app/services/session_service.py` | `SESSION_IDLE_TIMEOUT_MIN`, `SESSION_ABSOLUTE_TIMEOUT_MIN` |

**There is no write.** The policy is the server's, and a setting that
does not change the enforcement is a lie about what the shop's rules
are.
"""

from typing import Any

from app.config import security_settings


def security_policy_payload() -> dict[str, Any]:
    """The policy, as the wire sees it.

    Every figure is read from `security_settings` at the moment the
    endpoint is called, so the report is the server's live answer and
    not a snapshot taken when the process started.
    """
    return {
        "password_min_length": security_settings.PASSWORD_MIN_LENGTH,
        "password_require_uppercase": security_settings.PASSWORD_REQUIRE_UPPERCASE,
        "password_require_digit": security_settings.PASSWORD_REQUIRE_DIGIT,
        "password_require_special": security_settings.PASSWORD_REQUIRE_SPECIAL,
        "password_reset_ttl_minutes": security_settings.PASSWORD_RESET_TTL_MIN,
        "login_max_attempts": security_settings.LOGIN_MAX_ATTEMPTS,
        "login_lockout_minutes": security_settings.LOGIN_LOCKOUT_MINUTES,
        "session_idle_timeout_minutes": security_settings.SESSION_IDLE_TIMEOUT_MIN,
        "session_absolute_timeout_minutes": (
            security_settings.SESSION_ABSOLUTE_TIMEOUT_MIN
        ),
    }
