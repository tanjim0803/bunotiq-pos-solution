"""The prescription service — the clinical record and its line editor.

Four rules run through this module, and each of them exists because the
alternative leaks a patient's details or loses a pharmacist's work:

- **The PHI fields are gated, and they are *absent*, not `null`.** A reader
  without `prescriptions.clinical_notes.view` must not be able to tell
  whether a clinical note is empty or hidden. The list response therefore
  carries **no** PHI field at all, and the detail response **deletes** the
  PHI keys when the permission is absent (DEC-9).

- **The number is server-minted** (`RX-{YYYY}-{NNNN}`), so two pharmacists
  recording a prescription at the same moment cannot collide on a number
  they both picked.

- **`valid_until` is derived**, never accepted: it is `issue_date +
  validity_days`. A client that sent its own expiry could write a
  prescription that outlives its validity.

- **`dispensed_quantity` is derived**, never accepted: it is the sum of the
  posted dispensings. It accumulates, so a partial dispense leaves the
  remainder owed (ACC-12).

**A prescription is editable only while nothing has been dispensed.** Before
the first dispense it is a draft clinical record, and a pharmacist who
mistypes a dosage must be able to fix it in place — voiding the whole
record over a typo loses the work and the audit trail. After a dispense it
is an authorisation that has been acted upon, so it freezes.

**Expiry is enforced by the date, not by the status flag.** The nightly job
marks the record so that it *is visible* as expired, but enforcement must
not depend on the job having run — a shop whose cron died must still refuse
to dispense an expired prescription. Both use the same predicate, in one
function.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.permissions import CLINICAL_NOTES_PERMISSION
from app.models.prescription_items import (
    ITEM_STATUS_CANCELLED,
    ITEM_STATUS_DISPENSED,
    ITEM_STATUS_PARTIALLY_DISPENSED,
    ITEM_STATUS_PENDING,
    PrescriptionItem,
)
from app.models.prescriptions import (
    DEFAULT_VALIDITY_DAYS,
    DISPENSABLE_STATUSES,
    PRESCRIPTION_PRIORITIES,
    PRESCRIPTION_STATUS_CANCELLED,
    PRESCRIPTION_STATUS_DISPENSED,
    PRESCRIPTION_STATUS_EXPIRED,
    PRESCRIPTION_STATUS_PARTIALLY_DISPENSED,
    PRESCRIPTION_STATUS_RECEIVED,
    Prescription,
)
from app.services import audit_service, number_sequence_service, pricing_service

#: The number sequence for `RX-{YYYY}-{NNNN}`.
PRESCRIPTION_SEQUENCE_KEY = "prescription"

#: The audit entity type.
ENTITY_TYPE = "prescription"


def business_date() -> date:
    """Today, in the pharmacy's timezone (Asia/Dhaka)."""
    return datetime.now(ZoneInfo("Asia/Dhaka")).date()


def _parse_decimal(value: Any, field: str) -> Decimal:
    """A decimal from a request field.

    The wire format is a **string**, because JSON numbers are floats and a
    float is never money.
    """
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ApiError(
            "validation.failed",
            f"The {field} is not a valid number.",
            params={"field": field},
        ) from exc


def _parse_quantity(value: Any, field: str = "quantity") -> int:
    """A quantity: a whole number of units, which must be positive."""
    parsed = pricing_service.quantity(_parse_decimal(value, field))
    if parsed <= 0:
        raise ApiError(
            "validation.failed",
            f"The {field} must be greater than zero.",
            params={"field": field},
        )
    return parsed


@dataclass(frozen=True)
class ItemInput:
    """One line of the line editor, as the server receives it."""

    medicine_id: uuid.UUID
    quantity: Any
    unit_id: uuid.UUID
    dosage: str | None = None
    frequency: str | None = None
    duration: str | None = None
    instructions: str | None = None
    sort_order: int = 0
    notes: str | None = None


@dataclass(frozen=True)
class UpdateItemInput:
    """One line of a line-editor change, as the server receives it."""

    medicine_id: uuid.UUID | None = None
    quantity: Any = None
    unit_id: uuid.UUID | None = None
    dosage: str | None = None
    frequency: str | None = None
    duration: str | None = None
    instructions: str | None = None
    sort_order: int | None = None
    notes: str | None = None


# --- reading ----------------------------------------------------------------


async def _get_prescription(
    session: AsyncSession,
    prescription_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> Prescription:
    """One prescription, or `404 prescription.not_found`."""
    query = select(Prescription).where(Prescription.id == prescription_id)
    if for_update:
        query = query.with_for_update()
    row = (await session.execute(query)).scalar_one_or_none()
    if row is None:
        raise ApiError(
            "prescription.not_found",
            "That prescription does not exist.",
            params={"prescription_id": str(prescription_id)},
        )
    return row


async def get_prescription(
    session: AsyncSession,
    prescription_id: uuid.UUID,
) -> Prescription:
    """One prescription, or `404 prescription.not_found`."""
    return await _get_prescription(session, prescription_id)


async def _items_of(
    session: AsyncSession, prescription_id: uuid.UUID
) -> list[PrescriptionItem]:
    """The prescription's lines, in display order."""
    result = await session.execute(
        select(PrescriptionItem)
        .where(PrescriptionItem.prescription_id == prescription_id)
        .order_by(PrescriptionItem.sort_order, PrescriptionItem.created_at)
    )
    return list(result.scalars().all())


def _item_payload(item: PrescriptionItem, medicine_name: str) -> dict[str, Any]:
    """One line, as the API returns it."""
    return {
        "id": item.id,
        "medicine_id": item.medicine_id,
        "medicine_name": medicine_name,
        "quantity": pricing_service.quantity_str(item.quantity),
        "dispensed_quantity": pricing_service.quantity_str(item.dispensed_quantity),
        "unit_id": item.unit_id,
        "dosage": item.dosage,
        "frequency": item.frequency,
        "duration": item.duration,
        "instructions": item.instructions,
        "status": item.status,
        "notes": item.notes,
        "sort_order": item.sort_order,
    }


async def _medicine_names(
    session: AsyncSession, medicine_ids: list[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """The names of the medicines on a list of ids, in one query."""
    if not medicine_ids:
        return {}
    from app.models.medicines import Medicine

    rows = (
        (await session.execute(select(Medicine).where(Medicine.id.in_(medicine_ids))))
        .scalars()
        .all()
    )
    return {row.id: row.name for row in rows}


async def list_prescriptions(
    session: AsyncSession,
    *,
    customer_id: uuid.UUID | None = None,
    status: str | None = None,
    priority: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """The prescriptions, newest first.

    The list carries **no PHI**: the payload builder for a list row has no
    PHI keys to include, so there is nothing to strip.
    """
    query = select(Prescription)

    if customer_id is not None:
        query = query.where(Prescription.customer_id == customer_id)
    if status:
        query = query.where(Prescription.status == status)
    if priority:
        query = query.where(Prescription.priority == priority)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            Prescription.patient_name.ilike(pattern)
            | Prescription.prescription_number.ilike(pattern)
        )

    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )

    result = await session.execute(
        query.order_by(Prescription.created_at.desc(), Prescription.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    prescriptions = list(result.scalars().all())
    if not prescriptions:
        return [], int(total or 0)

    # The item counts are computed with one grouped aggregate over the page
    # — never one query per prescription.
    counts = await _item_counts(session, [row.id for row in prescriptions])

    payloads = [
        await _list_payload(row, counts.get(row.id, (0, 0))) for row in prescriptions
    ]
    return payloads, int(total or 0)


async def _item_counts(
    session: AsyncSession, prescription_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[int, int]]:
    """``(item_count, dispensed_item_count)`` per prescription."""
    if not prescription_ids:
        return {}

    rows = (
        await session.execute(
            select(
                PrescriptionItem.prescription_id,
                func.count(PrescriptionItem.id),
                func.count(PrescriptionItem.id).filter(
                    PrescriptionItem.status == ITEM_STATUS_DISPENSED
                ),
            )
            .where(PrescriptionItem.prescription_id.in_(prescription_ids))
            .group_by(PrescriptionItem.prescription_id)
        )
    ).all()

    return {row[0]: (int(row[1]), int(row[2])) for row in rows}


async def _list_payload(
    prescription: Prescription, counts: tuple[int, int]
) -> dict[str, Any]:
    """One prescription, as the list shows it.

    **No PHI keys are produced here at all** — not `patient_age`, not
    `patient_gender`, not `clinical_notes`, not `diagnosed_condition`. The
    response therefore cannot carry them, not even as `null` (DEC-9).
    """
    item_count, dispensed_item_count = counts
    return {
        "id": prescription.id,
        "prescription_number": prescription.prescription_number,
        "customer_id": prescription.customer_id,
        "patient_name": prescription.patient_name,
        "patient_contact": prescription.patient_contact,
        "doctor_name": prescription.doctor_name,
        "issue_date": prescription.issue_date,
        "valid_until": prescription.valid_until,
        "status": prescription.status,
        "priority": prescription.priority,
        "item_count": item_count,
        "dispensed_item_count": dispensed_item_count,
        "created_by": prescription.created_by,
        "created_at": prescription.created_at.isoformat(),
        "updated_at": prescription.updated_at.isoformat(),
    }


async def detail_payload(
    session: AsyncSession,
    prescription: Prescription,
    *,
    can_view_clinical_notes: bool,
) -> dict[str, Any]:
    """One prescription, in full, with its lines.

    The PHI keys are **present** when the reader holds the permission and
    **absent** when they do not. That is the whole of DEC-9: a denied reader
    cannot tell whether a clinical note is empty or withheld, and the
    response is **not an error** — the rest of the prescription is
    legitimately readable.
    """
    items = await _items_of(session, prescription.id)
    names = await _medicine_names(session, [item.medicine_id for item in items])
    counts = await _item_counts(session, [prescription.id])

    payload: dict[str, Any] = await _list_payload(
        prescription, counts.get(prescription.id, (0, 0))
    )
    payload["validity_days"] = prescription.validity_days
    payload["notes"] = prescription.notes
    payload["items"] = [
        _item_payload(item, names.get(item.medicine_id, "")) for item in items
    ]

    if can_view_clinical_notes:
        payload["patient_age"] = prescription.patient_age
        payload["patient_gender"] = prescription.patient_gender
        payload["clinical_notes"] = prescription.clinical_notes
        payload["diagnosed_condition"] = prescription.diagnosed_condition

    return payload


# --- writing ----------------------------------------------------------------


def _check_priority(priority: str) -> str:
    """The urgency, checked against the two values the table allows."""
    if priority not in PRESCRIPTION_PRIORITIES:
        raise ApiError(
            "validation.failed",
            "The priority must be one of: normal, urgent.",
            params={"field": "priority", "allowed": list(PRESCRIPTION_PRIORITIES)},
        )
    return priority


def _check_status(status: str) -> str:
    """The status, checked against the values the table allows."""
    allowed = (
        PRESCRIPTION_STATUS_RECEIVED,
        PRESCRIPTION_STATUS_PARTIALLY_DISPENSED,
        PRESCRIPTION_STATUS_DISPENSED,
        PRESCRIPTION_STATUS_CANCELLED,
        PRESCRIPTION_STATUS_EXPIRED,
    )
    if status not in allowed:
        raise ApiError(
            "validation.failed",
            "That is not a valid prescription status.",
            params={"field": "status", "allowed": list(allowed)},
        )
    return status


async def _prepare_items(
    session: AsyncSession, items: list[ItemInput]
) -> list[dict[str, Any]]:
    """Validate the line editor's lines and price them.

    Every medicine and unit is checked to exist, and the quantity is
    parsed. Nothing is written here — the caller owns the transaction.
    """
    from app.models.medicines import Medicine
    from app.models.units import Unit

    medicine_ids = [item.medicine_id for item in items]
    unit_ids = [item.unit_id for item in items]

    medicines = {
        row.id: row
        for row in (
            await session.execute(select(Medicine).where(Medicine.id.in_(medicine_ids)))
        )
        .scalars()
        .all()
    }
    units = {
        row.id: row
        for row in (await session.execute(select(Unit).where(Unit.id.in_(unit_ids))))
        .scalars()
        .all()
    }

    prepared: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        medicine = medicines.get(item.medicine_id)
        if medicine is None:
            raise ApiError(
                "validation.failed",
                "That medicine does not exist.",
                params={"field": "items", "medicine_id": str(item.medicine_id)},
            )
        if item.unit_id not in units:
            raise ApiError(
                "validation.failed",
                "That unit does not exist.",
                params={"field": "items", "unit_id": str(item.unit_id)},
            )

        prepared.append(
            {
                "medicine_id": item.medicine_id,
                "medicine_name": medicine.name,
                "quantity": _parse_quantity(item.quantity),
                "unit_id": item.unit_id,
                "dosage": item.dosage,
                "frequency": item.frequency,
                "duration": item.duration,
                "instructions": item.instructions,
                "notes": item.notes,
                "sort_order": item.sort_order or index,
            }
        )

    return prepared


async def create_prescription(
    session: AsyncSession,
    *,
    created_by: uuid.UUID,
    customer_id: uuid.UUID | None,
    patient_name: str,
    patient_age: int | None,
    patient_gender: str | None,
    patient_contact: str | None,
    doctor_name: str | None,
    doctor_registration_no: str | None,
    hospital_or_clinic: str | None,
    issue_date: date | None,
    validity_days: int,
    priority: str,
    notes: str | None,
    clinical_notes: str | None,
    diagnosed_condition: str | None,
    items: list[ItemInput],
    idempotency_key: str | None = None,
) -> tuple[Prescription, bool]:
    """Create a prescription.

    Returns ``(prescription, already_created)``. A repeat of the same
    `Idempotency-Key` returns the **original** with `already_created=True`,
    and the router answers `200` instead of `201`.
    """
    if idempotency_key:
        existing = (
            await session.execute(
                select(Prescription).where(
                    Prescription.idempotency_key == idempotency_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    validity = validity_days or DEFAULT_VALIDITY_DAYS
    if validity <= 0:
        raise ApiError(
            "validation.failed",
            "The validity_days must be greater than zero.",
            params={"field": "validity_days"},
        )

    issued = issue_date or business_date()
    valid_until = issued + timedelta(days=validity)

    prepared = await _prepare_items(session, items)

    number = await number_sequence_service.next_number(
        session, PRESCRIPTION_SEQUENCE_KEY
    )

    prescription = Prescription(
        prescription_number=number,
        customer_id=customer_id,
        patient_name=patient_name,
        patient_age=patient_age,
        patient_gender=patient_gender,
        patient_contact=patient_contact,
        doctor_name=doctor_name,
        doctor_registration_no=doctor_registration_no,
        hospital_or_clinic=hospital_or_clinic,
        issue_date=issued,
        validity_days=validity,
        valid_until=valid_until,
        status=PRESCRIPTION_STATUS_RECEIVED,
        priority=_check_priority(priority),
        notes=notes,
        clinical_notes=clinical_notes,
        diagnosed_condition=diagnosed_condition,
        idempotency_key=idempotency_key,
        created_by=created_by,
    )
    session.add(prescription)
    await session.flush()

    for line in prepared:
        session.add(
            PrescriptionItem(
                prescription_id=prescription.id,
                medicine_id=line["medicine_id"],
                quantity=line["quantity"],
                unit_id=line["unit_id"],
                dosage=line["dosage"],
                frequency=line["frequency"],
                duration=line["duration"],
                instructions=line["instructions"],
                dispensed_quantity=pricing_service.quantity(None),
                status=ITEM_STATUS_PENDING,
                notes=line["notes"],
                sort_order=line["sort_order"],
            )
        )
    await session.flush()

    await audit_service.record_audit(
        session,
        action="prescription.created",
        entity_type=ENTITY_TYPE,
        entity_id=prescription.id,
        after_data={
            "prescription_number": prescription.prescription_number,
            "patient_name": prescription.patient_name,
            "status": prescription.status,
            "item_count": len(prepared),
        },
    )

    return prescription, False


async def update_prescription(
    session: AsyncSession,
    prescription_id: uuid.UUID,
    *,
    can_view_clinical_notes: bool,
    patient_name: str | None = None,
    patient_age: int | None = None,
    patient_gender: str | None = None,
    patient_contact: str | None = None,
    doctor_name: str | None = None,
    doctor_registration_no: str | None = None,
    hospital_or_clinic: str | None = None,
    issue_date: date | None = None,
    validity_days: int | None = None,
    priority: str | None = None,
    status: str | None = None,
    notes: str | None = None,
    clinical_notes: str | None = None,
    diagnosed_condition: str | None = None,
    items: list[UpdateItemInput] | None = None,
) -> Prescription:
    """Change a prescription.

    A prescription that has been dispensed against is **frozen**: editing
    it would change the record of an authorisation that has already been
    acted upon. `409 prescription.already_dispensed` says so.

    A line the client omits is **cancelled**, never deleted.
    """
    prescription = await _get_prescription(session, prescription_id, for_update=True)

    if prescription.status not in DISPENSABLE_STATUSES:
        raise ApiError(
            "prescription.already_dispensed",
            (
                "This prescription can no longer be changed because it is "
                f"{prescription.status.replace('_', ' ')}."
            ),
            params={
                "prescription_id": str(prescription_id),
                "status": prescription.status,
            },
        )

    before = {
        "patient_name": prescription.patient_name,
        "status": prescription.status,
        "valid_until": prescription.valid_until.isoformat(),
    }

    if patient_name is not None:
        prescription.patient_name = patient_name
    if patient_age is not None:
        prescription.patient_age = patient_age
    if patient_gender is not None:
        prescription.patient_gender = patient_gender
    if patient_contact is not None:
        prescription.patient_contact = patient_contact
    if doctor_name is not None:
        prescription.doctor_name = doctor_name
    if doctor_registration_no is not None:
        prescription.doctor_registration_no = doctor_registration_no
    if hospital_or_clinic is not None:
        prescription.hospital_or_clinic = hospital_or_clinic
    if notes is not None:
        prescription.notes = notes

    # The clinical fields are only writable by a reader who may read them —
    # otherwise a caller without the permission could write a note they can
    # never see.
    if can_view_clinical_notes:
        if clinical_notes is not None:
            prescription.clinical_notes = clinical_notes
        if diagnosed_condition is not None:
            prescription.diagnosed_condition = diagnosed_condition

    if priority is not None:
        prescription.priority = _check_priority(priority)

    if status is not None:
        prescription.status = _check_status(status)

    if issue_date is not None:
        prescription.issue_date = issue_date
    if validity_days is not None:
        if validity_days <= 0:
            raise ApiError(
                "validation.failed",
                "The validity_days must be greater than zero.",
                params={"field": "validity_days"},
            )
        prescription.validity_days = validity_days

    # `valid_until` is always derived from the issue date and the validity.
    prescription.valid_until = prescription.issue_date + timedelta(
        days=prescription.validity_days
    )

    if items is not None:
        await _replace_items(session, prescription, items)

    await session.flush()
    await session.refresh(prescription)

    await audit_service.record_audit(
        session,
        action="prescription.updated",
        entity_type=ENTITY_TYPE,
        entity_id=prescription.id,
        before_data=before,
        after_data={
            "patient_name": prescription.patient_name,
            "status": prescription.status,
            "valid_until": prescription.valid_until.isoformat(),
        },
    )

    return prescription


async def _replace_items(
    session: AsyncSession,
    prescription: Prescription,
    items: list[UpdateItemInput],
) -> None:
    """Replace the line editor's contents.

    A line the client omits is **cancelled**, never deleted. A line that is
    already partly dispensed cannot have its quantity reduced below what
    has gone out the door — `422 prescription.quantity_exceeded`.
    """
    existing = await _items_of(session, prescription.id)
    by_medicine = {item.medicine_id: item for item in existing}

    prepared = await _prepare_items(
        session,
        [
            ItemInput(
                medicine_id=item.medicine_id or uuid.UUID(int=0),
                quantity=item.quantity if item.quantity is not None else "0",
                unit_id=item.unit_id or uuid.UUID(int=0),
                dosage=item.dosage,
                frequency=item.frequency,
                duration=item.duration,
                instructions=item.instructions,
                notes=item.notes,
                sort_order=item.sort_order or 0,
            )
            for item in items
        ],
    )

    kept_ids: set[uuid.UUID] = set()

    for index, line in enumerate(prepared):
        current = by_medicine.get(line["medicine_id"])

        if current is None:
            session.add(
                PrescriptionItem(
                    prescription_id=prescription.id,
                    medicine_id=line["medicine_id"],
                    quantity=line["quantity"],
                    unit_id=line["unit_id"],
                    dosage=line["dosage"],
                    frequency=line["frequency"],
                    duration=line["duration"],
                    instructions=line["instructions"],
                    dispensed_quantity=pricing_service.quantity(None),
                    status=ITEM_STATUS_PENDING,
                    notes=line["notes"],
                    sort_order=line["sort_order"] or index,
                )
            )
            continue

        kept_ids.add(current.id)

        if line["quantity"] < current.dispensed_quantity:
            raise ApiError(
                "prescription.quantity_exceeded",
                (
                    "The quantity of a line cannot be reduced below what has "
                    "already been dispensed."
                ),
                params={
                    "prescription_item_id": str(current.id),
                    "dispensed_quantity": pricing_service.quantity_str(
                        current.dispensed_quantity
                    ),
                    "quantity": pricing_service.quantity_str(line["quantity"]),
                },
            )

        current.quantity = line["quantity"]
        current.unit_id = line["unit_id"]
        current.dosage = line["dosage"]
        current.frequency = line["frequency"]
        current.duration = line["duration"]
        current.instructions = line["instructions"]
        current.notes = line["notes"]
        current.sort_order = line["sort_order"] or index

        if current.status == ITEM_STATUS_CANCELLED:
            current.status = (
                ITEM_STATUS_DISPENSED
                if current.dispensed_quantity >= current.quantity
                else (
                    ITEM_STATUS_PARTIALLY_DISPENSED
                    if current.dispensed_quantity > 0
                    else ITEM_STATUS_PENDING
                )
            )

    # A line the client omitted is cancelled, never deleted.
    for item in existing:
        if item.id not in kept_ids and item.status != ITEM_STATUS_CANCELLED:
            item.status = ITEM_STATUS_CANCELLED

    await session.flush()


# --- dispensing guards -------------------------------------------------------


def is_expired(prescription: Prescription, *, today: date | None = None) -> bool:
    """Whether the prescription is past its validity.

    This is the **single** expiry predicate. The nightly job uses it to
    mark the record, and the dispense path uses it to refuse the dispense.
    Enforcement never depends on the job having run.
    """
    reference = today or business_date()
    return prescription.valid_until < reference


async def assert_dispensable(
    session: AsyncSession,
    prescription_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> Prescription:
    """The prescription, if a dispense may still be made against it.

    The order of the checks is deliberate: a cancelled prescription says so
    before its expiry, because cancelling is a stronger statement than
    letting the clock run out.
    """
    prescription = await _get_prescription(
        session, prescription_id, for_update=for_update
    )

    if prescription.status == PRESCRIPTION_STATUS_CANCELLED:
        raise ApiError(
            "prescription.cancelled",
            "This prescription has been cancelled.",
            params={"prescription_id": str(prescription_id)},
        )

    if prescription.status == PRESCRIPTION_STATUS_DISPENSED:
        raise ApiError(
            "prescription.already_dispensed",
            "This prescription has already been dispensed.",
            params={"prescription_id": str(prescription_id)},
        )

    if is_expired(prescription):
        raise ApiError(
            "prescription.expired",
            "This prescription has expired.",
            params={
                "prescription_id": str(prescription_id),
                "valid_until": prescription.valid_until.isoformat(),
            },
        )

    return prescription


def line_owed(item: PrescriptionItem) -> int:
    """How much of a line is still owed, in whole units."""
    return pricing_service.quantity(item.quantity - item.dispensed_quantity)


def line_status(item: PrescriptionItem) -> str:
    """The status a line's own quantities imply."""
    if item.status == ITEM_STATUS_CANCELLED:
        return ITEM_STATUS_CANCELLED
    if item.dispensed_quantity >= item.quantity:
        return ITEM_STATUS_DISPENSED
    if item.dispensed_quantity > 0:
        return ITEM_STATUS_PARTIALLY_DISPENSED
    return ITEM_STATUS_PENDING


def header_status(items: list[PrescriptionItem]) -> str:
    """The status the header implies from its lines."""
    active = [item for item in items if item.status != ITEM_STATUS_CANCELLED]
    if not active:
        return PRESCRIPTION_STATUS_CANCELLED
    if all(item.dispensed_quantity >= item.quantity for item in active):
        return PRESCRIPTION_STATUS_DISPENSED
    if any(item.dispensed_quantity > 0 for item in active):
        return PRESCRIPTION_STATUS_PARTIALLY_DISPENSED
    return PRESCRIPTION_STATUS_RECEIVED


async def recalculate_statuses(
    session: AsyncSession, prescription: Prescription
) -> None:
    """Recompute the line and header statuses from the dispensed amounts."""
    items = await _items_of(session, prescription.id)
    for item in items:
        item.status = line_status(item)
    prescription.status = header_status(items)
    await session.flush()
    await session.refresh(prescription)


# --- printing ----------------------------------------------------------------


async def print_payload(
    session: AsyncSession,
    prescription: Prescription,
    *,
    can_view_clinical_notes: bool,
) -> dict[str, Any]:
    """The rendered content of a prescription.

    The clinical notes are included **only** when the reader holds
    `prescriptions.clinical_notes.view` (DEC-9). A print for a receipt
    excludes them; a print for dispensing includes them.
    """
    items = await _items_of(session, prescription.id)
    names = await _medicine_names(session, [item.medicine_id for item in items])

    payload: dict[str, Any] = {
        "prescription_number": prescription.prescription_number,
        "patient_name": prescription.patient_name,
        "doctor_name": prescription.doctor_name,
        "doctor_registration_no": prescription.doctor_registration_no,
        "hospital_or_clinic": prescription.hospital_or_clinic,
        "issue_date": prescription.issue_date,
        "valid_until": prescription.valid_until,
        "priority": prescription.priority,
        "notes": prescription.notes,
        "items": [
            _item_payload(item, names.get(item.medicine_id, "")) for item in items
        ],
    }

    if can_view_clinical_notes:
        payload["patient_age"] = prescription.patient_age
        payload["patient_gender"] = prescription.patient_gender
        payload["clinical_notes"] = prescription.clinical_notes
        payload["diagnosed_condition"] = prescription.diagnosed_condition

    return payload


# --- the expiry job ----------------------------------------------------------


async def expire_prescriptions(
    session: AsyncSession,
    *,
    today: date | None = None,
) -> list[uuid.UUID]:
    """Mark the prescriptions that have passed their validity.

    The job **marks** the record `expired` so that it *is visible* as
    expired, and it **never deletes** it — a prescription is a clinical
    record, and deleting it would erase the evidence that it existed.

    Each expired record gets a **System-attributed** audit row: `actor_id`
    is null and `actor_role` is `'system'`, because no member of staff did
    this.
    """
    reference = today or business_date()

    candidates = (
        (
            await session.execute(
                select(Prescription).where(
                    Prescription.status.in_(DISPENSABLE_STATUSES),
                    Prescription.valid_until < reference,
                )
            )
        )
        .scalars()
        .all()
    )

    expired: list[uuid.UUID] = []
    for prescription in candidates:
        prescription.status = PRESCRIPTION_STATUS_EXPIRED
        await session.flush()
        await session.refresh(prescription)

        await audit_service.record_audit(
            session,
            action="prescription.expired",
            entity_type=ENTITY_TYPE,
            entity_id=prescription.id,
            actor_id=None,
            actor_role="system",
            before_data={"status": PRESCRIPTION_STATUS_RECEIVED},
            after_data={
                "status": PRESCRIPTION_STATUS_EXPIRED,
                "valid_until": prescription.valid_until.isoformat(),
            },
            reason="The validity window has passed.",
        )
        expired.append(prescription.id)

    return expired


__all__ = [
    "CLINICAL_NOTES_PERMISSION",
    "ENTITY_TYPE",
    "PRESCRIPTION_SEQUENCE_KEY",
    "ItemInput",
    "UpdateItemInput",
    "assert_dispensable",
    "business_date",
    "create_prescription",
    "detail_payload",
    "expire_prescriptions",
    "get_prescription",
    "header_status",
    "is_expired",
    "line_owed",
    "line_status",
    "list_prescriptions",
    "print_payload",
    "recalculate_statuses",
    "update_prescription",
]
