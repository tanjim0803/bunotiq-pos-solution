"use client";

/**
 * The quotation line editor.
 *
 * **A line carries no price.** The editor asks for the medicine, the
 * quantity, the unit and the discount, and the server prices the rest
 * (ACC-16). A price field here would be a field the server ignores, and
 * a field that is accepted and ignored is a field that invites a client
 * to trust it.
 *
 * **A batch is optional.** A quotation may be for the medicine without
 * pinning a batch — the customer was quoted a price for the medicine,
 * not for a box on a shelf. The server does **not** run the FEFO
 * selection for a quotation, because a quote that silently picked a
 * batch would be promising a batch the customer never agreed to.
 *
 * **The discount is a percentage number.** `10.0000` is 10%. It is an
 * *intent* the operator applies, not a price, and the server prices it
 * the same way it prices the POS's manual discount.
 *
 * The medicines, batches and units come from the API and only from the
 * API — a hardcoded branch or a hand-written batch number would be a
 * line the server refuses.
 */

import { useMemo } from "react";
import { Plus, Trash2 } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { isWholeQuantity } from "@/lib/validators";
import {
  listMedicines,
  listMedicineBatches,
  listUnits,
  type Batch,
  type Medicine,
  type Unit,
} from "@/lib/api/catalogue";

/** One line as the editor holds it. */
export type QuotationLine = {
  /** The row's key in React's list. */
  key: string;
  medicine_id: string;
  batch_id: string;
  unit_id: string;
  /** The quantity as the operator typed it. */
  quantity: string;
  /** The discount as the operator typed it — a percentage number. */
  discount_percent: string;
  note: string;
};

let lineCounter = 0;

/** A fresh, empty line. */
export function newQuotationLine(): QuotationLine {
  lineCounter += 1;
  return {
    key: `quo-line-${lineCounter}`,
    medicine_id: "",
    batch_id: "",
    unit_id: "",
    quantity: "",
    discount_percent: "0.0000",
    note: "",
  };
}

/** Whether a line is complete enough to send. */
export function lineIsComplete(line: QuotationLine): boolean {
  return Boolean(
    line.medicine_id && line.unit_id && isWholeQuantity(line.quantity),
  );
}

type QuotationLinesProps = {
  lines: QuotationLine[];
  onChange: (lines: QuotationLine[]) => void;
};

export function QuotationLines({ lines, onChange }: QuotationLinesProps) {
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

  function update(key: string, patch: Partial<QuotationLine>) {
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
        onClick={() => onChange([...lines, newQuotationLine()])}
      >
        <Plus className="size-3.5" strokeWidth={2} />
        {t("quotations.addLine")}
      </ActionButton>
    </div>
  );
}

type LineRowProps = {
  line: QuotationLine;
  index: number;
  medicineOptions: { value: string; label: string }[];
  unitOptions: { value: string; label: string }[];
  onChange: (patch: Partial<QuotationLine>) => void;
  onRemove: () => void;
  removable: boolean;
};

function LineRow({
  line,
  index,
  medicineOptions,
  unitOptions,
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
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-medicine`}
          >
            {t("quotations.medicine")}
          </label>
          <select
            id={`${line.key}-medicine`}
            value={line.medicine_id}
            onChange={(event) =>
              onChange({ medicine_id: event.target.value, batch_id: "" })
            }
            className="h-10 w-full cursor-pointer appearance-none rounded-md border border-line bg-surface-input px-3 text-[13px] text-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
          >
            <option value="">{t("quotations.selectMedicine")}</option>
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
            {t("quotations.batch")}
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
                ? t("quotations.noBatch")
                : t("quotations.pickMedicineFirst")}
            </option>
            {batchOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-unit`}
          >
            {t("quotations.unit")}
          </label>
          <select
            id={`${line.key}-unit`}
            value={line.unit_id}
            disabled={!line.medicine_id}
            onChange={(event) => onChange({ unit_id: event.target.value })}
            className="h-10 w-full cursor-pointer appearance-none rounded-md border border-line bg-surface-input px-3 text-[13px] text-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="">
              {line.medicine_id
                ? t("quotations.selectUnit")
                : t("quotations.pickMedicineFirst")}
            </option>
            {unitOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-quantity`}
          >
            {t("common.quantity")}
          </label>
          <TextField
            id={`${line.key}-quantity`}
            type="number"
            step="1"
            min="0"
            placeholder="0"
            value={line.quantity}
            onChange={(event) => onChange({ quantity: event.target.value })}
          />
        </div>

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-discount`}
          >
            {t("quotations.discountPercent")}
          </label>
          <TextField
            id={`${line.key}-discount`}
            type="number"
            step="0.0001"
            min="0"
            max="100"
            placeholder="0.0000"
            value={line.discount_percent}
            onChange={(event) =>
              onChange({ discount_percent: event.target.value })
            }
          />
        </div>

        <div className="min-w-0">
          <label
            className="mb-1.5 block text-[11.5px] font-medium text-body"
            htmlFor={`${line.key}-note`}
          >
            {t("common.notes")}
          </label>
          <TextField
            id={`${line.key}-note`}
            maxLength={500}
            value={line.note}
            onChange={(event) => onChange({ note: event.target.value })}
          />
        </div>
      </div>

      <div className="mt-2 flex items-center justify-between">
        <span className="text-[11px] text-faint">
          {t("quotations.lineNumber", { number: index + 1 })}
        </span>
        {removable ? (
          <button
            type="button"
            onClick={onRemove}
            aria-label={t("quotations.removeLine")}
            className="inline-flex items-center gap-1.5 rounded-sm px-1.5 py-1 text-[11.5px] text-faint transition-colors hover:bg-negative/10 hover:text-negative"
          >
            <Trash2 className="size-3.5" strokeWidth={2} />
            {t("quotations.removeLine")}
          </button>
        ) : null}
      </div>
    </div>
  );
}
