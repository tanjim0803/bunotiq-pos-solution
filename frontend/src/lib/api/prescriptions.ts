/**
 * The prescriptions API.
 *
 * **The PHI fields are optional here for a reason.** The server omits
 * them entirely — absent, not `null` — for a reader without
 * `prescriptions.clinical_notes.view`. The frontend must therefore
 * **test for the key's presence**, not for a value: a `null` means "the
 * reader may see the notes and there are none", and an absent key means
 * "the reader may not see the notes at all" (DEC-9).
 */

import { del, get, patch, post, upload } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDate,
  IsoDateTime,
  Money,
  Quantity,
} from "@/lib/api/types";

/**
 * A fresh idempotency key.
 *
 * The server **requires** an `Idempotency-Key` header when a
 * prescription is created. A repeat of the same key returns the
 * original prescription instead of creating a second one, so a
 * double-tap on the save button cannot double a prescription.
 */
export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `key-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** One prescription, as the list shows it. Carries **no PHI**. */
export type PrescriptionListItem = {
  id: string;
  prescription_number: string;
  customer_id: string | null;
  patient_name: string;
  patient_contact: string | null;
  doctor_name: string | null;
  doctor_registration_no: string | null;
  hospital_or_clinic: string | null;
  issue_date: IsoDate;
  valid_until: IsoDate;
  status: string;
  priority: string;
  item_count: number;
  dispensed_item_count: number;
  created_by: string | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One prescribed medicine. */
export type PrescriptionItem = {
  id: string;
  medicine_id: string;
  medicine_name: string;
  quantity: Quantity;
  /** Server-derived from the posted dispensings. */
  dispensed_quantity: Quantity;
  unit_id: string;
  dosage: string | null;
  frequency: string | null;
  duration: string | null;
  instructions: string | null;
  status: string;
  notes: string | null;
  sort_order: number;
};

/**
 * One prescription, in full.
 *
 * The four PHI fields are **optional** — they are absent from the
 * response when the reader may not see them.
 */
export type PrescriptionDetail = PrescriptionListItem & {
  patient_age?: number | null;
  patient_gender?: string | null;
  clinical_notes?: string | null;
  diagnosed_condition?: string | null;
  validity_days: number;
  notes: string | null;
  items: PrescriptionItem[];
};

/** The rendered content of a prescription. */
export type PrescriptionPrintPayload = {
  prescription_number: string;
  patient_name: string;
  patient_age?: number | null;
  patient_gender?: string | null;
  doctor_name?: string | null;
  doctor_registration_no?: string | null;
  hospital_or_clinic?: string | null;
  issue_date: IsoDate;
  valid_until: IsoDate;
  priority: string;
  notes?: string | null;
  clinical_notes?: string | null;
  diagnosed_condition?: string | null;
  items: PrescriptionItem[];
};

/** One line of the line editor. */
export type PrescriptionItemInput = {
  medicine_id: string;
  quantity: string;
  unit_id: string;
  dosage?: string | null;
  frequency?: string | null;
  duration?: string | null;
  instructions?: string | null;
  sort_order?: number;
  notes?: string | null;
};

/** The body of a prescription create. */
export type PrescriptionCreate = {
  customer_id?: string | null;
  patient_name: string;
  patient_age?: number | null;
  patient_gender?: string | null;
  patient_contact?: string | null;
  doctor_name?: string | null;
  doctor_registration_no?: string | null;
  hospital_or_clinic?: string | null;
  issue_date?: IsoDate | null;
  validity_days?: number;
  priority?: string;
  notes?: string | null;
  clinical_notes?: string | null;
  diagnosed_condition?: string | null;
  items: PrescriptionItemInput[];
};

/** The body of a prescription patch. */
export type PrescriptionUpdate = Partial<
  Omit<PrescriptionCreate, "customer_id">
>;

/** One dispensing. */
export type DispensingSummary = {
  id: string;
  dispensing_number: string;
  prescription_id: string;
  prescription_number: string | null;
  sale_id: string | null;
  customer_id: string | null;
  customer_name: string | null;
  status: string;
  total_amount: Money;
  item_count: number;
  dispensed_at: IsoDateTime;
  dispensed_by: string | null;
  created_at: IsoDateTime;
};

/** One line of a dispensing. */
export type DispensingItem = {
  id: string;
  prescription_item_id: string | null;
  medicine_id: string;
  medicine_name: string;
  batch_id: string;
  sale_item_id: string | null;
  quantity: Quantity;
  unit_price: Money;
  line_total: Money;
};

/** One dispensing, in full. */
export type DispensingDetail = DispensingSummary & {
  notes: string | null;
  items: DispensingItem[];
};

/** The body of a dispensing request. */
export type DispensingCreate = {
  customer_id?: string | null;
  payment_method_id?: string | null;
  amount?: string | null;
  reference_number?: string | null;
  notes?: string | null;
  items: {
    prescription_item_id: string;
    quantity?: string | null;
  }[];
};

/** One attachment's metadata. */
export type AttachmentSummary = {
  id: string;
  prescription_id: string;
  file_name: string;
  content_type: string;
  file_size: number;
  file_hash: string;
  description: string | null;
  uploaded_by: string;
  created_at: IsoDateTime;
};

/** The prescriptions, newest first. */
export function listPrescriptions(query?: {
  customer_id?: string;
  status?: string;
  priority?: string;
  search?: string;
  page?: number;
  page_size?: number;
}): Promise<PrescriptionListItem[]> {
  return get<PrescriptionListItem[]>("/prescriptions", query);
}

/** One prescription, in full. */
export function getPrescription(
  id: string,
): Promise<DataResponse<PrescriptionDetail>> {
  return get<DataResponse<PrescriptionDetail>>(`/prescriptions/${id}`);
}

/** Record a new prescription. The number is minted by the server. */
export function createPrescription(
  body: PrescriptionCreate,
  idempotencyKey?: string,
): Promise<DataResponse<PrescriptionDetail>> {
  return post<DataResponse<PrescriptionDetail>>("/prescriptions", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/**
 * Change a prescription.
 *
 * Legal only while nothing has been dispensed — after a dispense it
 * freezes with `409 prescription.already_dispensed`.
 */
export function updatePrescription(
  id: string,
  body: PrescriptionUpdate,
): Promise<DataResponse<PrescriptionDetail>> {
  return patch<DataResponse<PrescriptionDetail>>(`/prescriptions/${id}`, body);
}

/** The rendered content of a prescription. */
export function printPrescription(
  id: string,
): Promise<DataResponse<PrescriptionPrintPayload>> {
  return post<DataResponse<PrescriptionPrintPayload>>(
    `/prescriptions/${id}/print`,
  );
}

/** The dispensings made against a prescription. */
export function listDispensings(
  prescriptionId: string,
): Promise<DispensingSummary[]> {
  return get<DispensingSummary[]>(`/prescriptions/${prescriptionId}/dispensings`);
}

/** One dispensing, in full. */
export function getDispensing(
  id: string,
): Promise<DataResponse<DispensingDetail>> {
  return get<DataResponse<DispensingDetail>>(`/dispensings/${id}`);
}

/**
 * Dispense against a prescription.
 *
 * The server prices the dispense from the batch's selling price and the
 * customer's group discount. No client price is sent, because none is
 * read.
 */
export function createDispensing(
  prescriptionId: string,
  body: DispensingCreate,
): Promise<DataResponse<DispensingDetail>> {
  return post<DataResponse<DispensingDetail>>(
    `/prescriptions/${prescriptionId}/dispensings`,
    body,
  );
}

/** The attachments of one prescription. */
export function listAttachments(
  prescriptionId: string,
): Promise<AttachmentSummary[]> {
  return get<AttachmentSummary[]>(`/prescriptions/${prescriptionId}/attachments`);
}

/** Attach a file to a prescription. */
export function uploadAttachment(
  prescriptionId: string,
  file: File,
  description?: string | null,
): Promise<DataResponse<AttachmentSummary>> {
  const form = new FormData();
  form.append("file", file);
  if (description) form.append("description", description);

  return upload<DataResponse<AttachmentSummary>>(
    `/prescriptions/${prescriptionId}/attachments`,
    form,
  );
}

/** The bytes of one attachment. The URL is served with no caching. */
export function attachmentContentUrl(attachmentId: string): string {
  return `/api/v1/attachments/${attachmentId}/content`;
}

/** Remove an attachment and its bytes. */
export function deleteAttachment(id: string): Promise<void> {
  return del<void>(`/attachments/${id}`);
}
