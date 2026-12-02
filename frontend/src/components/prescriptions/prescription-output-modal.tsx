"use client";

import { Download, Printer, ReceiptText } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { cn } from "@/lib/utils";

type OutputMode = "download" | "print";

type PrescriptionOutputModalProps = {
  open: boolean;
  onClose: () => void;
  mode: OutputMode;
  rx: string;
};

function StyleOption({
  title,
  description,
  accent,
  onClick,
}: {
  title: string;
  description: string;
  accent: "modern" | "thermal";
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group flex w-full items-start gap-3.5 rounded-lg border border-line bg-panel px-4 py-3.5 text-left transition-colors hover:border-brand-strong/45 hover:bg-surface-hover focus-visible:border-brand-strong/60 focus-visible:ring-2 focus-visible:ring-brand/20 focus-visible:outline-none"
    >
      <span
        className={cn(
          "grid size-12 shrink-0 place-items-center rounded-md",
          accent === "modern" ? "bg-brand" : "bg-brand-soft"
        )}
      >
        {accent === "thermal" ? (
          <ReceiptText className="size-5 text-brand-strong" strokeWidth={1.9} />
        ) : null}
      </span>
      <span className="min-w-0">
        <span className="block text-[13.5px] font-semibold text-strong">
          {title}
        </span>
        <span className="mt-1 block text-[12px] leading-relaxed text-muted-foreground">
          {description}
        </span>
      </span>
    </button>
  );
}

export function PrescriptionOutputModal({
  open,
  onClose,
  mode,
  rx,
}: PrescriptionOutputModalProps) {
  const isDownload = mode === "download";
  const Icon = isDownload ? Download : Printer;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={isDownload ? "Download Prescription as PDF" : "Print Prescription"}
      titleIcon={<Icon className="size-4" strokeWidth={1.9} />}
      size="sm"
      showSubmit={false}
    >
      <p className="text-[13px] text-body">
        Choose a style for{" "}
        <span className="font-semibold text-strong">{rx}</span>
      </p>

      <div className="space-y-3">
        <StyleOption
          title="Modern"
          description="Professional A4 layout with branding, colors, and doctor signature area."
          accent="modern"
          onClick={onClose}
        />
        <StyleOption
          title="Thermal"
          description="Compact receipt format for thermal printers (80mm). Quick counter print."
          accent="thermal"
          onClick={onClose}
        />
      </div>
    </Modal>
  );
}
