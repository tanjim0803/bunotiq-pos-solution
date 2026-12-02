"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

const supplierOptions = [
  { value: "pharmacorp", label: "PharmaCorp Distribution" },
  { value: "globalmed", label: "GlobalMed Supply" },
  { value: "healthfirst", label: "HealthFirst Pharmacy" },
  { value: "medicare", label: "MediCare Distributors" },
  { value: "biogenix", label: "BioGenix Labs" },
  { value: "nutripharm", label: "NutriPharm Supplies" },
];

type CreateGrnModalProps = {
  open: boolean;
  onClose: () => void;
};

export function CreateGrnModal({ open, onClose }: CreateGrnModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create New GRN"
      size="md"
      submitLabel="Create GRN"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Purchase Number"
          placeholder="e.g. PUR-2024-001"
        />
        <SelectField
          label="Supplier"
          placeholder="Select supplier"
          defaultValue="pharmacorp"
          options={supplierOptions}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Items Received"
          type="number"
          min="0"
          placeholder="0"
        />
        <TextField label="Total Items" type="number" min="0" placeholder="0" />
      </div>

      <TextAreaField
        label="Notes"
        placeholder="Optional notes..."
        rows={4}
      />
    </Modal>
  );
}
