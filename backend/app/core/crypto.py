"""Token minting, hashing and sealing.

Three different jobs, three different primitives:

- **Session tokens** are random values shown to the client once and stored
  only as a SHA-256 hash. The server compares hashes, so a database dump
  does not hand over live sessions.
- **Device credentials and reset tokens** are also random values, stored as
  hashes for the same reason: the server only ever needs to compare them.
- **The TOTP secret** is the opposite — the server must be able to *read* it
  back to generate and verify codes, so it is encrypted (sealed) rather than
  hashed.

Sealing uses Fernet (AES-128-CBC with an HMAC-SHA256 signature) with a key
derived from the `SECRET` setting. Deriving rather than using `SECRET`
directly means the setting can be any length of passphrase.

Nothing in this module logs, and no function here takes a value it would be
unsafe to handle — the callers are responsible for that.
"""

import base64
import hashlib
import hmac
import secrets

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config import security_settings

#: How many rounds the PBKDF2 derivation runs. Fernet's key is 32 bytes of
#: key material, derived from the configured secret.
_KDF_ITERATIONS = 480_000

#: The salt for the key derivation. It is not a secret — it only makes the
#: derived key depend on this application rather than on the passphrase
#: alone.
_KDF_SALT = b"bunotiq-pos-api-v1"

#: The number of random bytes behind a session or device token. 32 bytes is
#: 256 bits of entropy, which is not guessable.
_TOKEN_BYTES = 32


def mint_token(num_bytes: int = _TOKEN_BYTES) -> str:
    """Mint a cryptographically random, URL-safe token.

    `secrets` is the only acceptable source here — `random` is not
    cryptographically secure and a predictable session token is a
    predictable session.
    """
    return secrets.token_urlsafe(num_bytes)


def hash_token(token: str) -> str:
    """The SHA-256 hex digest of a token.

    This is what lands in `staff_sessions.token_hash` and
    `staff_password_resets.token_hash`. It is a plain digest, not a
    password hash: the input is 256 bits of entropy, so there is nothing to
    brute-force, and the lookup must be a plain index scan.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_secret(value: str) -> str:
    """The SHA-256 hex digest of a device credential or reset token.

    Same reasoning as `hash_token` — high-entropy input, compared by hash.
    """
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    """Compare two strings without leaking their contents through timing.

    `hmac.compare_digest` is constant-time for equal-length inputs. Lengths
    are compared first, because the digest refuses mismatched lengths and
    the length of a CSRF token is not a secret.
    """
    if len(left) != len(right):
        return False
    return hmac.compare_digest(left, right)


def _fernet() -> Fernet:
    """The Fernet instance, derived from the configured secret."""
    secret = security_settings.SECRET.get_secret_value().encode("utf-8")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_KDF_SALT,
        iterations=_KDF_ITERATIONS,
    )
    key = base64.urlsafe_b64encode(kdf.derive(secret))
    return Fernet(key)


def seal(plaintext: str) -> str:
    """Encrypt a value for storage.

    Used for the TOTP secret, which the server must read back. The result
    is a URL-safe token that carries its own IV and authentication tag.
    """
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def unseal(ciphertext: str) -> str:
    """Decrypt a value produced by `seal`.

    Raises `InvalidToken` when the ciphertext has been tampered with or was
    sealed under a different secret. Callers turn that into a
    `404`/`422` rather than letting it become a 500.
    """
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("The stored value could not be decrypted.") from exc


def generate_csrf_token() -> str:
    """Mint a CSRF token for the double-submit pattern."""
    return mint_token()
