"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

const categoryOptions = [
  { value: "rent", label: "Rent" },
  { value: "utilities", label: "Utilities" },
  { value: "salaries", label: "Salaries" },
  { value: "maintenance", label: "Maintenance" },
  { value: "supplies", label: "Supplies" },
  { value: "insurance", label: "Insurance" },
  { value: "marketing", label: "Marketing" },
];

const methodOptions = [
  { value: "cash", label: "Cash" },
  { value: "card", label: "Card" },
  { value: "bank-transfer", label: "Bank Transfer" },
  { value: "online", label: "Online" },
  { value: "mobile", label: "Mobile" },
];

type AddExpenseModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddExpenseModal({ open, onClose }: AddExpenseModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add New Expense"
      size="lg"
      submitLabel="Save Expense"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Category"
          placeholder="Select category"
          defaultValue="rent"
          options={categoryOptions}
        />
        <TextField
          label="Amount"
          type="number"
          min="0"
          step="0.01"
          placeholder="0.00"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Payment Method"
          placeholder="Select method"
          defaultValue="cash"
          options={methodOptions}
        />
        <TextField label="Date" type="date" />
      </div>

      <TextAreaField
        label="Description"
        placeholder="Enter expense description..."
        rows={4}
      />
    </Modal>
  );
}
