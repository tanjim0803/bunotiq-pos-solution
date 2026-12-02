"use client";

import { Modal } from "@/components/inventory/modal";
import {
  CheckboxField,
  ImageUploadField,
  SelectField,
  TextField,
} from "@/components/inventory/modal-fields";

const categoryOptions = [
  { value: "antibiotics", label: "Antibiotics" },
  { value: "analgesics", label: "Analgesics" },
  { value: "cardiovascular", label: "Cardiovascular" },
  { value: "diabetes", label: "Diabetes" },
  { value: "respiratory", label: "Respiratory" },
  { value: "vitamins", label: "Vitamins" },
];

const brandOptions = [
  { value: "pharmacorp", label: "PharmaCorp" },
  { value: "healthfirst", label: "HealthFirst" },
  { value: "medicare", label: "MediCare" },
  { value: "globalmed", label: "GlobalMed" },
  { value: "nutripharm", label: "NutriPharm" },
];

const unitOptions = [
  { value: "tablets", label: "Tablets" },
  { value: "capsules", label: "Capsules" },
  { value: "ml", label: "ml" },
  { value: "inhalers", label: "Inhalers" },
  { value: "bottles", label: "Bottles" },
];

type AddMedicineModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddMedicineModal({ open, onClose }: AddMedicineModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add Medicine"
      size="lg"
      submitLabel="Save"
    >
      <ImageUploadField
        label="Medicine Image"
        description="Upload a product image (PNG, JPG, SVG)"
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Medicine Name" placeholder="Medicine name" />
        <TextField label="Generic Name" placeholder="Generic name" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="SKU" placeholder="SKU" />
        <TextField label="Barcode" placeholder="Barcode" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Category"
          placeholder="Select category"
          options={categoryOptions}
        />
        <SelectField
          label="Brand"
          placeholder="Select brand"
          options={brandOptions}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Unit"
          placeholder="Select unit"
          options={unitOptions}
        />
        <TextField
          label="Purchase Price"
          type="number"
          step="0.01"
          placeholder="0.00"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Selling Price"
          type="number"
          step="0.01"
          placeholder="0.00"
        />
      </div>

      <CheckboxField label="Requires Prescription" />
    </Modal>
  );
}
