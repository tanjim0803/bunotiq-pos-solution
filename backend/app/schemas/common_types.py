"""Shared field types.

`EmailStr` from Pydantic does two things: it checks the **syntax** of an
address and it checks that the domain is **globally deliverable** — which
means rejecting reserved names such as `.test` and doing a DNS lookup.

Both behaviours are wrong for this system:

- A BunotiQ install is **local-first**. It runs on one shop computer, it
  has **no mail server**, and the owner may use an address on a domain
  that only resolves on the local network — or on a reserved name such as
  `.test`, which is exactly what the documentation uses for the example
  owner (`owner@bunotiq.test`).
- The DNS lookup is a network round-trip on every staff account that is
  created. On an isolated shop LAN, that lookup times out.

So the address is checked for **syntax only**, with the reserved-name
rules relaxed to accept the local-use domains: `.test`, `.internal` and
`.lan`. A malformed address — `not-an-email`, `a@`, `@b.com` — is still
rejected.
"""

from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator


def _check_email_syntax(value: str) -> str:
    """Validate the shape of an address, without a DNS lookup.

    `test_environment=True` accepts the reserved names a local install
    legitimately uses — `.test`, `.internal`, `.lan` — while `strict=True`
    keeps the local part from being a bare dot or a stray quote.
    """
    try:
        validate_email(
            value,
            check_deliverability=False,
            test_environment=True,
            strict=True,
        )
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc
    return value


#: An email address, checked for syntax only.
EmailAddress = Annotated[str, AfterValidator(_check_email_syntax)]
