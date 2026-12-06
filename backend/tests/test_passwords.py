"""Password hashing and the password policy.

Argon2id, not passlib and not a hand-rolled hash. The tests here check
the two things that matter: a hash is **not** the password, and the policy
is actually enforced.
"""

import pytest

from app.core.passwords import (
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_password,
)

# A password that satisfies the default policy.
GOOD = "Correct-Horse-9"

# A password that satisfies the policy except for its length.
SHORT = "Ab1!"


def test_hash_is_not_the_password() -> None:
    """The hash must not contain the password."""
    hashed = hash_password(GOOD)
    assert GOOD not in hashed
    assert hashed != GOOD


def test_hash_is_salted() -> None:
    """Two hashes of the same password differ.

    Without a per-hash salt, two staff members with the same password
    would have the same hash, and a rainbow table would crack both.
    """
    assert hash_password(GOOD) != hash_password(GOOD)


def test_hash_carries_the_argon2_parameters() -> None:
    """The hash records the algorithm and its parameters.

    That is what lets `needs_rehash` detect an outdated cost later.
    """
    hashed = hash_password(GOOD)
    assert hashed.startswith("$argon2id$")
    assert "m=65536" in hashed
    assert "t=3" in hashed
    assert "p=2" in hashed


def test_verify_accepts_the_right_password() -> None:
    """The right password verifies."""
    hashed = hash_password(GOOD)
    assert verify_password(hashed, GOOD) is True


def test_verify_rejects_the_wrong_password() -> None:
    """The wrong password does not verify."""
    hashed = hash_password(GOOD)
    assert verify_password(hashed, "Correct-Horse-8") is False
    assert verify_password(hashed, "") is False
    assert verify_password(hashed, GOOD.upper()) is False


def test_verify_rejects_a_malformed_hash() -> None:
    """A corrupt hash is a failed verification, not a crash.

    A stored hash that cannot be parsed must not take the login endpoint
    down with a 500.
    """
    assert verify_password("not-a-hash", GOOD) is False
    assert verify_password("", GOOD) is False


def test_needs_rehash_is_false_for_a_fresh_hash() -> None:
    """A hash made with the current parameters does not need rehashing."""
    assert needs_rehash(hash_password(GOOD)) is False


def test_needs_rehash_is_true_for_an_outdated_hash() -> None:
    """A hash made with weaker parameters is flagged."""
    # An Argon2i hash from an older release of the policy. It still
    # verifies, but it should be upgraded on the next successful login.
    assert needs_rehash("$argon2i$m=16384,t=2,p=1$b29tZXNhbHQ$hash") is True


@pytest.mark.parametrize(
    ("password", "expected_violation"),
    [
        ("Ab1!", "min_length"),
        ("lowercase1!", "uppercase"),
        ("Uppercase!", "digit"),
    ],
)
def test_policy_rejects_a_weak_password(password: str, expected_violation: str) -> None:
    """Each rule of the policy is enforced on its own."""
    violations = validate_password_strength(password)
    assert expected_violation in violations


def test_policy_accepts_a_compliant_password() -> None:
    """A compliant password has no violations."""
    assert validate_password_strength(GOOD) == []


def test_policy_reports_every_violation_at_once() -> None:
    """The caller is told everything that is wrong, not just the first."""
    violations = validate_password_strength("abc")
    assert "min_length" in violations
    assert "uppercase" in violations
    assert "digit" in violations
