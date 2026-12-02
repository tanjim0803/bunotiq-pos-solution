"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

const typeOptions = [
  { value: "addition", label: "Addition" },
  { value: "subtraction", label: "Subtraction" },
  { value: "expiry", label: "Expiry" },
  { value: "damage", label: "Damage" },
];

type NewAdjustmentModalProps = {
  open: boolean;
  onClose: () => void;
};

export function NewAdjustmentModal({
  open,
  onClose,
}: NewAdjustmentModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="New adjustment" size="sm">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Medicine Name" placeholder="Medicine name" />
        <TextField label="Batch Number" placeholder="Batch number" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Type"
          placeholder="Select type"
          options={typeOptions}
        />
        <TextField label="Quantity" type="number" placeholder="0" />
      </div>

      <TextAreaField
        label="Reason"
        placeholder="Reason for adjustment"
        rows={4}
      />
    </Modal>
  );
}
