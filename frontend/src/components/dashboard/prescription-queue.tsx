import Link from "next/link";
import { Pill, PillBottle, Stethoscope, Tablets } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type RxStatus = "Ready" | "Preparing" | "Verifying" | "Waiting";

type Prescription = {
  id: string;
  patient: string;
  medicine: string;
  doctor: string;
  items: number;
  time: string;
  status: RxStatus;
  icon: LucideIcon;
  tone: string;
};

const prescriptions: Prescription[] = [
  {
    id: "RX-2026-1042",
    patient: "Emily Davis",
    medicine: "Amoxicillin 500mg",
    doctor: "Dr. A. Rahman",
    items: 3,
    time: "2 min ago",
    status: "Ready",
    icon: Pill,
    tone: "bg-info/12 text-info",
  },
  {
    id: "RX-2026-1041",
    patient: "Robert Wilson",
    medicine: "Amlodipine 5mg",
    doctor: "Dr. L. Chen",
    items: 1,
    time: "8 min ago",
    status: "Preparing",
    icon: Tablets,
    tone: "bg-warning/12 text-warning",
  },
  {
    id: "RX-2026-1039",
    patient: "Maria Garcia",
    medicine: "Omeprazole 20mg",
    doctor: "Dr. S. Ahmed",
    items: 2,
    time: "15 min ago",
    status: "Verifying",
    icon: PillBottle,
    tone: "bg-positive/12 text-positive",
  },
  {
    id: "RX-2026-1037",
    patient: "David Brown",
    medicine: "Metformin 850mg",
    doctor: "Dr. A. Rahman",
    items: 4,
    time: "22 min ago",
    status: "Waiting",
    icon: Tablets,
    tone: "bg-brand/10 text-brand-strong",
  },
  {
    id: "RX-2026-1035",
    patient: "Sarah Johnson",
    medicine: "Cetirizine 10mg",
    doctor: "Dr. P. Nair",
    items: 2,
    time: "31 min ago",
    status: "Preparing",
    icon: Pill,
    tone: "bg-negative/12 text-negative",
  },
  {
    id: "RX-2026-1032",
    patient: "Michael Lee",
    medicine: "Salbutamol Inhaler",
    doctor: "Dr. L. Chen",
    items: 1,
    time: "45 min ago",
    status: "Ready",
    icon: PillBottle,
    tone: "bg-info/12 text-info",
  },
];

const statusStyles: Record<RxStatus, string> = {
  Ready: "border-positive/25 bg-positive/10 text-positive",
  Preparing: "border-info/25 bg-info/10 text-info",
  Verifying: "border-brand/30 bg-brand/10 text-brand-strong",
  Waiting: "border-warning/25 bg-warning/10 text-warning",
};

export function PrescriptionQueue() {
  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong">
          <Stethoscope className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            Prescription queue
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            Awaiting dispensing and verification
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-brand/25 bg-brand/10 px-2.5 py-1 text-[11px] font-medium text-brand-strong">
          7 waiting
        </span>
      </div>

      <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
        {prescriptions.map((prescription) => {
          const Icon = prescription.icon;

          return (
            <li
              key={prescription.id}
              className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
            >
              <span
                className={cn(
                  "grid size-8 shrink-0 place-items-center rounded-sm",
                  prescription.tone
                )}
              >
                <Icon className="size-[15px]" strokeWidth={1.9} />
              </span>

              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-medium text-strong">
                  {prescription.patient}
                </p>
                <p className="mt-0.5 truncate text-[11px] text-faint">
                  {prescription.medicine} · {prescription.items} items ·{" "}
                  {prescription.doctor}
                </p>
              </div>

              <div className="shrink-0 text-right">
                <span
                  className={cn(
                    "inline-flex h-[20px] items-center rounded-sm border px-2 text-[10.5px] font-medium",
                    statusStyles[prescription.status]
                  )}
                >
                  {prescription.status}
                </span>
                <p className="mt-1 text-[10.5px] whitespace-nowrap text-faint">
                  {prescription.time}
                </p>
              </div>
            </li>
          );
        })}
      </ul>

      <div className="border-t border-line-soft px-4 py-2.5 sm:px-5">
        <Link
          href="/prescriptions"
          className="text-[12px] font-medium text-brand-strong transition-colors hover:text-brand"
        >
          View all prescriptions →
        </Link>
      </div>
    </SectionCard>
  );
}