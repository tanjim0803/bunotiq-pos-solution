"use client";

import { Modal } from "@/components/inventory/modal";
import {
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";

type CreateQuotationModalProps = {
  open: boolean;
  onClose: () => void;
};

export function CreateQuotationModal({
  open,
  onClose,
}: CreateQuotationModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create New Quotation"
      size="md"
      submitLabel="Create Quotation"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Customer Name" placeholder="Enter customer name" />
        <TextField label="Valid Until" type="date" />
      </div>

      <TextAreaField
        label="Notes"
        placeholder="Optional notes..."
        rows={4}
      />
    </Modal>
  );
}