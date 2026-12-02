"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

const methodOptions = [
  { value: "cash", label: "Cash" },
  { value: "card", label: "Card" },
  { value: "bank-transfer", label: "Bank Transfer" },
  { value: "online", label: "Online" },
  { value: "mobile", label: "Mobile" },
];

type RecordPaymentModalProps = {
  open: boolean;
  onClose: () => void;
};

export function RecordPaymentModal({
  open,
  onClose,
}: RecordPaymentModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Record New Payment"
      size="md"
      submitLabel="Save Payment"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Customer Name" placeholder="Enter customer name" />
        <TextField
          label="Invoice Number"
          placeholder="e.g. INV-2024-001"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Amount"
          type="number"
          min="0"
          step="0.01"
          placeholder="0.00"
        />
        <SelectField
          label="Payment Method"
          placeholder="Select method"
          defaultValue="cash"
          options={methodOptions}
        />
      </div>

      <TextField label="Reference" placeholder="Payment reference" />

      <TextAreaField
        label="Notes"
        placeholder="Optional notes..."
        rows={4}
      />
    </Modal>
  );
}
