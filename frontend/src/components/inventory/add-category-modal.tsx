"use client";

import { Modal } from "@/components/inventory/modal";
import {
  ImageUploadField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type AddCategoryModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddCategoryModal({ open, onClose }: AddCategoryModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add Category" size="sm">
      <ImageUploadField
        label="Category Image"
        description="Upload category icon (PNG, JPG, SVG)"
      />

      <TextField label="Name" placeholder="Category name" />

      <TextAreaField
        label="Description"
        placeholder="Category description"
        rows={4}
      />
    </Modal>
  );
}
