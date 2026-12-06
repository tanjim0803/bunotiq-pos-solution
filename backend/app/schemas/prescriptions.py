"""Prescription, line-editor and dispensing bodies.

This module holds the Prescribing group's request and response shapes.

**The PHI rule drives the shape of this file.** Three fields — `patient_age`,
`patient_gender` and `clinical_notes` (plus `diagnosed_condition`) — carry
protected health information. A reader without
`prescriptions.clinical_notes.view` must not be able to tell whether the
field is *empty* or *hidden*, so:

- The **list** response carries **no PHI fields at all**. `PrescriptionListItem`
  simply has no `patient_age`, no `patient_gender`, no `clinical_notes` and no
  `diagnosed_condition` attributes, so `model_dump()` cannot emit them.
- The **detail** response carries them **only** when the reader holds the
  permission. When it does not, the keys are **absent** — not `null`.

That distinction is the whole point: `"clinical_notes": null` still tells the
reader that a clinical note exists and is empty, while a missing key tells
them nothing. `permission.phi_denied` is **not** raised for a missing field
(api-contracts §7.2) — it is reserved for an explicit PHI-only resource
request.

The other three rules:

- **`prescription_number` is never client-writable.** The server mints it
  from the `prescription` sequence.
- **`dispensed_quantity` is never client-writable.** It is derived from the
  posted dispensings.
- **`valid_until` is never client-writable.** It is `issue_date +
  validity_days`, computed by the server.
"""

import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, Field

# --- the line editor --------------------------------------------------------


class PrescriptionItemCreate(BaseModel):
    """One prescribed medicine.

    The line editor carries exactly the clinical detail: `medicine_id`,
    `quantity`, `unit_id`, `dosage`, `frequency`, `duration`,
    `instructions`, `sort_order` and `notes`.

    There is **no `route`** — the data dictionary lists fifteen columns on
    `prescription_items` and a route is not one of them.

    `dispensed_quantity` is **absent by design** — the server derives it from
    the posted dispensings.
    """

    medicine_id: uuid.UUID
    quantity: str = Field(min_length=1)
    unit_id: uuid.UUID
    dosage: str | None = Field(default=None, max_length=120)
    frequency: str | None = Field(default=None, max_length=120)
    duration: str | None = Field(default=None, max_length=120)
    instructions: str | None = None
    sort_order: int = Field(default=0, ge=0)
    notes: str | None = None


class PrescriptionItemUpdate(BaseModel):
    """A change to one prescribed medicine. Every field is optional."""

    medicine_id: uuid.UUID | None = None
    quantity: str | None = Field(default=None, min_length=1)
    unit_id: uuid.UUID | None = None
    dosage: str | None = Field(default=None, max_length=120)
    frequency: str | None = Field(default=None, max_length=120)
    duration: str | None = Field(default=None, max_length=120)
    instructions: str | None = None
    sort_order: int | None = Field(default=None, ge=0)
    notes: str | None = None


# --- the prescription --------------------------------------------------------


class PrescriptionCreate(BaseModel):
    """A new prescription.

    `prescription_number` and `valid_until` are **absent** — the server mints
    the number and computes the expiry from `issue_date` and
    `validity_days`.
    """

    customer_id: uuid.UUID | None = None
    patient_name: str = Field(min_length=1, max_length=200)
    #: An **age at issue**, never a date of birth (DEC-8).
    patient_age: int | None = Field(default=None, ge=0, le=150)
    patient_gender: str | None = Field(default=None, max_length=20)
    patient_contact: str | None = Field(default=None, max_length=30)
    doctor_name: str | None = Field(default=None, max_length=200)
    doctor_registration_no: str | None = Field(default=None, max_length=100)
    hospital_or_clinic: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    validity_days: int = Field(default=30, ge=1, le=365)
    priority: str = "normal"
    notes: str | None = None
    clinical_notes: str | None = None
    diagnosed_condition: str | None = None
    items: list[PrescriptionItemCreate] = Field(min_length=1)


class PrescriptionUpdate(BaseModel):
    """A change to a prescription. Every field is optional.

    The lines are **replaced**, not merged: a line the client omits is
    **cancelled**, never deleted (a prescription that has been acted upon is
    a record of what happened).

    A prescription is editable **only while nothing has been dispensed**.
    """

    patient_name: str | None = Field(default=None, min_length=1, max_length=200)
    patient_age: int | None = Field(default=None, ge=0, le=150)
    patient_gender: str | None = Field(default=None, max_length=20)
    patient_contact: str | None = Field(default=None, max_length=30)
    doctor_name: str | None = Field(default=None, max_length=200)
    doctor_registration_no: str | None = Field(default=None, max_length=100)
    hospital_or_clinic: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    validity_days: int | None = Field(default=None, ge=1, le=365)
    priority: str | None = None
    status: str | None = None
    notes: str | None = None
    clinical_notes: str | None = None
    diagnosed_condition: str | None = None
    items: list[PrescriptionItemCreate] | None = None


class PrescriptionListItem(BaseModel):
    """One prescription, as the prescription list shows it.

    **This model carries no PHI at all.** There is no `patient_age`, no
    `patient_gender`, no `clinical_notes` and no `diagnosed_condition`
    attribute, so a list response cannot leak them — not even as `null`
    (DEC-9).
    """

    id: uuid.UUID
    prescription_number: str
    customer_id: uuid.UUID | None
    patient_name: str
    patient_contact: str | None
    doctor_name: str | None
    issue_date: date
    valid_until: date
    status: str
    priority: str
    item_count: int
    dispensed_item_count: int
    created_by: uuid.UUID | None
    created_at: str
    updated_at: str


class PrescriptionItemSummary(BaseModel):
    """One prescribed medicine.

    `dispensed_quantity` is server-derived and is always present — it is
    not PHI.
    """

    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    quantity: str
    dispensed_quantity: str
    unit_id: uuid.UUID
    dosage: str | None
    frequency: str | None
    duration: str | None
    instructions: str | None
    status: str
    notes: str | None
    sort_order: int


class PrescriptionDetail(PrescriptionListItem):
    """One prescription, in full, with its lines.

    The PHI fields (`patient_age`, `patient_gender`, `clinical_notes`,
    `diagnosed_condition`) are **absent** unless the reader holds
    `prescriptions.clinical_notes.view`. They are declared here as optional
    so a permitted response serialises them — but the **service** removes the
    keys entirely for a reader without the permission, so they are *absent*,
    not `null`.

    The route sets `response_model_exclude_unset=True`, which is what makes
    the distinction hold: the model is built from the service's dict with
    `**body`, so a key the service omitted was never *set* and is therefore
    left out of the response — while a permitted reader who genuinely has no
    note still sees `"clinical_notes": null`.
    """

    patient_age: int | None = None
    patient_gender: str | None = None
    clinical_notes: str | None = None
    diagnosed_condition: str | None = None
    validity_days: int
    notes: str | None
    items: list[PrescriptionItemSummary]


# --- printing ---------------------------------------------------------------


class PrescriptionPrintPayload(BaseModel):
    """The rendered content of a prescription.

    The **print** payload is checked at render time (DEC-9): a print for a
    receipt excludes the clinical notes, a print for dispensing includes
    them. The permission is the same one the detail view uses.

    As on the detail, the route sets `response_model_exclude_unset=True`,
    so the PHI keys are **absent** for a reader without the permission
    rather than present-and-null.
    """

    prescription_number: str
    patient_name: str
    patient_age: int | None = None
    patient_gender: str | None = None
    doctor_name: str | None = None
    doctor_registration_no: str | None = None
    hospital_or_clinic: str | None = None
    issue_date: date
    valid_until: date
    priority: str
    notes: str | None = None
    clinical_notes: str | None = None
    diagnosed_condition: str | None = None
    items: list[PrescriptionItemSummary]


# --- dispensing -------------------------------------------------------------


class DispensingLineRequest(BaseModel):
    """One line of a dispensing request.

    The **quantity** is optional — omitting it means "dispense whatever is
    still owed on this line", which is the common case for a partial
    dispense. The **price** is deliberately **absent**: the server prices
    the dispense from the batch's `selling_price` and the customer's group
    discount, exactly as it prices a till sale.
    """

    prescription_item_id: uuid.UUID
    quantity: str | None = Field(default=None, min_length=1)


class DispensingCreate(BaseModel):
    """Dispense against a prescription.

    The `prescription_id` is **not** here — the path carries it, and a
    body that repeated it would be a second source of truth for the same
    fact.

    The payment is optional — a dispense on a cash-on-delivery order or a
    prescription on account is legitimate, and the sale is posted unpaid.
    """

    customer_id: uuid.UUID | None = None
    payment_method_id: uuid.UUID | None = None
    amount: str | None = Field(default=None, min_length=1)
    reference_number: str | None = None
    notes: str | None = None
    items: list[DispensingLineRequest] = Field(min_length=1)


class DispensingItemSummary(BaseModel):
    """One line of a dispensing."""

    id: uuid.UUID
    prescription_item_id: uuid.UUID | None
    medicine_id: uuid.UUID
    medicine_name: str
    batch_id: uuid.UUID
    sale_item_id: uuid.UUID | None
    quantity: str
    unit_price: str
    line_total: str


class DispensingSummary(BaseModel):
    """One dispensing, as the dispensing list shows it."""

    id: uuid.UUID
    dispensing_number: str
    prescription_id: uuid.UUID
    prescription_number: str | None
    sale_id: uuid.UUID | None
    customer_id: uuid.UUID | None
    customer_name: str | None
    status: str
    total_amount: str
    item_count: int
    dispensed_at: str
    dispensed_by: uuid.UUID | None
    created_at: str


class DispensingDetail(DispensingSummary):
    """One dispensing, in full, with its lines."""

    notes: str | None
    items: list[DispensingItemSummary]


# --- attachments -------------------------------------------------------------


class AttachmentSummary(BaseModel):
    """One attachment's metadata.

    The `stored_path` is **not** here. It is a server-side detail, and a
    client that learns the on-disk layout is one step closer to guessing
    another path. The bytes come from
    `GET /api/v1/attachments/{id}/content`, which audits every read.
    """

    id: uuid.UUID
    prescription_id: uuid.UUID
    file_name: str
    content_type: str
    file_size: int
    file_hash: str
    description: str | None
    uploaded_by: uuid.UUID
    created_at: str


# --- shared ------------------------------------------------------------------


class ActionResult(BaseModel):
    """The outcome of a lifecycle action."""

    id: uuid.UUID
    status: str
    updated_at: str

    @classmethod
    def of(cls, resource: Any) -> ActionResult:
        """Build the result from a resource carrying an id and a status."""
        return cls(
            id=resource.id,
            status=resource.status,
            updated_at=resource.updated_at.isoformat(),
        )
