"use client";

/**
 * The create-GRN dialog.
 *
 * A goods receipt is the moment a **batch comes into being**. The
 * batch number and the expiry date are therefore required on every
 * line, not optional — the server creates the batch when the receipt
 * is posted, and a batch without an expiry date is a batch that will
 * silently rot on the shelf.
 *
 * The **rejection quantity** is what arrived broken. The net quantity
 * — what actually enters stock — is `quantity - rejection_quantity`,
 * and the server computes it. A rejected quantity enters no stock and
 * writes no movement: it never existed on the shelf.
 *
 * A receipt points at a **purchase order** or at a **purchase**, never
 * both. The two are mutually exclusive, so the dialog offers one
 * selector and sends the chosen one.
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
  createGoodsReceipt,
  listPurchaseOrders,
  listSuppliers,
  type GoodsReceiptLineCreate,
  type Supplier,
} from "@/lib/api/purchasing";
import { listMedicines, listUnits, type Medicine, type Unit } from "@/lib/api/catalogue";

type CreateGrnModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the receipt is created, so the list can reload. */
  onSaved?: () => void;
};

/** One line being edited. */
type DraftLine = {
  medicine_id: string;
  quantity: string;
  rejection_quantity: string;
  unit_price: string;
  batch_number: string;
  expiry_date: string;
  unit_id: string;
};

function emptyLine(unitId: string): DraftLine {
  return {
    medicine_id: "",
    quantity: "1",
    rejection_quantity: "0",
    unit_price: "0",
    batch_number: "",
    expiry_date: "",
    unit_id: unitId,
  };
}

export function CreateGrnModal({
  open,
  onClose,
  onSaved,
}: CreateGrnModalProps) {
  const { t } = useMessages();
  const { key } = useFormReset(open);

  const editor = useRef<GrnEditorHandle>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("goodsReceipts.modal.title")}
      size="lg"
      onSubmit={() => {
        void editor.current?.save();
        return false;
      }}
      submitLabel={t("goodsReceipts.modal.save")}
    >
      <GrnForm
        key={key}
        ref={editor}
        onSaved={onSaved}
        onClose={onClose}
      />
    </Modal>
  );
}

/** What the dialog's primary action can ask the editor to do. */
type GrnEditorHandle = {
  /** Save the receipt. */
  save: () => Promise<void>;
};

/**
 * The receipt's line editor.
 *
 * A **separate component** so the dialog can remount it: the `key` on
 * it changes when the dialog opens, and a fresh mount starts from the
 * initial state — no supplier picked, one blank line.
 */
const GrnForm = forwardRef<
  GrnEditorHandle,
  {
    onSaved?: () => void;
    onClose: () => void;
  }
>(function GrnForm({ onSaved, onClose }, ref) {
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

  const purchaseOrders = useResource(
    () => listPurchaseOrders({ status: "approved", page_size: 100 }),
    [],
  );

  const baseUnitId = useMemo(() => {
    const list = units.data ?? [];
    return list.find((unit) => unit.base_unit)?.id ?? list[0]?.id ?? "";
  }, [units.data]);

  const [supplierId, setSupplierId] = useState("");
  const [purchaseOrderId, setPurchaseOrderId] = useState("");
  const [receiptDate, setReceiptDate] = useState("");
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

  const purchaseOrderOptions = (purchaseOrders.data ?? []).map((order) => ({
    value: order.id,
    label: `${order.po_number} — ${order.supplier_name}`,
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
    const items: GoodsReceiptLineCreate[] = lines
      .filter((line) => line.medicine_id)
      .map((line) => ({
        medicine_id: line.medicine_id,
        quantity: line.quantity || "0",
        rejection_quantity: line.rejection_quantity || "0",
        unit_price: line.unit_price || "0",
        batch_number: line.batch_number.trim(),
        expiry_date: line.expiry_date,
        unit_id: line.unit_id || null,
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createGoodsReceipt({
        supplier_id: supplierId,
        purchase_order_id: purchaseOrderId || null,
        receipt_date: receiptDate || null,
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
      <div className="grid gap-4 sm:grid-cols-3">
        <SelectField
          label={t("goodsReceipts.modal.supplier")}
          placeholder={t("goodsReceipts.modal.supplier")}
          value={supplierId}
          onChange={(event) => setSupplierId(event.target.value)}
          options={(suppliers.data ?? []).map((supplier) => ({
            value: supplier.id,
            label: supplier.name,
          }))}
        />
        <SelectField
          label={t("goodsReceipts.modal.purchaseOrder")}
          placeholder={t("goodsReceipts.modal.purchaseOrder")}
          value={purchaseOrderId}
          onChange={(event) => setPurchaseOrderId(event.target.value)}
          options={purchaseOrderOptions}
        />
        <TextField
          label={t("goodsReceipts.modal.receiptDate")}
          type="date"
          value={receiptDate}
          onChange={(event) => setReceiptDate(event.target.value)}
        />
      </div>

      <div className="mt-4 space-y-3">
        {lines.map((line, index) => (
          <div
            key={index}
            className="rounded-md border border-line-soft bg-surface-soft p-3"
          >
            <div className="grid gap-3 sm:grid-cols-12">
              <div className="sm:col-span-3">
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
              <div className="sm:col-span-2">
                <TextField
                  label={t("goodsReceipts.rejectionQuantity")}
                  type="number"
                  step="1"
                  min="0"
                  value={line.rejection_quantity}
                  onChange={(event) =>
                    updateLine(index, {
                      rejection_quantity: event.target.value,
                    })
                  }
                />
              </div>
              <div className="sm:col-span-2">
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
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-12">
              <div className="sm:col-span-4">
                <TextField
                  label={t("goodsReceipts.batchNumber")}
                  placeholder="BATCH-001"
                  value={line.batch_number}
                  onChange={(event) =>
                    updateLine(index, { batch_number: event.target.value })
                  }
                />
              </div>
              <div className="sm:col-span-4">
                <TextField
                  label={t("goodsReceipts.expiryDate")}
                  type="date"
                  value={line.expiry_date}
                  onChange={(event) =>
                    updateLine(index, { expiry_date: event.target.value })
                  }
                />
              </div>
              <div className="flex items-end sm:col-span-4 sm:justify-end">
                <button
                  type="button"
                  aria-label={t("goodsReceipts.modal.removeLine")}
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
        {t("goodsReceipts.modal.addLine")}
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
