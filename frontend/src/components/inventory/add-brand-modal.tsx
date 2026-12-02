"use client";

import { Modal } from "@/components/inventory/modal";
import {
  ImageUploadField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type AddBrandModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddBrandModal({ open, onClose }: AddBrandModalProps) {
  return (
    <Modal open={open} onClose={onClose} title="Add brand" size="sm">
      <ImageUploadField
        label="Brand Logo"
        description="Upload brand logo (PNG, JPG, SVG)"
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Brand Name" placeholder="Brand name" />
        <TextField label="Manufacturer" placeholder="Manufacturer" />
      </div>

      <TextAreaField
        label="Description"
        placeholder="Brand description"
        rows={4}
      />
    </Modal>
  );
}
