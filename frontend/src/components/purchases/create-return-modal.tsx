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

type CreateReturnModalProps = {
  open: boolean;
  onClose: () => void;
};

export function CreateReturnModal({ open, onClose }: CreateReturnModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create New Return"
      size="md"
      submitLabel="Create Return"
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
        <TextField label="Medicine Name" placeholder="Enter medicine name" />
        <TextField label="Quantity" type="number" min="0" placeholder="0" />
      </div>

      <TextAreaField
        label="Reason"
        placeholder="Enter reason for return..."
        rows={4}
      />
    </Modal>
  );
}