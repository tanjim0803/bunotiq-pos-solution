"use client";

/**
 * The line editor the three stock documents share.
 *
 * **A line is a (medicine, batch) pair and a quantity.** Every stock
 * write moves stock on a *batch* at a *location*, never on a medicine
 * in the abstract — the same box of paracetamol is not "40 tablets", it
 * is 40 tablets of batch `B-12` on the shelf in front of you. So the
 * editor asks for a medicine first and then offers that medicine's
 * batches.
 *
 * **The batches come from the API and only from the API.** The old
 * dialogs carried hardcoded branch names ("Main Pharmacy", "Downtown
 * Branch") and hand-written batch numbers. A transfer to a branch that
 * does not exist is not a transfer, and the server would refuse it
 * anyway — but the operator would have filled in the whole form first.
 *
 * **The quantity on the wire is positive.** The direction of an
 * adjustment comes from its *type*, not from the sign of the number.
 * The editor therefore asks for a magnitude and never offers a
 * negative field: "remove two" and "add minus two" are two readings of
 * one field, and a sign error becomes a stock error.
 *
 * The count is the odd one out: its quantity may be **empty**, and an
 * empty quantity means the line was **not counted** — not counted as
 * zero. The editor asks for that difference explicitly.
 */

import { useMemo } from "react";
import { Plus, Trash2 } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  listMedicines,
  listMedicineBatches,
  listUnits,
  type Batch,
  type Medicine,
  type Unit,
} from "@/lib/api/catalogue";

/** One line as the editor holds it. */
export type DocumentLine = {
  /** The row's key in React's list. */
  key: string;
  medicine_id: string;
  batch_id: string;
  /** The unit the quantity is counted in. Empty means "not chosen". */
  unit_id: string;
  /** The quantity as the operator typed it. Empty means "not counted". */
  quantity: string;
  note: string;
};

let lineCounter = 0;

/** A fresh, empty line. */
export function newLine(): DocumentLine {
  lineCounter += 1;
  return {
    key: `line-${lineCounter}`,
    medicine_id: "",
    batch_id: "",
    unit_id: "",
    quantity: "",
    note: "",
  };
}

/** The line's quantity as the server wants it. */
export function lineQuantity(line: DocumentLine): string | null {
  const trimmed = line.quantity.trim();
  if (!trimmed) return null;
  return trimmed;
}

type StockDocumentLinesProps = {
  lines: DocumentLine[];
  onChange: (lines: DocumentLine[]) => void;
  /**
   * Whether a line may be left without a quantity.
   *
   * Only a **count** may: "not counted" is a real answer there, and it
   * is the difference between a shelf that was left alone on purpose
   * and one that was left alone by accident.
   */
  allowEmptyQuantity?: boolean;
  /** Whether the line carries a note. */
  showNote?: boolean;
  /**
   * Whether the line names the unit the quantity is counted in.
   *
   * A **transfer** does, because the quantity travels between two
   * shelves in a unit and the receiving side has to know which one. An
   * adjustment and a count do not — their quantity is the shelf's own
   * base unit.
   */
  showUnit?: boolean;
};

export function StockDocumentLines({
  lines,
  onChange,
  allowEmptyQuantity = false,
  showNote = false,
  showUnit = false,
}: StockDocumentLinesProps) {
  const { t } = useMessages();

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ page_size: 100, sort: "name" }),
    [],
  );

  const units = useResource<Unit[]>(() => listUnits(), []);

  const medicineOptions = useMemo(
    () =>
      (medicines.data ?? []).map((medicine) => ({
        value: medicine.id,
        label: `${medicine.name} (${medicine.medicine_code})`,
      })),
    [medicines.data],
  );

  const unitOptions = useMemo(
    () =>
      (units.data ?? []).map((unit) => ({
        value: unit.id,
        label: unit.name,
      })),
    [units.data],
  );

  function update(key: string, patch: Partial<DocumentLine>) {
    onChange(
      lines.map((line) => (line.key === key ? { ...line, ...patch } : line)),
    );
  }

  return (
    <div className="space-y-3">
      {lines.map((line, index) => (
        <LineRow
          key={line.key}
          line={line}
          index={index}
          medicineOptions={medicineOptions}
          unitOptions={unitOptions}
          allowEmptyQuantity={allowEmptyQuantity}
          showNote={showNote}
          showUnit={showUnit}
          onChange={(patch) => update(line.key, patch)}
          onRemove={() =>
            onChange(lines.filter((entry) => entry.key !== line.key))
          }
          removable={lines.length > 1}
        />
      ))}

      <ActionButton
        variant="outline"
        size="sm"
        onClick={() => onChange([...lines, newLine()])}
      >
        <Plus className="size-3.5" strokeWidth={2} />
        {t("inventory.stockDocuments.addLine")}
      </ActionButton>
    </div>
  );
}

type LineRowProps = {
  line: DocumentLine;
  index: number;
  medicineOptions: { value: string; label: string }[];
  unitOptions: { value: string; label: string }[];
  allowEmptyQuantity: boolean;
  showNote: boolean;
  showUnit: boolean;
  onChange: (patch: Partial<DocumentLine>) => void;
  onRemove: () => void;
  removable: boolean;
};

function LineRow({
  line,
  index,
  medicineOptions,
  unitOptions,
  allowEmptyQuantity,
  showNote,
  showUnit,
  onChange,
  onRemove,
  removable,
}: LineRowProps) {
  const { t } = useMessages();

  // The batches of the chosen medicine. The server answers expiry
  // ascending, so the soonest is first.
  const batches = useResource<Batch[]>(
    () =>
      line.medicine_id
        ? listMedicineBatches(line.medicine_id)
        : Promise.resolve([]),
    [line.medicine_id],
  );

  const batchOptions = useMemo(
    () =>
      (batches.data ?? []).map((batch) => ({
        value: batch.id,
        label: batch.batch_number,
      })),
    [batches.data],
  );

  return (
    <div className="rounded-md border border-line bg-surface-soft p-3">
      <div
        className={
          showUnit
            ? "grid gap-3 sm:grid-cols-2"
            : "grid gap-3 sm:grid-cols-[1fr_1fr_auto]"
        }
      >
        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-medicine`}
          >
            {t("inventory.stockDocuments.medicine")}
          </label>
          <select
            id={`${line.key}-medicine`}
            value={line.medicine_id}
            onChange={(event) =>
              onChange({ medicine_id: event.target.value, batch_id: "" })
            }
            className="h-10 w-full cursor-pointer appearance-none rounded-md border border-line bg-surface-input px-3 text-[13px] text-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
          >
            <option value="">
              {t("inventory.stockDocuments.selectMedicine")}
            </option>
            {medicineOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-batch`}
          >
            {t("inventory.stockDocuments.batch")}
          </label>
          <select
            id={`${line.key}-batch`}
            value={line.batch_id}
            disabled={!line.medicine_id}
            onChange={(event) => onChange({ batch_id: event.target.value })}
            className="h-10 w-full cursor-pointer appearance-none rounded-md border border-line bg-surface-input px-3 text-[13px] text-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="">
              {line.medicine_id
                ? t("inventory.stockDocuments.selectBatch")
                : t("inventory.stockDocuments.pickMedicineFirst")}
            </option>
            {batchOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        {showUnit ? (
          <div className="min-w-0">
            <label
              className="mb-1.5 block text-[11.5px] font-medium text-body"
              htmlFor={`${line.key}-unit`}
            >
              {t("inventory.stockDocuments.unit")}
            </label>
            <select
              id={`${line.key}-unit`}
              value={line.unit_id}
              onChange={(event) => onChange({ unit_id: event.target.value })}
              className="h-10 w-full cursor-pointer appearance-none rounded-md border border-line bg-surface-input px-3 text-[13px] text-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
            >
              <option value="">
                {t("inventory.stockDocuments.selectUnit")}
              </option>
              {unitOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-quantity`}
          >
            {t("inventory.stockDocuments.quantity")}
          </label>
          <TextField
            id={`${line.key}-quantity`}
            type="number"
            step="0.001"
            min="0"
            placeholder={allowEmptyQuantity ? "—" : "0"}
            value={line.quantity}
            onChange={(event) => onChange({ quantity: event.target.value })}
          />
        </div>
      </div>

      {showNote ? (
        <div className="mt-3">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-note`}
          >
            {t("inventory.stockDocuments.note")}
          </label>
          <TextField
            id={`${line.key}-note`}
            value={line.note}
            maxLength={500}
            onChange={(event) => onChange({ note: event.target.value })}
          />
        </div>
      ) : null}

      <div className="mt-2 flex items-center justify-between">
        <span className="text-[11px] text-faint">
          {t("inventory.stockDocuments.lineNumber", { number: index + 1 })}
        </span>
        {removable ? (
          <button
            type="button"
            onClick={onRemove}
            aria-label={t("inventory.stockDocuments.removeLine")}
            className="inline-flex items-center gap-1.5 rounded-sm px-1.5 py-1 text-[11.5px] text-faint transition-colors hover:bg-negative/10 hover:text-negative"
          >
            <Trash2 className="size-3.5" strokeWidth={2} />
            {t("inventory.stockDocuments.removeLine")}
          </button>
        ) : null}
      </div>
    </div>
  );
}
