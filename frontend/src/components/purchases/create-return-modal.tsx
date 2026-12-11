"use client";

/**
 * The create-return dialog.
 *
 * A return is **physical goods**, not a quantity. The line therefore
 * names the **batch** being returned — that is what identifies the
 * goods on the shelf.
 *
 * The **reason code** is one of five (`expired`, `damaged`,
 * `wrong_item`, `quality_issue`, `over_stock`) and the server refuses
 * anything else. The dialog offers exactly those five, so the client
 * never sends a reason the server will reject.
 *
 * The **disposition** says where the returned goods go:
 * `supplier` (no movement) | `restock` (back on the shelf) |
 * `quarantine` (held, not sellable) | `dispose` (gone). The restock
 * quantity is **per line**, and never above the line's quantity.
 *
 * Nothing is credited and no stock moves when this is saved. The
 * return is a request; the **approval** is what makes it real.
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
  createPurchaseReturn,
  listPurchases,
  listSuppliers,
  type Purchase,
  type PurchaseReturnLineCreate,
  type Supplier,
} from "@/lib/api/purchasing";
import { listMedicineBatches, listMedicines, type Batch, type Medicine } from "@/lib/api/catalogue";

type CreateReturnModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the return is created, so the list can reload. */
  onSaved?: () => void;
};

/** One line being edited. */
type DraftLine = {
  medicine_id: string;
  batch_id: string;
  quantity: string;
  unit_price: string;
  disposition: string;
  restock_quantity: string;
};

/** The five reason codes the server accepts. */
const REASON_CODES = [
  "expired",
  "damaged",
  "wrong_item",
  "quality_issue",
  "over_stock",
] as const;

/** The four dispositions. */
const DISPOSITIONS = [
  "supplier",
  "restock",
  "quarantine",
  "dispose",
] as const;

function emptyLine(): DraftLine {
  return {
    medicine_id: "",
    batch_id: "",
    quantity: "1",
    unit_price: "0",
    disposition: "supplier",
    restock_quantity: "0",
  };
}

export function CreateReturnModal({
  open,
  onClose,
  onSaved,
}: CreateReturnModalProps) {
  const { t } = useMessages();
  const { key } = useFormReset(open);

  const editor = useRef<ReturnEditorHandle>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("purchaseReturns.modal.title")}
      size="lg"
      onSubmit={() => {
        void editor.current?.save();
        return false;
      }}
      submitLabel={t("purchaseReturns.modal.save")}
    >
      <ReturnForm
        key={key}
        ref={editor}
        onSaved={onSaved}
        onClose={onClose}
      />
    </Modal>
  );
}

/** What the dialog's primary action can ask the editor to do. */
type ReturnEditorHandle = {
  /** Save the return. */
  save: () => Promise<void>;
};

/**
 * The return's line editor.
 *
 * A **separate component** so the dialog can remount it: the `key` on
 * it changes when the dialog opens, and a fresh mount starts from the
 * initial state — no purchase picked, one blank line.
 */
const ReturnForm = forwardRef<
  ReturnEditorHandle,
  {
    onSaved?: () => void;
    onClose: () => void;
  }
>(function ReturnForm({ onSaved, onClose }, ref) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const suppliers = useResource<Supplier[]>(
    () => listSuppliers({ is_active: true, page_size: 100 }),
    [],
  );

  const purchases = useResource<Purchase[]>(
    () => listPurchases({ status: "posted", page_size: 100 }),
    [],
  );

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ is_active: true, page_size: 100 }),
    [],
  );

  const [purchaseId, setPurchaseId] = useState("");
  const [reasonCode, setReasonCode] = useState<string>("expired");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<DraftLine[]>([emptyLine()]);
  /** The batches of the medicine on the line being edited. */
  const [batches, setBatches] = useState<Record<number, Batch[]>>({});

  /**
   * The supplier follows the purchase: a return is against one
   * purchase, and that purchase has one supplier.
   *
   * It is **derived**, not stored — a purchase change cannot leave a
   * stale supplier behind, and there is no effect to keep in step.
   */
  const supplierId = useMemo(() => {
    const purchase = (purchases.data ?? []).find(
      (item) => item.id === purchaseId,
    );
    return purchase?.supplier_id ?? "";
  }, [purchaseId, purchases.data]);

  const purchaseOptions = (purchases.data ?? []).map((purchase) => ({
    value: purchase.id,
    label: `${purchase.purchase_number} — ${purchase.supplier_name}`,
  }));

  const medicineOptions = (medicines.data ?? []).map((medicine) => ({
    value: medicine.id,
    label: `${medicine.name}${
      medicine.strength ? ` — ${medicine.strength}` : ""
    }`,
  }));

  const reasonOptions = REASON_CODES.map((code) => ({
    value: code,
    label: t(`purchaseReturns.reason.${code}`),
  }));

  const dispositionOptions = DISPOSITIONS.map((code) => ({
    value: code,
    label: t(`purchaseReturns.disposition.${code}`),
  }));

  function updateLine(index: number, patch: Partial<DraftLine>) {
    setLines((current) =>
      current.map((line, position) =>
        position === index ? { ...line, ...patch } : line,
      ),
    );
  }

  /** Load the batches of a medicine so the line can name one. */
  async function pickMedicine(index: number, medicineId: string) {
    updateLine(index, { medicine_id: medicineId, batch_id: "" });

    if (!medicineId) {
      setBatches((current) => ({ ...current, [index]: [] }));
      return;
    }

    try {
      const list = await listMedicineBatches(medicineId);
      setBatches((current) => ({ ...current, [index]: list }));
    } catch {
      setBatches((current) => ({ ...current, [index]: [] }));
    }
  }

  function addLine() {
    setLines((current) => [...current, emptyLine()]);
  }

  function removeLine(index: number) {
    setLines((current) =>
      current.length === 1
        ? current
        : current.filter((_, position) => position !== index),
    );
  }

  async function save() {
    const items: PurchaseReturnLineCreate[] = lines
      .filter((line) => line.medicine_id && line.batch_id)
      .map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id,
        quantity: line.quantity || "0",
        unit_price: line.unit_price || "0",
        disposition: line.disposition,
        restock_quantity:
          line.disposition === "restock"
            ? line.restock_quantity || "0"
            : null,
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createPurchaseReturn({
        purchase_id: purchaseId,
        supplier_id: supplierId,
        reason_code: reasonCode,
        notes: notes.trim() || null,
        items,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  useImperativeHandle(ref, () => ({ save: () => save() }));

  const batchOptions = useMemo(
    () =>
      (batches[0] ?? []).map((batch) => ({
        value: batch.id,
        label: `${batch.batch_number} — ${batch.expiry_date}`,
      })),
    [batches],
  );

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-3">
        <SelectField
          label={t("purchaseReturns.modal.purchase")}
          placeholder={t("purchaseReturns.modal.purchase")}
          value={purchaseId}
          onChange={(event) => setPurchaseId(event.target.value)}
          options={purchaseOptions}
        />
        <SelectField
          label={t("purchaseReturns.modal.supplier")}
          placeholder={t("purchaseReturns.modal.supplier")}
          value={supplierId}
          onChange={() => {
            // The supplier follows the purchase — it is derived, and
            // the user does not choose it.
          }}
          options={(suppliers.data ?? []).map((supplier) => ({
            value: supplier.id,
            label: supplier.name,
          }))}
        />
        <SelectField
          label={t("purchaseReturns.modal.reason")}
          value={reasonCode}
          onChange={(event) => setReasonCode(event.target.value)}
          options={reasonOptions}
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
                    void pickMedicine(index, event.target.value)
                  }
                  options={medicineOptions}
                />
              </div>
              <div className="sm:col-span-4">
                <SelectField
                  label={t("goodsReceipts.batchNumber")}
                  placeholder={t("goodsReceipts.batchNumber")}
                  value={line.batch_id}
                  onChange={(event) =>
                    updateLine(index, { batch_id: event.target.value })
                  }
                  options={
                    index === 0
                      ? batchOptions
                      : (batches[index] ?? []).map((batch) => ({
                          value: batch.id,
                          label: `${batch.batch_number} — ${batch.expiry_date}`,
                        }))
                  }
                />
              </div>
              <div className="sm:col-span-2">
                <TextField
                  label={t("common.quantity")}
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
                  label={t("common.price")}
                  type="text"
                  inputMode="decimal"
                  value={line.unit_price}
                  onChange={(event) =>
                    updateLine(index, { unit_price: event.target.value })
                  }
                />
              </div>
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-12">
              <div className="sm:col-span-6">
                <SelectField
                  label={t("purchaseReturns.modal.disposition")}
                  value={line.disposition}
                  onChange={(event) =>
                    updateLine(index, { disposition: event.target.value })
                  }
                  options={dispositionOptions}
                />
              </div>
              {line.disposition === "restock" ? (
                <div className="sm:col-span-3">
                  <TextField
                    label={t("purchaseReturns.modal.restockQuantity")}
                    type="number"
                    step="1"
                    min="0"
                    value={line.restock_quantity}
                    onChange={(event) =>
                      updateLine(index, {
                        restock_quantity: event.target.value,
                      })
                    }
                  />
                </div>
              ) : null}
              <div className="flex items-end sm:col-span-3 sm:justify-end">
                <button
                  type="button"
                  aria-label={t("purchaseReturns.modal.removeLine")}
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
        {t("purchaseReturns.modal.addLine")}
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
