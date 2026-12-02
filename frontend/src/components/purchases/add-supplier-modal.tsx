"use client";

import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";

type AddSupplierModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddSupplierModal({ open, onClose }: AddSupplierModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add supplier" size="md">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Supplier Name" placeholder="Enter supplier name" />
        <TextField label="Company" placeholder="Enter company name" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Contact Person" placeholder="Enter contact person" />
        <TextField label="Phone" placeholder="Enter phone number" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Email" type="email" placeholder="Enter email address" />
        <TextField label="City" placeholder="Enter city" />
      </div>
    </Modal>
  );
}
