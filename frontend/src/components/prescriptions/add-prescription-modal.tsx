"use client";

/**
 * The add-prescription dialog — the **line editor**.
 *
 * The clinical detail is what makes a prescription a prescription, so
 * the editor carries the full line: the medicine, the quantity, the
 * unit, the dosage, the frequency, the duration, the instructions and
 * the sort order. There is **no route field** — the data dictionary
 * lists fifteen columns on a prescription line and a route is not one of
 * them.
 *
 * **`patient_age` is an age at issue**, never a date of birth
 * (DEC-8). The field is a number of years and is labelled as such.
 *
 * The prescription number and the expiry are **not** sent: the server
 * mints the number and computes `valid_until` from the issue date and
 * the validity days.
 */

import {
  forwardRef,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react";
import { Plus, Trash2 } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  createPrescription,
  type PrescriptionItemInput,
} from "@/lib/api/prescriptions";
import { listCustomers, type Customer } from "@/lib/api/customers";
import { listMedicines, listUnits, type Medicine, type Unit } from "@/lib/api/catalogue";

type AddPrescriptionModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the prescription is created, so the list can reload. */
  onSaved?: () => void;
};

/** One line being edited. */
type DraftLine = {
  medicine_id: string;
  quantity: string;
  unit_id: string;
  dosage: string;
  frequency: string;
  duration: string;
  instructions: string;
};

function emptyLine(unitId: string): DraftLine {
  return {
    medicine_id: "",
    quantity: "1",
    unit_id: unitId,
    dosage: "",
    frequency: "",
    duration: "",
    instructions: "",
  };
}

export function AddPrescriptionModal({
  open,
  onClose,
  onSaved,
}: AddPrescriptionModalProps) {
  const { t } = useMessages();
  const { key } = useFormReset(open);

  // The editor owns the save; the dialog's primary action calls it.
  const editor = useRef<PrescriptionEditorHandle>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("prescriptions.modal.title")}
      size="lg"
      onSubmit={() => {
        void editor.current?.save();
        return false;
      }}
      submitLabel={t("prescriptions.modal.save")}
    >
      <PrescriptionForm
        key={key}
        ref={editor}
        onSaved={onSaved}
        onClose={onClose}
      />
    </Modal>
  );
}

/** What the dialog's primary action can ask the editor to do. */
type PrescriptionEditorHandle = {
  /** Save the prescription. */
  save: () => Promise<void>;
};

/**
 * The line editor.
 *
 * It is a **separate component** so the dialog can remount it: the
 * `key` on it changes when the dialog opens, and a fresh mount starts
 * from the initial state — an empty form, one blank line.
 */
const PrescriptionForm = forwardRef<
  PrescriptionEditorHandle,
  {
    onSaved?: () => void;
    onClose: () => void;
  }
>(function PrescriptionForm({ onSaved, onClose }, ref) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ is_active: true, page_size: 100 }),
    [],
  );

  const units = useResource<Unit[]>(() => listUnits(), []);

  const customers = useResource<Customer[]>(
    () => listCustomers({ page_size: 100 }),
    [],
  );

  const [customerId, setCustomerId] = useState("");
  const [patientName, setPatientName] = useState("");
  const [patientAge, setPatientAge] = useState("");
  const [patientGender, setPatientGender] = useState("");
  const [patientContact, setPatientContact] = useState("");
  const [doctorName, setDoctorName] = useState("");
  const [doctorRegistration, setDoctorRegistration] = useState("");
  const [hospital, setHospital] = useState("");
  const [issueDate, setIssueDate] = useState("");
  const [validityDays, setValidityDays] = useState("30");
  const [priority, setPriority] = useState("normal");
  const [clinicalNotes, setClinicalNotes] = useState("");
  const [diagnosedCondition, setDiagnosedCondition] = useState("");
  /**
   * The lines the user has touched.
   *
   * `null` means "untouched", and the editor then shows **one blank
   * line**. It cannot seed that blank line into state on mount, because
   * the base unit arrives from the API afterwards — so the blank line
   * is *derived*, not stored, and the first edit writes the real list.
   */
  const [editedLines, setEditedLines] = useState<DraftLine[] | null>(null);

  const baseUnitId = useMemo(() => {
    const list = units.data ?? [];
    return list.find((unit) => unit.base_unit)?.id ?? list[0]?.id ?? "";
  }, [units.data]);

  const lines = useMemo(
    () =>
      editedLines ??
      (baseUnitId ? [emptyLine(baseUnitId)] : []),
    [editedLines, baseUnitId],
  );

  const medicineOptions = (medicines.data ?? []).map((medicine) => ({
    value: medicine.id,
    label: `${medicine.name}${
      medicine.strength ? ` — ${medicine.strength}` : ""
    }`,
  }));

  const unitOptions = (units.data ?? []).map((unit) => ({
    value: unit.id,
    label: unit.name,
  }));

  const customerOptions = (customers.data ?? []).map((customer) => ({
    value: customer.id,
    label: `${customer.name} — ${customer.customer_code}`,
  }));

  const priorityOptions = [
    { value: "normal", label: t("prescriptions.priority.normal") },
    { value: "urgent", label: t("prescriptions.priority.urgent") },
    { value: "critical", label: t("prescriptions.priority.critical") },
  ];

  function updateLine(index: number, patch: Partial<DraftLine>) {
    setEditedLines(
      lines.map((line, position) =>
        position === index ? { ...line, ...patch } : line,
      ),
    );
  }

  function addLine() {
    setEditedLines([...lines, emptyLine(baseUnitId)]);
  }

  function removeLine(index: number) {
    setEditedLines(
      lines.length === 1
        ? lines
        : lines.filter((_, position) => position !== index),
    );
  }

  async function save() {
    const items: PrescriptionItemInput[] = lines
      .filter((line) => line.medicine_id)
      .map((line, index) => ({
        medicine_id: line.medicine_id,
        quantity: line.quantity || "0",
        unit_id: line.unit_id || baseUnitId,
        dosage: line.dosage.trim() || null,
        frequency: line.frequency.trim() || null,
        duration: line.duration.trim() || null,
        instructions: line.instructions.trim() || null,
        sort_order: index,
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createPrescription({
        customer_id: customerId || null,
        patient_name: patientName.trim(),
        patient_age: patientAge ? Number(patientAge) : null,
        patient_gender: patientGender.trim() || null,
        patient_contact: patientContact.trim() || null,
        doctor_name: doctorName.trim() || null,
        doctor_registration_no: doctorRegistration.trim() || null,
        hospital_or_clinic: hospital.trim() || null,
        issue_date: issueDate || null,
        validity_days: Number(validityDays) || 30,
        priority,
        clinical_notes: clinicalNotes.trim() || null,
        diagnosed_condition: diagnosedCondition.trim() || null,
        items,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  useImperativeHandle(ref, () => ({ save: () => save() }));

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("prescriptions.modal.patientName")}
          placeholder={t("prescriptions.modal.patientName")}
          value={patientName}
          onChange={(event) => setPatientName(event.target.value)}
          data-autofocus
        />
        <SelectField
          label={t("prescriptions.modal.customer")}
          placeholder={t("prescriptions.modal.customer")}
          value={customerId}
          onChange={(event) => setCustomerId(event.target.value)}
          options={customerOptions}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("prescriptions.modal.patientAge")}
          type="text"
          inputMode="numeric"
          placeholder="0"
          value={patientAge}
          onChange={(event) => setPatientAge(event.target.value)}
        />
        <TextField
          label={t("prescriptions.modal.patientGender")}
          placeholder={t("prescriptions.modal.patientGender")}
          value={patientGender}
          onChange={(event) => setPatientGender(event.target.value)}
        />
        <TextField
          label={t("prescriptions.modal.patientContact")}
          placeholder={t("prescriptions.modal.patientContact")}
          value={patientContact}
          onChange={(event) => setPatientContact(event.target.value)}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("prescriptions.modal.doctorName")}
          placeholder={t("prescriptions.modal.doctorName")}
          value={doctorName}
          onChange={(event) => setDoctorName(event.target.value)}
        />
        <TextField
          label={t("prescriptions.modal.doctorRegistration")}
          placeholder={t("prescriptions.modal.doctorRegistration")}
          value={doctorRegistration}
          onChange={(event) => setDoctorRegistration(event.target.value)}
        />
        <TextField
          label={t("prescriptions.modal.hospital")}
          placeholder={t("prescriptions.modal.hospital")}
          value={hospital}
          onChange={(event) => setHospital(event.target.value)}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label={t("prescriptions.modal.issueDate")}
          type="date"
          value={issueDate}
          onChange={(event) => setIssueDate(event.target.value)}
        />
        <TextField
          label={t("prescriptions.modal.validityDays")}
          type="text"
          inputMode="numeric"
          placeholder="30"
          value={validityDays}
          onChange={(event) => setValidityDays(event.target.value)}
        />
        <SelectField
          label={t("prescriptions.modal.priority")}
          value={priority}
          onChange={(event) => setPriority(event.target.value)}
          options={priorityOptions}
        />
      </div>

      <div className="mt-4 space-y-3">
        {lines.map((line, index) => (
          <div
            key={index}
            className="rounded-md border border-line-soft bg-surface-soft p-3"
          >
            <div className="grid gap-3 sm:grid-cols-12">
              <div className="sm:col-span-4">
                <SelectField
                  label={t("prescriptions.modal.medicine")}
                  placeholder={t("prescriptions.modal.medicine")}
                  value={line.medicine_id}
                  onChange={(event) =>
                    updateLine(index, {
                      medicine_id: event.target.value,
                    })
                  }
                  options={medicineOptions}
                />
              </div>
              <div className="sm:col-span-2">
                <TextField
                  label={t("prescriptions.modal.quantity")}
                  type="number"
                  step="1"
                  min="0"
                  value={line.quantity}
                  onChange={(event) =>
                    updateLine(index, { quantity: event.target.value })
                  }
                />
              </div>
              <div className="sm:col-span-2">
                <SelectField
                  label={t("prescriptions.modal.unit")}
                  value={line.unit_id}
                  onChange={(event) =>
                    updateLine(index, { unit_id: event.target.value })
                  }
                  options={unitOptions}
                />
              </div>
              <div className="flex items-end sm:col-span-4 sm:justify-end">
                <button
                  type="button"
                  aria-label={t("prescriptions.modal.removeLine")}
                  onClick={() => removeLine(index)}
                  className="grid size-10 place-items-center rounded-md border border-line bg-panel text-faint transition-colors hover:border-line-strong hover:text-negative"
                >
                  <Trash2 className="size-4" strokeWidth={1.9} />
                </button>
              </div>
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <TextField
                label={t("prescriptions.dosage")}
                placeholder="1 tablet"
                value={line.dosage}
                onChange={(event) =>
                  updateLine(index, { dosage: event.target.value })
                }
              />
              <TextField
                label={t("prescriptions.frequency")}
                placeholder="Twice daily"
                value={line.frequency}
                onChange={(event) =>
                  updateLine(index, { frequency: event.target.value })
                }
              />
              <TextField
                label={t("prescriptions.duration")}
                placeholder="7 days"
                value={line.duration}
                onChange={(event) =>
                  updateLine(index, { duration: event.target.value })
                }
              />
            </div>

            <div className="mt-3">
              <TextField
                label={t("prescriptions.instructions")}
                placeholder={t("prescriptions.instructions")}
                value={line.instructions}
                onChange={(event) =>
                  updateLine(index, { instructions: event.target.value })
                }
              />
            </div>
          </div>
        ))}
      </div>

      <button
        type="button"
        onClick={addLine}
        className="mt-3 inline-flex items-center gap-1.5 text-[12.5px] font-medium text-brand-strong transition-opacity hover:opacity-80"
      >
        <Plus className="size-3.5" strokeWidth={2.2} />
        {t("prescriptions.modal.addLine")}
      </button>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <TextAreaField
          label={t("prescriptions.modal.diagnosedCondition")}
          placeholder={t("prescriptions.modal.diagnosedCondition")}
          rows={2}
          value={diagnosedCondition}
          onChange={(event) => setDiagnosedCondition(event.target.value)}
        />
        <TextAreaField
          label={t("prescriptions.modal.clinicalNotes")}
          placeholder={t("prescriptions.modal.clinicalNotes")}
          rows={2}
          value={clinicalNotes}
          onChange={(event) => setClinicalNotes(event.target.value)}
        />
      </div>

      {error ? (
        <p className="mt-3 text-[12px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      {busy ? (
        <p className="mt-3 text-[12px] text-muted-foreground">
          {t("common.loading")}
        </p>
      ) : null}
    </>
  );
});
