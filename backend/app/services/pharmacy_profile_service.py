"""The pharmacy profile.

**The identity printed on the receipts.** The name, the address, the
phone, the licence and the logo come from this row, and
`receipt_service.py` is its only consumer until now.

**This is a second identity row, and that is deliberate.**
`business_settings` carries its own `business_name` and the receipt's
paper and toggles; this row carries the pharmacy's *registered*
identity. They are two different things — the shop's trading name and
the licence it trades under — and neither reads the other.

Three rules:

- **A change is explicit.** An omitted field is left alone. The row is
  a receipt's header; a partial update that sent `null` for everything
  would wipe the name printed on every receipt.
- **`nid_number` is not writable and not readable.** It is the owner's
  national ID. The service does not list it among the editable fields,
  and the response schema does not name it, so it cannot leak by
  accident.
- **The row is not created.** The migration seeds it. A missing row is a
  corrupted installation, and failing loudly beats printing receipts
  with a pharmacy the shop never named.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pharmacy_profile import PharmacyProfile

#: The fields that may be changed, and the type each one is stored as.
#:
#: The list is here rather than being derived from the model so that a
#: new column on the model cannot become a settable field by accident.
#: `nid_number` is deliberately **absent**: it is PII, and it is not
#: the shop's to type in from a settings screen.
EDITABLE_FIELDS: tuple[str, ...] = (
    "pharmacy_name",
    "trade_name",
    "address_line1",
    "address_line2",
    "area",
    "city",
    "postal_code",
    "country_code",
    "phone",
    "email",
    "license_number",
    "logo_url",
    "owner_name",
    "owner_signature_url",
)

#: The fields that are cleared when an empty string is sent.
#:
#: An empty text field in a browser is an empty string, not `null`, so
#: a blank phone number would otherwise be stored as `""` — a phone
#: number that is present but empty, which is not what "cleared" means.
#: A `None` is the value that says "there is no phone number".
_EMPTY_MEANS_NONE: tuple[str, ...] = (
    "trade_name",
    "address_line1",
    "address_line2",
    "area",
    "city",
    "postal_code",
    "phone",
    "email",
    "license_number",
    "logo_url",
    "owner_name",
    "owner_signature_url",
)


async def load(session: AsyncSession) -> PharmacyProfile:
    """The single pharmacy-profile row."""
    profile = (
        await session.execute(select(PharmacyProfile).limit(1))
    ).scalar_one_or_none()
    if profile is None:
        # The migration seeds it, so this is a corrupted installation
        # rather than a normal state.
        raise RuntimeError("The pharmacy_profile row is missing. Run the migrations.")
    return profile


def pharmacy_profile_payload(profile: PharmacyProfile) -> dict[str, Any]:
    """One profile, as the wire sees it.

    **`nid_number` is not in this dict.** The payload is built field by
    field rather than from a `__dict__` dump, so the PII column has to
    be named to appear — and it is not named.
    """
    return {
        "id": str(profile.id),
        "pharmacy_name": profile.pharmacy_name,
        "trade_name": profile.trade_name,
        "address_line1": profile.address_line1,
        "address_line2": profile.address_line2,
        "area": profile.area,
        "city": profile.city,
        "postal_code": profile.postal_code,
        "country_code": profile.country_code,
        "phone": profile.phone,
        "email": profile.email,
        "license_number": profile.license_number,
        "logo_url": profile.logo_url,
        "owner_name": profile.owner_name,
        "owner_signature_url": profile.owner_signature_url,
        "created_at": profile.created_at,
        "updated_at": profile.updated_at,
    }


async def update(session: AsyncSession, changes: dict[str, Any]) -> PharmacyProfile:
    """Apply a change to the profile.

    Only the fields in `EDITABLE_FIELDS` are applied, and only the ones
    that were actually sent. A field that was not sent is left alone.

    The row is re-read after the flush, because `updated_at` carries
    `onupdate=func.now()` — the flush **expires** it, and reading an
    expired attribute outside the greenlet that owns the session raises
    `MissingGreenlet`.
    """
    profile = await load(session)

    for field, value in changes.items():
        if field not in EDITABLE_FIELDS:
            continue

        # `pharmacy_name` is `NOT NULL`, so a `null` would be refused by
        # the database with an error the operator cannot act on. A
        # `null` there means "leave it alone"; the field cannot be
        # emptied.
        if value is None:
            continue

        if isinstance(value, str) and not value.strip():
            # An empty string in a text box is a cleared field.
            if field in _EMPTY_MEANS_NONE:
                setattr(profile, field, None)
            continue

        setattr(profile, field, value)

    await session.flush()

    refreshed = (
        await session.execute(
            select(PharmacyProfile).where(PharmacyProfile.id == profile.id)
        )
    ).scalar_one()
    return refreshed
