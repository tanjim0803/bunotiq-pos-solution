"use client";

import { Modal } from "@/components/inventory/modal";
import {
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type AddGroupModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddGroupModal({ open, onClose }: AddGroupModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add group" size="sm">
      <TextField label="Group Name" placeholder="Enter group name" />

      <TextAreaField
        label="Description"
        placeholder="Describe this customer group"
        rows={4}
      />

      <TextField
        label="Discount (%)"
        type="number"
        min="0"
        step="0.1"
        placeholder="Enter discount percentage"
      />
    </Modal>
  );
}
