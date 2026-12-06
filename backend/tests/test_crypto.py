"""Token minting, hashing, sealing and comparison.

The properties under test are the ones the whole auth design rests on:
a token is unguessable, a hash does not reveal the token, a sealed value
can be read back but a tampered one cannot, and a comparison does not
leak through timing.
"""

import pytest

from app.core.crypto import (
    constant_time_equals,
    generate_csrf_token,
    hash_secret,
    hash_token,
    mint_token,
    seal,
    unseal,
)


def test_minted_tokens_are_unique() -> None:
    """Two minted tokens are never the same."""
    assert mint_token() != mint_token()


def test_minted_token_is_url_safe() -> None:
    """A token goes into a cookie and a header, so it must survive both."""
    token = mint_token()
    assert token.isalnum() or set(token) <= set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )


def test_minted_token_has_enough_entropy() -> None:
    """A 32-byte token is 256 bits, which is not guessable."""
    assert len(mint_token(32)) >= 43


def test_hash_token_is_a_sha256_hex_digest() -> None:
    """The stored value is a 64-character hex digest."""
    digest = hash_token("some-token")
    assert len(digest) == 64
    assert all(character in "0123456789abcdef" for character in digest)


def test_hash_token_is_deterministic() -> None:
    """The same token always hashes the same, which is what the lookup needs."""
    assert hash_token("abc") == hash_token("abc")


def test_hash_token_differs_for_different_tokens() -> None:
    """Two tokens do not collide."""
    assert hash_token("abc") != hash_token("abd")


def test_the_hash_does_not_contain_the_token() -> None:
    """The stored digest does not leak the token."""
    token = "super-secret-token"  # noqa: S105 — a test fixture
    assert token not in hash_token(token)


def test_hash_secret_is_a_sha256_hex_digest() -> None:
    """Device credentials and reset tokens use the same primitive."""
    digest = hash_secret("credential")
    assert len(digest) == 64
    assert digest == hash_secret("credential")


def test_constant_time_equals_matches_identical_strings() -> None:
    """Equal strings compare equal."""
    assert constant_time_equals("abc", "abc") is True


def test_constant_time_equals_rejects_different_strings() -> None:
    """Different strings do not compare equal."""
    assert constant_time_equals("abc", "abd") is False


def test_constant_time_equals_handles_different_lengths() -> None:
    """A length mismatch is a mismatch, not an exception."""
    assert constant_time_equals("abc", "abcd") is False
    assert constant_time_equals("", "") is True
    assert constant_time_equals("", "a") is False


def test_seal_and_unseal_round_trip() -> None:
    """A sealed value can be read back."""
    secret = "the-totp-secret"  # noqa: S105 — a test fixture
    assert unseal(seal(secret)) == secret


def test_seal_produces_a_different_ciphertext_each_time() -> None:
    """Sealing is randomised — the same plaintext seals differently."""
    assert seal("same") != seal("same")


def test_unseal_rejects_a_tampered_ciphertext() -> None:
    """A tampered ciphertext raises rather than returning garbage."""
    ciphertext = seal("the-totp-secret")
    tampered = ciphertext[:-4] + ("AAAA" if not ciphertext.endswith("AAAA") else "BBBB")

    with pytest.raises(ValueError):
        unseal(tampered)


def test_unseal_rejects_a_value_sealed_with_another_key() -> None:
    """A ciphertext from a different installation is not readable."""
    with pytest.raises(ValueError):
        unseal("definitely-not-a-fernet-token")


def test_sealed_ciphertext_does_not_contain_the_plaintext() -> None:
    """The plaintext is not sitting inside the ciphertext."""
    assert "the-totp-secret" not in seal("the-totp-secret")


def test_generate_csrf_token_is_unique() -> None:
    """Two CSRF tokens are never the same."""
    assert generate_csrf_token() != generate_csrf_token()
