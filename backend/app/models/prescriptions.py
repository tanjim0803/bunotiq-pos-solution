"""`prescriptions` — the clinical record that authorises a dispense.

**This table carries PHI.** Three columns in it — `patient_age`,
`patient_gender` and `clinical_notes` — are read only with
`prescriptions.clinical_notes.view`, which a Cashier does not hold (F-08,
ACC-8). They are excluded from list responses **entirely**: absent, not
null. A null field is indistinguishable from a hidden one, and a list
response that carried `clinical_notes: null` would still have leaked the
*existence* of a clinical note to every reader of the payload.

`patient_age` is an **age at issue**, never a date of birth (DEC-8).
`customers.date_of_birth` stays null and the customer record never carries
it. A birth date is a permanent identifier; an age is a fact about the day
the prescription was written.

Expiry runs as a **scheduled job**, not a lazy read-time check (DEC-17).
The job marks the record `expired` so it is *visible* as expired, and
writes a System-attributed audit row. It never deletes the record.
"""

import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampAndUpdateMixin, UUIDPrimaryKeyMixin

#: The prescription lifecycle.
PRESCRIPTION_STATUS_RECEIVED = "received"
PRESCRIPTION_STATUS_PARTIALLY_DISPENSED = "partially_dispensed"
PRESCRIPTION_STATUS_DISPENSED = "dispensed"
PRESCRIPTION_STATUS_CANCELLED = "cancelled"
PRESCRIPTION_STATUS_EXPIRED = "expired"

PRESCRIPTION_STATUSES = (
    PRESCRIPTION_STATUS_RECEIVED,
    PRESCRIPTION_STATUS_PARTIALLY_DISPENSED,
    PRESCRIPTION_STATUS_DISPENSED,
    PRESCRIPTION_STATUS_CANCELLED,
    PRESCRIPTION_STATUS_EXPIRED,
)

#: The statuses a dispense may still be made against.
DISPENSABLE_STATUSES = (
    PRESCRIPTION_STATUS_RECEIVED,
    PRESCRIPTION_STATUS_PARTIALLY_DISPENSED,
)

#: The urgency of a prescription.
PRIORITY_NORMAL = "normal"
PRIORITY_URGENT = "urgent"

PRESCRIPTION_PRIORITIES = (PRIORITY_NORMAL, PRIORITY_URGENT)

#: The default validity window (DEC-17).
DEFAULT_VALIDITY_DAYS = 30


class Prescription(UUIDPrimaryKeyMixin, TimestampAndUpdateMixin, Base):
    __tablename__ = "prescriptions"

    __table_args__ = (
        CheckConstraint(
            "status IN ('received','partially_dispensed','dispensed','cancelled',"
            "'expired')",
            name="status",
        ),
        CheckConstraint("priority IN ('normal','urgent')", name="priority"),
        CheckConstraint("validity_days > 0", name="validity_days"),
        CheckConstraint("valid_until >= issue_date", name="valid_until"),
        Index(
            "uq_prescriptions_prescription_number", "prescription_number", unique=True
        ),
        Index("ix_prescriptions_patient_name", "patient_name"),
        Index("ix_prescriptions_customer_id", "customer_id"),
        Index("ix_prescriptions_status_issue_date", "status", "issue_date"),
        # The expiry job reads exactly these rows.
        Index(
            "ix_prescriptions_valid_until",
            "valid_until",
            postgresql_where=text("status IN ('received','partially_dispensed')"),
        ),
        Index(
            "uq_prescriptions_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    #: `RX-{YYYY}-{NNNN}`. Server-minted.
    prescription_number: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )

    patient_name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: PHI — `prescriptions.clinical_notes.view` only.
    patient_age: Mapped[int | None] = mapped_column(Integer)
    #: PHI — `prescriptions.clinical_notes.view` only.
    patient_gender: Mapped[str | None] = mapped_column(String(20))
    patient_contact: Mapped[str | None] = mapped_column(String(30))

    doctor_name: Mapped[str | None] = mapped_column(String(200))
    doctor_registration_no: Mapped[str | None] = mapped_column(String(100))
    hospital_or_clinic: Mapped[str | None] = mapped_column(String(200))

    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    validity_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=str(DEFAULT_VALIDITY_DAYS)
    )
    #: issue_date + validity_days.
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=PRESCRIPTION_STATUS_RECEIVED
    )
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=PRIORITY_NORMAL
    )

    #: Non-clinical notes. Not PHI-gated.
    notes: Mapped[str | None] = mapped_column(Text)
    #: PHI — `prescriptions.clinical_notes.view` only.
    clinical_notes: Mapped[str | None] = mapped_column(Text)
    #: PHI — `prescriptions.clinical_notes.view` only.
    diagnosed_condition: Mapped[str | None] = mapped_column(Text)

    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
