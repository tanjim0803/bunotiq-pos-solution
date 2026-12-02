"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

const groupOptions = [
  { value: "regular", label: "Regular" },
  { value: "premium", label: "Premium" },
  { value: "senior", label: "Senior Citizen" },
  { value: "corporate", label: "Corporate" },
  { value: "wholesale", label: "Wholesale" },
  { value: "insurance", label: "Insurance" },
];

type AddCustomerModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddCustomerModal({ open, onClose }: AddCustomerModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add customer" size="md">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Full Name" placeholder="Enter full name" />
        <TextField label="Phone" placeholder="Enter phone number" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Email" type="email" placeholder="Enter email address" />
        <SelectField
          label="Group"
          placeholder="Select group"
          defaultValue="regular"
          options={groupOptions}
        />
      </div>

      <TextAreaField
        label="Notes"
        placeholder="Additional notes about the customer"
        rows={4}
      />
    </Modal>
  );
}
