"""`appearance_settings` — the shop's palette override.

**One row.** The palette is the shop's own paint, and a shop has one
palette. The row is seeded by migration
`0018_bank_and_appearance.py`, so the endpoint always has a
row to answer with.

**The palette is an override, not the palette.** The design system's
colours are **compiled into** `frontend/src/app/globals.css` — the
`--brand`, `--signal`, `--line` and the rest are CSS custom
properties. They stay compiled in, because the build must not depend on
a database to be legible: a shop whose database is down still needs
screens it can read.

So the table holds what the shop has **changed**, and the frontend
applies the endpoint's answer as a CSS-variable override **on top of**
the compiled palette. An **empty** map is a valid answer — it means the
shop uses the application's own colours — and that is exactly what the
seeded row holds.

**The tokens are a map, not a column per colour.** The token list is
the design system's, and a column per colour would mean a migration
for every new colour the design system grows.
"""

from typing import Any

from sqlalchemy import Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin


class AppearanceSettings(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "appearance_settings"

    __table_args__ = (
        # Exactly one palette row. A shop has one palette, and a second
        # row would be a second answer to the same question.
        Index("uq_appearance_settings_singleton", "id", unique=True),
    )

    #: The shop's override: a map of CSS custom property name to hex
    #: value, for example `{"--brand": "#2f6b4a"}`. An empty map means
    #: "no override".
    palette: Mapped[dict[str, Any]] = mapped_column(
        JSONB(astext_type=None), nullable=False, server_default="{}"
    )

    def as_dict(self) -> dict[str, Any]:
        """The appearance, as the API reports it."""
        return {
            "palette": dict(self.palette or {}),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
