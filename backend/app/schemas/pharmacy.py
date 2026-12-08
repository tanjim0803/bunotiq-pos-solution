"""The pharmacy profile's wire shapes.

**`nid_number` is not here.** It is the owner's national ID — PII, and
the data dictionary (§3.1) says it is excluded from every response. It
is not a field that was forgotten: a response schema that names it
would invite somebody to add it back, so the name appears nowhere in
this file.

**The response is the whole row, minus that one field.** Every other
column is named, so a screen cannot show a partial identity and call it
the pharmacy's: the receipt reads the name, the address, the phone and
the licence from exactly these fields.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common_types import EmailAddress


class PharmacyProfileResponse(BaseModel):
    """The pharmacy profile, as the server holds it."""

    id: str = Field(description="The profile's own identifier.")
    pharmacy_name: str = Field(
        description="The pharmacy's registered name — the one on the licence."
    )
    trade_name: str | None = Field(
        default=None, description="The name the shop trades under, if it differs."
    )
    address_line1: str | None = Field(
        default=None, description="The first address line."
    )
    address_line2: str | None = Field(
        default=None, description="The second address line."
    )
    area: str | None = Field(default=None, description="The area or neighbourhood.")
    city: str | None = Field(default=None, description="The city.")
    postal_code: str | None = Field(default=None, description="The postal code.")
    country_code: str = Field(
        description="The two-letter country code, `BD` by default."
    )
    phone: str | None = Field(default=None, description="The pharmacy's phone number.")
    email: str | None = Field(default=None, description="The pharmacy's email address.")
    license_number: str | None = Field(
        default=None, description="The pharmacy's registration or licence number."
    )
    logo_url: str | None = Field(
        default=None, description="Where the logo is served from."
    )
    owner_name: str | None = Field(default=None, description="The owner's name.")
    owner_signature_url: str | None = Field(
        default=None, description="Where the owner's signature image is served from."
    )
    created_at: datetime = Field(description="When the profile row was created.")
    updated_at: datetime = Field(description="When the profile row was last changed.")


class PharmacyProfileUpdate(BaseModel):
    """A change to the pharmacy profile.

    **Every field is optional, and an omitted field is left alone.**
    The row is a receipt's header — a `PATCH` that sent `null` for
    everything would wipe the name printed on every receipt because
    somebody corrected a phone number.

    **`pharmacy_name` may not be emptied.** It is `NOT NULL` in the
    table, and the pharmacy's name is the one field a receipt cannot
    be printed without.

    **An unknown field is refused, not ignored.** `extra="forbid"` is
    deliberate: a request naming a field that does not exist is a
    typo, and a typo that is silently dropped is the worst kind of
    failure — the caller sees a `200` and believes the change was
    applied. It is also how `nid_number` is kept out: there is no
    field to send, so there is nothing to leak back.
    """

    model_config = ConfigDict(extra="forbid")

    pharmacy_name: str | None = Field(default=None, min_length=1, max_length=200)
    trade_name: str | None = Field(default=None, max_length=200)
    address_line1: str | None = Field(default=None, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=20)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailAddress | None = Field(default=None)
    license_number: str | None = Field(default=None, max_length=100)
    logo_url: str | None = Field(default=None, max_length=500)
    owner_name: str | None = Field(default=None, max_length=200)
    owner_signature_url: str | None = Field(default=None, max_length=500)

    @field_validator("pharmacy_name")
    @classmethod
    def _trim_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("country_code")
    @classmethod
    def _upper_country(cls, value: str | None) -> str | None:
        # `CHAR(2)` holds two characters, and the code is compared
        # upper-case elsewhere; `bd` and `BD` are one country and must
        # not be two rows.
        return value.strip().upper() if value is not None else None
