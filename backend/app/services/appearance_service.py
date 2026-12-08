"""The shop's appearance.

The palette the shop's screens are painted with, held as **an override**
on top of the design system's compiled-in one.

**The compiled palette stays compiled in.** `frontend/src/app/globals.css`
carries the `--brand`, `--signal`, `--line` and the rest as CSS custom
properties, and that does not change: the build must not depend on a
database to be legible. A shop whose database is down still needs
screens it can read.

So what this service holds is what the shop has **changed**, and the
frontend applies the endpoint's answer as a CSS-variable override
**on top of** the compiled palette. An **empty** map is a valid answer
— it means the shop uses the application's own colours — and that is
what the seeded row holds.

**The row is not created.** The migration seeds it. A missing row is a
corrupted installation, and failing loudly beats painting a pharmacy's
screens with a palette nobody chose.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.appearance_settings import AppearanceSettings


async def load(session: AsyncSession) -> AppearanceSettings:
    """The single appearance-settings row."""
    settings = (
        await session.execute(select(AppearanceSettings).limit(1))
    ).scalar_one_or_none()
    if settings is None:
        # The migration seeds it, so this is a corrupted installation
        # rather than a normal state.
        raise RuntimeError(
            "The appearance_settings row is missing. Run the migrations."
        )
    return settings


async def update(session: AsyncSession, palette: dict[str, str]) -> AppearanceSettings:
    """Replace the shop's palette override.

    **The whole map is replaced, not merged.** A `PUT` carries the
    complete map the shop wants, so a token the operator has removed
    from the palette is removed from the override too. A merge would
    leave a colour behind that the operator believes they have taken
    off — and the screen would disagree with the list beside it.

    The map has already been checked at the edge: the tokens are the
    design system's, and the colours are hex values.
    """
    settings = await load(session)

    settings.palette = dict(palette)

    await session.flush()

    # The row is re-read after the flush, because `updated_at` carries
    # `onupdate=func.now()` — the flush **expires** it, and reading an
    # expired attribute outside the greenlet that owns the session
    # raises `MissingGreenlet`.
    refreshed = (
        await session.execute(
            select(AppearanceSettings).where(AppearanceSettings.id == settings.id)
        )
    ).scalar_one()
    return refreshed


def appearance_payload(settings: AppearanceSettings) -> dict[str, Any]:
    """The appearance, as the wire sees it."""
    return settings.as_dict()
