"""The declarative base and the shared column mixins.

Every table in the schema follows the same rules (data-dictionary §2.3):

| Rule | Detail |
|---|---|
| Primary key | `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| Timestamps | `created_at`, `updated_at` — `TIMESTAMPTZ`, UTC |
| Money | `NUMERIC(14,2)` — never `float` |
| Rates | `NUMERIC(7,4)` — a ratio, so `0.1500` is 15% |
| Quantities | `INTEGER` — whole units, never fractional |
| Business dates | `DATE` — an Asia/Dhaka calendar day |
| Enumerations | `VARCHAR(n)` plus a `CHECK`, never a native enum |

`gen_random_uuid()` is core from PostgreSQL 13, so no extension is needed.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# A single naming convention for every constraint, so that Alembic autogenerate
# produces stable, diffable names and a downgrade can drop them by name.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """The declarative base every model inherits from."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    type_annotation_map = {  # noqa: RUF012 — SQLAlchemy reads this as a class attribute
        uuid.UUID: PGUUID(as_uuid=True),
    }


class UUIDPrimaryKeyMixin:
    """The `id` column every table carries."""

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )


class TimestampMixin:
    """The `created_at` and `updated_at` columns.

    `created_at` is on every table in the schema. `updated_at` is on most of
    them but not on the append-only and line-item tables, which are never
    edited — those inherit only `CreatedAtMixin`.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class CreatedAtMixin:
    """Only `created_at`, for tables that are never updated."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class TimestampAndUpdateMixin(TimestampMixin):
    """`created_at` plus `updated_at`."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
