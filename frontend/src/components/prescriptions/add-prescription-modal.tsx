"use client";

import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";

type AddPrescriptionModalProps = {
  open: boolean;
  onClose: () => void;
};

export function AddPrescriptionModal({
  open,
  onClose,
}: AddPrescriptionModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add New Prescription"
      size="md"
      submitLabel="Create Prescription"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Patient Name" placeholder="Enter patient name" />
        <TextField label="Doctor Name" placeholder="Enter doctor name" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Hospital Name" placeholder="Enter hospital name" />
        <TextField
          label="Number of Medicines"
          type="number"
          min="0"
          placeholder="0"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Prescription Date" type="date" />
      </div>
    </Modal>
  );
}
