"use client";

import { Pill } from "lucide-react";
import { Modal } from "@/components/inventory/modal";

export type DispenseMedicine = {
  name: string;
  qty: number;
};

type DispensePrescriptionModalProps = {
  open: boolean;
  onClose: () => void;
  rx: string;
  medicines: DispenseMedicine[];
  onSubmit?: () => void;
};

export function DispensePrescriptionModal({
  open,
  onClose,
  rx,
  medicines,
  onSubmit,
}: DispensePrescriptionModalProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Dispense Prescription"
      titleIcon={<Pill className="size-4" strokeWidth={2} />}
      size="sm"
      submitLabel="Confirm Dispense"
      submitIcon={<Pill className="size-3.5" strokeWidth={2} />}
      onSubmit={onSubmit}
    >
      <p className="text-[13px] leading-relaxed text-body">
        Are you sure you want to dispense all medicines for{" "}
        <span className="font-semibold text-strong">{rx}</span>?
      </p>

      <div className="rounded-lg border border-line bg-surface-soft p-4">
        <p className="text-[11px] font-medium tracking-[0.01em] text-faint">
          Medicines to dispense:
        </p>
        {medicines.length === 0 ? (
          <p className="mt-2 text-[13px] text-subtle">
            Nothing left to dispense.
          </p>
        ) : (
          <ul className="mt-2.5 space-y-2.5">
            {medicines.map((medicine) => (
              <li
                key={medicine.name}
                className="flex items-center justify-between gap-3"
              >
                <span className="text-[13px] font-medium text-strong">
                  {medicine.name}
                </span>
                <span className="text-[12.5px] whitespace-nowrap text-subtle tabular-nums">
                  Qty: {medicine.qty}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
