"""The ORM models.

Every model is imported here so that Alembic's autogenerate sees the whole
schema. A model that is not imported into `Base.metadata` is silently missing
from the next migration (spec §3, data-dictionary §8).

Phase 1 models only. The Access, Catalogue, Purchasing, Stock, Customers,
Sales, Prescriptions, Finance, Notifications and Devices tables arrive with
their own phases (database-planning §8).
"""

from app.models.base import (
    Base,
    CreatedAtMixin,
    TimestampAndUpdateMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.models.business_settings import BusinessSettings
from app.models.locations import Location
from app.models.number_sequences import NumberSequence
from app.models.pharmacy_profile import PharmacyProfile

__all__ = [
    "Base",
    "BusinessSettings",
    "CreatedAtMixin",
    "Location",
    "NumberSequence",
    "PharmacyProfile",
    "TimestampAndUpdateMixin",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
]
