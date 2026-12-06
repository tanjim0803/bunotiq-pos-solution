"""The email address type.

A BunotiQ install is local-first: it runs on one shop computer, it has
no mail server, and its owner may use an address on a domain that only
resolves on the local network — or on a reserved name such as `.test`,
which is what the documentation uses for the example owner.

So the address is checked for **syntax only**. A malformed address is
still rejected.
"""

import pytest
from pydantic import BaseModel, ValidationError

from app.schemas.common_types import EmailAddress


class _Model(BaseModel):
    email: EmailAddress


@pytest.mark.parametrize(
    "address",
    [
        "owner@bunotiq.test",
        "staff@bunotiq.internal",
        "pharmacy@shop.lan",
        "someone@example.com",
        "first.last+tag@example.co.uk",
    ],
)
def test_a_well_formed_address_is_accepted(address: str) -> None:
    """A syntactically valid address passes."""
    assert _Model(email=address).email == address


@pytest.mark.parametrize(
    "address",
    [
        "not-an-email",
        "a@",
        "@example.com",
        "no domain@",
        "spaces in@example.com",
        "double@@example.com",
        "",
    ],
)
def test_a_malformed_address_is_rejected(address: str) -> None:
    """A malformed address does not pass."""
    with pytest.raises(ValidationError):
        _Model(email=address)


def test_the_address_is_not_rewritten() -> None:
    """The address comes back exactly as it went in.

    The lowercasing happens in the service layer, where the lookup key
    is built — not here, where the value is what the caller typed.
    """
    assert _Model(email="Owner@Bunotiq.Test").email == "Owner@Bunotiq.Test"
