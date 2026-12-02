"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextField,
} from "@/components/inventory/modal-fields";

const roleOptions = [
  { value: "pharmacist", label: "Pharmacist" },
  { value: "cashier", label: "Cashier" },
  { value: "manager", label: "Manager" },
  { value: "inventory-clerk", label: "Inventory Clerk" },
];

const departmentOptions = [
  { value: "pharmacy", label: "Pharmacy" },
  { value: "sales", label: "Sales" },
  { value: "management", label: "Management" },
  { value: "inventory", label: "Inventory" },
];

type AddMemberModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddMemberModal({ open, onClose }: AddMemberModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add member" size="md">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Full Name" placeholder="Enter full name" />
        <TextField label="Email" type="email" placeholder="Enter email address" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Phone Number" placeholder="Enter phone number" />
        <SelectField
          label="Role"
          placeholder="Select role"
          defaultValue="pharmacist"
          options={roleOptions}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Department"
          placeholder="Select department"
          defaultValue="pharmacy"
          options={departmentOptions}
        />
      </div>
    </Modal>
  );
}
