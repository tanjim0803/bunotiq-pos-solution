"use client";

/**
 * The add-barcode dialog.
 *
 * A barcode is attached to a **medicine**, so the medicine is chosen
 * from the API — the whole list, not a truncated subset (defect #20).
 *
 * The value is **unique server-wide**, so the server refuses a
 * duplicate with `409 barcode.duplicate`. The dialog does not pretend
 * to check; the server's answer is shown in the dialog and the dialog
 * stays open.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { SelectField, TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createBarcode, listMedicines, type Medicine } from "@/lib/api/catalogue";

type AddBarcodeModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the barcode is created, so the list can reload. */
  onSaved?: () => void;
};

/** The barcode types the server accepts. */
const BARCODE_TYPES = [
  { value: "ean13", label: "EAN-13" },
  { value: "ean8", label: "EAN-8" },
  { value: "code128", label: "CODE-128" },
  { value: "upc", label: "UPC-A" },
];

export function AddBarcodeModal({
  open,
  onClose,
  onSaved,
}: AddBarcodeModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [medicineId, setMedicineId] = useState("");
  const [barcode, setBarcode] = useState("");
  const [barcodeType, setBarcodeType] = useState("ean13");
  const [isPrimary, setIsPrimary] = useState(false);

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ page_size: 100, sort: "name" }),
    [],
  );

  const options = useMemo(
    () =>
      (medicines.data ?? []).map((medicine) => ({
        value: medicine.id,
        label: `${medicine.name} (${medicine.medicine_code})`,
      })),
    [medicines.data],
  );

  async function save() {
    const failure = await run(() =>
      createBarcode(medicineId, {
        barcode: barcode.trim(),
        barcode_type: barcodeType,
        is_primary: isPrimary,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("inventory.barcodes.modal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <SelectField
          label={t("inventory.barcodes.modal.medicine")}
          placeholder={t("inventory.barcodes.modal.medicine")}
          value={medicineId}
          onChange={(event) => setMedicineId(event.target.value)}
          options={options}
          data-autofocus
        />

        <div className="mt-4">
          <TextField
            label={t("inventory.barcodes.modal.barcode")}
            placeholder={t("inventory.barcodes.modal.barcodePlaceholder")}
            value={barcode}
            onChange={(event) => setBarcode(event.target.value)}
            maxLength={100}
          />
        </div>

        <div className="mt-4">
          <SelectField
            label={t("inventory.barcodes.modal.type")}
            value={barcodeType}
            onChange={(event) => setBarcodeType(event.target.value)}
            options={BARCODE_TYPES}
          />
        </div>

        <label className="mt-4 flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-body">
          <input
            type="checkbox"
            checked={isPrimary}
            onChange={(event) => setIsPrimary(event.target.checked)}
            className="size-4 cursor-pointer rounded-sm border border-line-strong bg-panel accent-brand-strong"
          />
          {t("inventory.barcodes.modal.primary")}
        </label>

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
      </div>
    </Modal>
  );
}
