"""Password hashing and the password policy.

Passwords are hashed with **Argon2id** (spec §10), not bcrypt and not a
hand-rolled SHA. Argon2id is memory-hard, so an attacker who steals the
database cannot crack passwords cheaply with GPUs, and it resists both
side-channel and pre-computation attacks.

`argon2-cffi` is used directly rather than through `passlib` — passlib has
not been maintained for new features in years, and the API here is small.

The policy is configurable through `SecuritySettings`, so a pharmacy that
wants a longer password can have one without a code change.
"""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import security_settings

# The Argon2id parameters. 64 MiB of memory, three passes, two lanes —
# the OWASP-recommended baseline for Argon2id.
#
# These are deliberately not configurable: the parameters are part of the
# security posture, and a settings knob that lowers them is a foot-gun.
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a password with Argon2id.

    Each call uses a fresh random salt, so the same password hashes
    differently every time. The returned string carries the parameters and
    the salt, so the hash can be verified even if the parameters change
    later.
    """
    result: str = _hasher.hash(password)
    return result


def verify_password(password_hash: str, password: str) -> bool:
    """Whether `password` matches `password_hash`.

    Returns `False` rather than raising for a malformed hash: a corrupt row
    must not become a 500, and it must not be distinguishable from a wrong
    password to the caller.
    """
    try:
        verified: bool = _hasher.verify(password_hash, password)
    except VerificationError, InvalidHashError:
        return False
    return verified


def needs_rehash(password_hash: str) -> bool:
    """Whether the hash was made with weaker parameters than the current ones.

    A `True` answer means the password should be re-hashed on the member's
    next successful login.
    """
    try:
        result: bool = _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True
    return result


def validate_password_strength(password: str) -> list[str]:
    """Check a password against the policy.

    Returns the list of violations — empty when the password is acceptable.
    The caller decides how to report them; the API returns
    `auth.password_weak` with the violations as `params` (api-contracts §2.5).
    """
    violations: list[str] = []

    if len(password) < security_settings.PASSWORD_MIN_LENGTH:
        violations.append("min_length")

    if security_settings.PASSWORD_REQUIRE_UPPERCASE and not any(
        character.isupper() for character in password
    ):
        violations.append("uppercase")

    if security_settings.PASSWORD_REQUIRE_DIGIT and not any(
        character.isdigit() for character in password
    ):
        violations.append("digit")

    if security_settings.PASSWORD_REQUIRE_SPECIAL and not any(
        not character.isalnum() for character in password
    ):
        violations.append("special")

    return violations
