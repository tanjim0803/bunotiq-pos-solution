"use client";

import { useState } from "react";
import { Download, Pill, Printer } from "lucide-react";
import { ActionButton } from "@/components/inventory/action-button";
import {
  DispensePrescriptionModal,
  type DispenseMedicine,
} from "@/components/prescriptions/dispense-prescription-modal";
import { PrescriptionOutputModal } from "@/components/prescriptions/prescription-output-modal";

type PrescriptionActionsProps = {
  rx: string;
  medicines: DispenseMedicine[];
};

export function PrescriptionActions({
  rx,
  medicines,
}: PrescriptionActionsProps) {
  const [downloadOpen, setDownloadOpen] = useState(false);
  const [printOpen, setPrintOpen] = useState(false);
  const [dispenseOpen, setDispenseOpen] = useState(false);

  return (
    <>
      <div className="flex flex-wrap items-center gap-2.5">
        <ActionButton variant="outline" onClick={() => setDownloadOpen(true)}>
          <Download className="size-4" strokeWidth={1.9} />
          Download
        </ActionButton>
        <ActionButton variant="secondary" onClick={() => setPrintOpen(true)}>
          <Printer className="size-4" strokeWidth={1.9} />
          Print
        </ActionButton>
        <ActionButton variant="primary" onClick={() => setDispenseOpen(true)}>
          <Pill className="size-4" strokeWidth={2} />
          Dispense
        </ActionButton>
      </div>

      <PrescriptionOutputModal
        open={downloadOpen}
        onClose={() => setDownloadOpen(false)}
        mode="download"
        rx={rx}
      />
      <PrescriptionOutputModal
        open={printOpen}
        onClose={() => setPrintOpen(false)}
        mode="print"
        rx={rx}
      />
      <DispensePrescriptionModal
        open={dispenseOpen}
        onClose={() => setDispenseOpen(false)}
        rx={rx}
        medicines={medicines}
      />
    </>
  );
}