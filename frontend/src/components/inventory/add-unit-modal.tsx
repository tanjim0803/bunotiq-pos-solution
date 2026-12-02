"use client";

import { Modal } from "@/components/inventory/modal";
import {
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type AddUnitModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddUnitModal({ open, onClose }: AddUnitModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add unit" size="sm">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Unit Name" placeholder="Unit name" />
        <TextField label="Short Name" placeholder="Short name" />
      </div>

      <TextAreaField
        label="Description"
        placeholder="Unit description"
        rows={4}
      />
    </Modal>
  );
}
