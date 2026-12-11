"use client";

/**
 * The create-purchase-order dialog.
 *
 * The order carries **lines**, and a line carries a medicine, a
 * quantity, a unit price and a unit. The total is **not** sent: the
 * server computes it from the lines, and a total the client could
 * send is a total the client could tamper with.
 *
 * The unit price starts at the medicine's default selling price and is
 * editable — the price a supplier actually quotes is rarely the list
 * price — but the **total** column is the server's number, shown only
 * after the order is saved.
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
  createPurchaseOrder,
  listSuppliers,
  type PurchaseOrderLineCreate,
  type Supplier,
} from "@/lib/api/purchasing";
import { listMedicines, listUnits, type Medicine, type Unit } from "@/lib/api/catalogue";

type CreatePurchaseOrderModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the order is created, so the list can reload. */
  onSaved?: () => void;
};

/** One line being edited. */
type DraftLine = {
  medicine_id: string;
  quantity: string;
  unit_price: string;
  unit_id: string;
};

function emptyLine(unitId: string): DraftLine {
  return {
    medicine_id: "",
    quantity: "1",
    unit_price: "0",
    unit_id: unitId,
  };
}

export function CreatePurchaseOrderModal({
  open,
  onClose,
  onSaved,
}: CreatePurchaseOrderModalProps) {
  const { t } = useMessages();
  const { key } = useFormReset(open);

  const editor = useRef<PurchaseOrderEditorHandle>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("purchaseOrders.modal.title")}
      size="lg"
      onSubmit={() => {
        void editor.current?.save();
        return false;
      }}
      submitLabel={t("purchaseOrders.modal.save")}
    >
      <PurchaseOrderForm
        key={key}
        ref={editor}
        onSaved={onSaved}
        onClose={onClose}
      />
    </Modal>
  );
}

/** What the dialog's primary action can ask the editor to do. */
type PurchaseOrderEditorHandle = {
  /** Save the order. */
  save: () => Promise<void>;
};

/**
 * The order's line editor.
 *
 * A **separate component** so the dialog can remount it: the `key` on
 * it changes when the dialog opens, and a fresh mount starts from the
 * initial state — no supplier picked, one blank line.
 */
const PurchaseOrderForm = forwardRef<
  PurchaseOrderEditorHandle,
  {
    onSaved?: () => void;
    onClose: () => void;
  }
>(function PurchaseOrderForm({ onSaved, onClose }, ref) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const suppliers = useResource<Supplier[]>(
    () => listSuppliers({ is_active: true, page_size: 100 }),
    [],
  );

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ is_active: true, page_size: 100 }),
    [],
  );

  const units = useResource<Unit[]>(() => listUnits(), []);

  const [supplierId, setSupplierId] = useState("");
  const [expectedDelivery, setExpectedDelivery] = useState("");
  const [notes, setNotes] = useState("");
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
    () => editedLines ?? (baseUnitId ? [emptyLine(baseUnitId)] : []),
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

  function updateLine(index: number, patch: Partial<DraftLine>) {
    setEditedLines(
      lines.map((line, position) =>
        position === index ? { ...line, ...patch } : line,
      ),
    );
  }

  function pickMedicine(index: number, medicineId: string) {
    const medicine = (medicines.data ?? []).find(
      (item) => item.id === medicineId,
    );
    updateLine(index, {
      medicine_id: medicineId,
      unit_price: medicine?.default_selling_price ?? "0",
    });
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
    const items: PurchaseOrderLineCreate[] = lines
      .filter((line) => line.medicine_id)
      .map((line) => ({
        medicine_id: line.medicine_id,
        quantity: line.quantity || "0",
        unit_price: line.unit_price || "0",
        unit_id: line.unit_id || null,
      }));

    if (items.length === 0) {
      return;
    }

    const failure = await run(() =>
      createPurchaseOrder({
        supplier_id: supplierId,
        expected_delivery_date: expectedDelivery || null,
        notes: notes.trim() || null,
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
        <SelectField
          label={t("purchaseOrders.modal.supplier")}
          placeholder={t("purchaseOrders.modal.supplier")}
          value={supplierId}
          onChange={(event) => setSupplierId(event.target.value)}
          options={(suppliers.data ?? []).map((supplier) => ({
            value: supplier.id,
            label: supplier.name,
          }))}
        />
        <TextField
          label={t("purchaseOrders.modal.expectedDelivery")}
          type="date"
          value={expectedDelivery}
          onChange={(event) => setExpectedDelivery(event.target.value)}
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
                  label={t("purchaseOrders.modal.medicine")}
                  placeholder={t("purchaseOrders.modal.medicine")}
                  value={line.medicine_id}
                  onChange={(event) =>
                    pickMedicine(index, event.target.value)
                  }
                  options={medicineOptions}
                />
              </div>
              <div className="sm:col-span-2">
                <TextField
                  label={t("purchaseOrders.modal.quantity")}
                  type="number"
                  step="1"
                  min="0"
                  value={line.quantity}
                  onChange={(event) =>
                    updateLine(index, { quantity: event.target.value })
                  }
                />
              </div>
              <div className="sm:col-span-3">
                <TextField
                  label={t("purchaseOrders.modal.unitPrice")}
                  type="text"
                  inputMode="decimal"
                  value={line.unit_price}
                  onChange={(event) =>
                    updateLine(index, { unit_price: event.target.value })
                  }
                />
              </div>
              <div className="sm:col-span-2">
                <SelectField
                  label={t("purchaseOrders.modal.unit")}
                  value={line.unit_id}
                  onChange={(event) =>
                    updateLine(index, { unit_id: event.target.value })
                  }
                  options={unitOptions}
                />
              </div>
              <div className="flex items-end sm:col-span-1">
                <button
                  type="button"
                  aria-label={t("purchaseOrders.modal.removeLine")}
                  onClick={() => removeLine(index)}
                  className="grid size-10 place-items-center rounded-md border border-line bg-panel text-faint transition-colors hover:border-line-strong hover:text-negative"
                >
                  <Trash2 className="size-4" strokeWidth={1.9} />
                </button>
              </div>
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
        {t("purchaseOrders.modal.addLine")}
      </button>

      <div className="mt-4">
        <TextAreaField
          label={t("common.notes")}
          placeholder={t("common.notes")}
          rows={2}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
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
