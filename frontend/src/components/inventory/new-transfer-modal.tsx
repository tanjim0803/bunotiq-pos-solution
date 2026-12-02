"use client";

import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextField,
} from "@/components/inventory/modal-fields";

const branchOptions = [
  { value: "main", label: "Main Pharmacy" },
  { value: "downtown", label: "Downtown Branch" },
  { value: "airport", label: "Airport Branch" },
];

type NewTransferModalProps = {
  open: boolean;
  onClose: () => void;
};

export function NewTransferModal({ open, onClose }: NewTransferModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="New transfer" size="sm">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Medicine Name" placeholder="Medicine name" />
        <TextField label="Batch Number" placeholder="Batch number" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="From Branch"
          placeholder="Select source branch"
          options={branchOptions}
        />
        <SelectField
          label="To Branch"
          placeholder="Select destination branch"
          options={branchOptions}
        />
      </div>

      <TextField label="Quantity" type="number" placeholder="0" />
    </Modal>
  );
}
