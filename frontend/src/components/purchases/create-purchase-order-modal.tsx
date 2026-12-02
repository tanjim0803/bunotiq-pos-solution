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

type CreatePurchaseOrderModalProps = {
  open: boolean;
  onClose: () => void;
};

export function CreatePurchaseOrderModal({
  open,
  onClose,
}: CreatePurchaseOrderModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create New Purchase Order"
      size="md"
      submitLabel="Create Order"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Supplier"
          placeholder="Select supplier"
          defaultValue="pharmacorp"
          options={supplierOptions}
        />
        <TextField label="Expected Delivery Date" type="date" />
      </div>

      <TextAreaField
        label="Notes"
        placeholder="Optional notes..."
        rows={4}
      />
    </Modal>
  );
}
