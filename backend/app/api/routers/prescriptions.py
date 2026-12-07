"""The Prescribing group's endpoints — prescriptions, the line editor, the
print and the dispensings.

**The PHI gating is the security-sensitive part of this module.** Three
permissions split the read:

- `prescriptions.view` — the fact that a prescription exists, what it
  prescribes and whether it has been dispensed. A Cashier holds this, so
  the till can sell against a prescription.
- `prescriptions.clinical_notes.view` — the age, the gender, the diagnosis
  and the clinical notes. A Cashier does **not** hold this.

The gate is applied **in the service**, not in the response model: the
detail builder simply does not put the PHI keys into the payload when the
permission is absent. A response model alone cannot express "absent, not
null" — `None` and "not provided" are the same thing to Pydantic, and a
`null` still tells the reader that a note exists and is empty (DEC-9).

The list response carries **no PHI at all**, so there is nothing to strip
from it.

Every mutation requires the CSRF token, and every mutation is audited.
"""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    Query,
    Response,
    UploadFile,
    status,
)

from app.core.errors import ApiError
from app.core.permissions import CLINICAL_NOTES_PERMISSION
from app.database.session import SessionDep
from app.dependencies.auth import (
    CurrentUser,
    RequirePermission,
    require_csrf,
)
from app.schemas.common import DataResponse
from app.schemas.prescriptions import (
    ActionResult,
    AttachmentSummary,
    DispensingCreate,
    DispensingDetail,
    DispensingSummary,
    PrescriptionCreate,
    PrescriptionDetail,
    PrescriptionListItem,
    PrescriptionPrintPayload,
    PrescriptionUpdate,
)
from app.services import attachment_service, dispensing_service, prescription_service

router = APIRouter(tags=["prescriptions"])

_view = RequirePermission("prescriptions.view")
_create = RequirePermission("prescriptions.create")
_dispense = RequirePermission("prescriptions.dispense")
_attach = RequirePermission("prescriptions.attach")
_print = RequirePermission("prescriptions.print")


def _content_disposition(file_name: str) -> str:
    """The `Content-Disposition` header for an attachment.

    The name is **quoted**, and a name that carries a quote or a control
    character would break the header apart, so those characters are
    removed. The RFC 5987 `filename*` form carries the name as it was
    actually given, which matters here: a prescription image is often
    named in Bangla, and an ASCII-only header would lose it.
    """
    safe = "".join(
        character
        for character in file_name
        if character.isprintable() and character not in '"\\'
    ).strip()
    quoted = safe.replace("\\", "_").replace('"', "_") or "attachment"

    encoded = quote(safe or "attachment", safe="")
    return f"inline; filename=\"{quoted}\"; filename*=UTF-8''{encoded}"


def _require_idempotency_key(value: str | None) -> str:
    """The `Idempotency-Key` header, which is required on a create.

    The key is generated **once per logical operation** and reused on every
    retry. A missing key is a validation failure, not a silent
    non-idempotent write (api-contracts §1.6).
    """
    if value is None or not value.strip():
        raise ApiError(
            "validation.failed",
            "The Idempotency-Key header is required.",
            params={"header": "Idempotency-Key"},
        )
    return value.strip()


def _may_view_clinical_notes(user: CurrentUser) -> bool:
    """Whether the reader holds the clinical-notes permission."""
    return user.has_permission(CLINICAL_NOTES_PERMISSION)


@router.get(
    "/prescriptions",
    response_model=list[PrescriptionListItem],
    dependencies=[Depends(_view)],
)
async def list_prescriptions(
    session: SessionDep,
    user: CurrentUser,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    priority: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[PrescriptionListItem]:
    """The prescriptions, newest first.

    The list response carries **no PHI**: there is no `patient_age`, no
    `patient_gender`, no `clinical_notes` and no `diagnosed_condition` key
    at all — not even as `null` (DEC-9).
    """
    rows, _total = await prescription_service.list_prescriptions(
        session,
        customer_id=customer_id,
        status=status,
        priority=priority,
        search=search,
        page=page,
        page_size=page_size,
    )
    return [PrescriptionListItem(**row) for row in rows]


@router.post(
    "/prescriptions",
    response_model=DataResponse[PrescriptionDetail],
    response_model_exclude_unset=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_create), Depends(require_csrf)],
)
async def create_prescription(
    session: SessionDep,
    user: CurrentUser,
    payload: PrescriptionCreate,
    response: Response,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> DataResponse[PrescriptionDetail]:
    """Record a new prescription.

    The `prescription_number` is **server-minted** from the `prescription`
    sequence, and `valid_until` is **derived** from the issue date and the
    validity window. Neither is accepted from the client.
    """
    key = _require_idempotency_key(idempotency_key)

    prescription, already_created = await prescription_service.create_prescription(
        session,
        created_by=user.staff_member_id,
        customer_id=payload.customer_id,
        patient_name=payload.patient_name,
        patient_age=payload.patient_age,
        patient_gender=payload.patient_gender,
        patient_contact=payload.patient_contact,
        doctor_name=payload.doctor_name,
        doctor_registration_no=payload.doctor_registration_no,
        hospital_or_clinic=payload.hospital_or_clinic,
        issue_date=payload.issue_date,
        validity_days=payload.validity_days,
        priority=payload.priority,
        notes=payload.notes,
        clinical_notes=payload.clinical_notes,
        diagnosed_condition=payload.diagnosed_condition,
        items=[
            prescription_service.ItemInput(
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                unit_id=item.unit_id,
                dosage=item.dosage,
                frequency=item.frequency,
                duration=item.duration,
                instructions=item.instructions,
                sort_order=item.sort_order,
                notes=item.notes,
            )
            for item in payload.items
        ],
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK

    body = await prescription_service.detail_payload(
        session,
        prescription,
        can_view_clinical_notes=_may_view_clinical_notes(user),
    )
    await session.commit()
    return DataResponse(data=PrescriptionDetail(**body))


@router.get(
    "/prescriptions/{prescription_id}",
    response_model=DataResponse[PrescriptionDetail],
    response_model_exclude_unset=True,
    dependencies=[Depends(_view)],
)
async def get_prescription(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
) -> DataResponse[PrescriptionDetail]:
    """One prescription, in full.

    The clinical fields are **absent** unless the reader holds
    `prescriptions.clinical_notes.view`. A reader without it is **not**
    refused — the rest of the prescription is legitimately readable, and a
    missing clinical note is not an error (api-contracts §7.2).
    """
    prescription = await prescription_service.get_prescription(session, prescription_id)
    body = await prescription_service.detail_payload(
        session,
        prescription,
        can_view_clinical_notes=_may_view_clinical_notes(user),
    )
    return DataResponse(data=PrescriptionDetail(**body))


@router.patch(
    "/prescriptions/{prescription_id}",
    response_model=DataResponse[PrescriptionDetail],
    response_model_exclude_unset=True,
    dependencies=[Depends(_create), Depends(require_csrf)],
)
async def update_prescription(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
    payload: PrescriptionUpdate,
) -> DataResponse[PrescriptionDetail]:
    """Change a prescription.

    A prescription is editable **only while nothing has been dispensed**.
    After a dispense it is an authorisation that has already been acted
    upon, so it freezes with `409 prescription.already_dispensed`.

    The lines are **replaced**: a line the client omits is cancelled, never
    deleted.
    """
    prescription = await prescription_service.update_prescription(
        session,
        prescription_id,
        can_view_clinical_notes=_may_view_clinical_notes(user),
        patient_name=payload.patient_name,
        patient_age=payload.patient_age,
        patient_gender=payload.patient_gender,
        patient_contact=payload.patient_contact,
        doctor_name=payload.doctor_name,
        doctor_registration_no=payload.doctor_registration_no,
        hospital_or_clinic=payload.hospital_or_clinic,
        issue_date=payload.issue_date,
        validity_days=payload.validity_days,
        priority=payload.priority,
        status=payload.status,
        notes=payload.notes,
        clinical_notes=payload.clinical_notes,
        diagnosed_condition=payload.diagnosed_condition,
        items=(
            [
                prescription_service.UpdateItemInput(
                    medicine_id=item.medicine_id,
                    quantity=item.quantity,
                    unit_id=item.unit_id,
                    dosage=item.dosage,
                    frequency=item.frequency,
                    duration=item.duration,
                    instructions=item.instructions,
                    sort_order=item.sort_order,
                    notes=item.notes,
                )
                for item in payload.items
            ]
            if payload.items is not None
            else None
        ),
    )
    await session.commit()

    body = await prescription_service.detail_payload(
        session,
        prescription,
        can_view_clinical_notes=_may_view_clinical_notes(user),
    )
    return DataResponse(data=PrescriptionDetail(**body))


@router.post(
    "/prescriptions/{prescription_id}/print",
    response_model=DataResponse[PrescriptionPrintPayload],
    response_model_exclude_unset=True,
    dependencies=[Depends(_print), Depends(require_csrf)],
)
async def print_prescription(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
) -> DataResponse[PrescriptionPrintPayload]:
    """The rendered content of a prescription.

    The clinical notes are included **only** when the reader holds
    `prescriptions.clinical_notes.view`. A print for a receipt excludes
    them; a print for dispensing includes them (DEC-9).
    """
    prescription = await prescription_service.get_prescription(session, prescription_id)
    body = await prescription_service.print_payload(
        session,
        prescription,
        can_view_clinical_notes=_may_view_clinical_notes(user),
    )
    return DataResponse(data=PrescriptionPrintPayload(**body))


@router.get(
    "/prescriptions/{prescription_id}/dispensings",
    response_model=list[DispensingSummary],
    dependencies=[Depends(_view)],
)
async def list_dispensings(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
) -> list[DispensingSummary]:
    """The dispensings made against a prescription."""
    rows = await dispensing_service.list_dispensings(session, prescription_id)
    return [DispensingSummary(**row) for row in rows]


@router.post(
    "/prescriptions/{prescription_id}/dispensings",
    response_model=DataResponse[DispensingDetail],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_dispense), Depends(require_csrf)],
)
async def create_dispensing(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
    payload: DispensingCreate,
    response: Response,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> DataResponse[DispensingDetail]:
    """Dispense against a prescription.

    The dispense and the sale are written in **one transaction**: there is
    no window in which stock has left the shelf without an invoice.

    No client price, discount or total is read — the server prices the
    dispense from the batch's `selling_price` and the customer's group
    discount, exactly as it prices a till sale.
    """
    key = _require_idempotency_key(idempotency_key)

    dispensing, already_created = await dispensing_service.create_dispensing(
        session,
        prescription_id=prescription_id,
        dispensed_by=user.staff_member_id,
        customer_id=payload.customer_id,
        payment_method_id=payload.payment_method_id,
        amount=payload.amount,
        reference_number=payload.reference_number,
        notes=payload.notes,
        items=[
            dispensing_service.DispenseLineInput(
                prescription_item_id=item.prescription_item_id,
                quantity=item.quantity,
            )
            for item in payload.items
        ],
        idempotency_key=key,
    )

    if already_created:
        response.status_code = status.HTTP_200_OK

    body = await dispensing_service.dispensing_payload(session, dispensing)
    await session.commit()
    return DataResponse(data=DispensingDetail(**body))


@router.get(
    "/dispensings/{dispensing_id}",
    response_model=DataResponse[DispensingDetail],
    dependencies=[Depends(_view)],
)
async def get_dispensing(
    session: SessionDep,
    user: CurrentUser,
    dispensing_id: uuid.UUID,
) -> DataResponse[DispensingDetail]:
    """One dispensing, in full, with its lines."""
    dispensing = await dispensing_service.get_dispensing(session, dispensing_id)
    body = await dispensing_service.dispensing_payload(session, dispensing)
    return DataResponse(data=DispensingDetail(**body))


@router.get(
    "/prescriptions/{prescription_id}/attachments",
    response_model=list[AttachmentSummary],
    dependencies=[Depends(_view)],
)
async def list_attachments(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
) -> list[AttachmentSummary]:
    """The attachments of one prescription.

    The metadata only. The bytes come from the content endpoint, which
    audits every read.
    """
    await prescription_service.get_prescription(session, prescription_id)
    rows = await attachment_service.list_attachments(session, prescription_id)
    return [
        AttachmentSummary(**attachment_service.attachment_payload(row)) for row in rows
    ]


@router.post(
    "/prescriptions/{prescription_id}/attachments",
    response_model=DataResponse[AttachmentSummary],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_attach), Depends(require_csrf)],
)
async def upload_attachment(
    session: SessionDep,
    user: CurrentUser,
    prescription_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="The file to attach.")],
    description: Annotated[str | None, Form()] = None,
) -> DataResponse[AttachmentSummary]:
    """Attach a file to a prescription.

    The file is stored under a **generated** name. The uploaded name is
    kept as metadata for display and is never used as a path.

    A refused upload — a disallowed type, a file whose bytes do not match
    its declared type, or one over the size limit — writes **no file**.
    """
    await prescription_service.get_prescription(session, prescription_id)

    row = await attachment_service.create_attachment(
        session,
        prescription_id=prescription_id,
        uploaded_by=user.staff_member_id,
        content_type=file.content_type,
        filename=file.filename,
        description=description,
        reader=file,
    )
    await session.commit()
    return DataResponse(
        data=AttachmentSummary(**attachment_service.attachment_payload(row))
    )


@router.get(
    "/attachments/{attachment_id}/content",
    dependencies=[Depends(_view)],
    response_class=Response,
)
async def read_attachment(
    session: SessionDep,
    user: CurrentUser,
    attachment_id: uuid.UUID,
) -> Response:
    """The bytes of one attachment.

    **Every read is audited** — the row is written before the bytes are
    returned, so a read that is not recorded is a read that cannot be
    accounted for (F-53).

    The response is `no-store, private`: a prescription image is clinical
    material and must not survive in a device's cache after the device has
    left the pharmacy.
    """
    row, data = await attachment_service.read_attachment(
        session,
        attachment_id=attachment_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()

    return Response(
        content=data,
        media_type=row.content_type,
        headers={
            "Content-Disposition": _content_disposition(row.file_name),
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_attach), Depends(require_csrf)],
)
async def delete_attachment(
    session: SessionDep,
    user: CurrentUser,
    attachment_id: uuid.UUID,
) -> Response:
    """Remove an attachment and its bytes."""
    await attachment_service.delete_attachment(
        session,
        attachment_id=attachment_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["ActionResult", "router"]
