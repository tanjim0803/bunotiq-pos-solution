"use client";

import { Modal } from "@/components/inventory/modal";
import {
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type AddRoleModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddRoleModal({ open, onClose }: AddRoleModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add Role" size="sm">
      <TextField label="Role Name" placeholder="Enter role name" />

      <TextAreaField
        label="Description"
        placeholder="Describe this role's responsibilities"
        rows={4}
      />
    </Modal>
  );
}
