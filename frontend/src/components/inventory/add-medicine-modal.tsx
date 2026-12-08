"use client";

/**
 * The add-medicine dialog.
 *
 * **The code is never sent.** The server mints `MED-{NNNN}` from the
 * `medicine` sequence, so the field is not in the form at all — a
 * client that could set a code could collide with another medicine.
 *
 * **The reference lists are the whole list.** The categories, brands,
 * forms, manufacturers and units come from the API — all of them, not
 * the truncated subsets the old dialog carried (defect #20). A dropdown
 * that silently omits half its vocabulary is a dropdown that sells the
 * wrong thing.
 *
 * **The generic name and the dosage form are separate fields.** The INN
 * name is `generic_name`; the dosage form is `form`. The old dialog
 * bound both to one column, which is how "generic" came to mean
 * "tablet" on one screen and "paracetamol" on another (F-29).
 *
 * The form **remounts** when the dialog opens, so a medicine added a
 * moment ago does not leave its name in the field.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { SelectField, TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  createMedicine,
  listBrands,
  listCategories,
  listManufacturers,
  listMedicineForms,
  listUnits,
  type Brand,
  type Category,
  type Manufacturer,
  type MedicineForm,
  type Unit,
} from "@/lib/api/catalogue";

type AddMedicineModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the medicine is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddMedicineModal({
  open,
  onClose,
  onSaved,
}: AddMedicineModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [name, setName] = useState("");
  const [genericName, setGenericName] = useState("");
  const [strength, setStrength] = useState("");
  const [formId, setFormId] = useState("");
  const [brandId, setBrandId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [manufacturerId, setManufacturerId] = useState("");
  const [baseUnitId, setBaseUnitId] = useState("");
  const [saleUnitId, setSaleUnitId] = useState("");
  const [packSize, setPackSize] = useState("");
  const [sellingPrice, setSellingPrice] = useState("");
  const [mrp, setMrp] = useState("");
  const [requiresPrescription, setRequiresPrescription] = useState(false);

  // The reference lists. Each one asks for **every** row.
  const categories = useResource<Category[]>(() => listCategories(), []);
  const brands = useResource<Brand[]>(() => listBrands(), []);
  const forms = useResource<MedicineForm[]>(() => listMedicineForms(), []);
  const manufacturers = useResource<Manufacturer[]>(
    () => listManufacturers(),
    [],
  );
  const units = useResource<Unit[]>(() => listUnits(), []);

  async function save() {
    const failure = await run(() =>
      createMedicine({
        name: name.trim(),
        generic_name: genericName.trim() || null,
        strength: strength.trim() || null,
        form_id: formId || null,
        brand_id: brandId || null,
        category_id: categoryId || null,
        manufacturer_id: manufacturerId || null,
        base_unit_id: baseUnitId,
        sale_unit_id: saleUnitId || baseUnitId,
        pack_size: packSize.trim() || "1",
        requires_prescription: requiresPrescription,
        default_selling_price: sellingPrice.trim() || "0",
        default_mrp: mrp.trim() || sellingPrice.trim() || "0",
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
      title={t("inventory.medicines.modal.title")}
      size="lg"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <p className="mb-4 text-[12px] text-muted-foreground">
          {t("inventory.medicines.modal.subtitle")}
        </p>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("inventory.medicines.modal.name")}
            placeholder={t("inventory.medicines.modal.name")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={200}
            data-autofocus
          />
          <TextField
            label={t("inventory.medicines.modal.generic")}
            placeholder={t("inventory.medicines.modal.generic")}
            value={genericName}
            onChange={(event) => setGenericName(event.target.value)}
            maxLength={200}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("inventory.medicines.modal.strength")}
            placeholder={t("inventory.medicines.modal.strengthPlaceholder")}
            value={strength}
            onChange={(event) => setStrength(event.target.value)}
            maxLength={64}
          />
          <SelectField
            label={t("inventory.medicines.modal.form")}
            placeholder={t("inventory.medicines.modal.form")}
            value={formId}
            onChange={(event) => setFormId(event.target.value)}
            options={(forms.data ?? []).map((form) => ({
              value: form.id,
              label: form.name,
            }))}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("inventory.medicines.modal.category")}
            placeholder={t("inventory.medicines.modal.category")}
            value={categoryId}
            onChange={(event) => setCategoryId(event.target.value)}
            options={(categories.data ?? []).map((category) => ({
              value: category.id,
              label: category.name,
            }))}
          />
          <SelectField
            label={t("inventory.medicines.modal.brand")}
            placeholder={t("inventory.medicines.modal.brand")}
            value={brandId}
            onChange={(event) => setBrandId(event.target.value)}
            options={(brands.data ?? []).map((brand) => ({
              value: brand.id,
              label: brand.name,
            }))}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("inventory.medicines.modal.manufacturer")}
            placeholder={t("inventory.medicines.modal.manufacturer")}
            value={manufacturerId}
            onChange={(event) => setManufacturerId(event.target.value)}
            options={(manufacturers.data ?? []).map((manufacturer) => ({
              value: manufacturer.id,
              label: manufacturer.name,
            }))}
          />
          <TextField
            label={t("inventory.medicines.modal.packSize")}
            placeholder="1"
            value={packSize}
            onChange={(event) => setPackSize(event.target.value)}
            maxLength={32}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("inventory.medicines.modal.baseUnit")}
            placeholder={t("inventory.medicines.modal.baseUnit")}
            value={baseUnitId}
            onChange={(event) => setBaseUnitId(event.target.value)}
            options={(units.data ?? []).map((unit) => ({
              value: unit.id,
              label: unit.name,
            }))}
          />
          <SelectField
            label={t("inventory.medicines.modal.saleUnit")}
            placeholder={t("inventory.medicines.modal.saleUnit")}
            value={saleUnitId}
            onChange={(event) => setSaleUnitId(event.target.value)}
            options={(units.data ?? []).map((unit) => ({
              value: unit.id,
              label: unit.name,
            }))}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("inventory.medicines.modal.sellingPrice")}
            type="number"
            step="0.01"
            placeholder="0.00"
            value={sellingPrice}
            onChange={(event) => setSellingPrice(event.target.value)}
          />
          <TextField
            label={t("inventory.medicines.modal.mrp")}
            type="number"
            step="0.01"
            placeholder="0.00"
            value={mrp}
            onChange={(event) => setMrp(event.target.value)}
          />
        </div>

        <label className="mt-4 flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-body">
          <input
            type="checkbox"
            checked={requiresPrescription}
            onChange={(event) => setRequiresPrescription(event.target.checked)}
            className="size-4 cursor-pointer rounded-sm border border-line-strong bg-panel accent-brand-strong"
          />
          {t("inventory.medicines.modal.requiresPrescription")}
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
