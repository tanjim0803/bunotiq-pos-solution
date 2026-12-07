import Link from "next/link";
import { Pill, Stethoscope } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { formatDate, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The prescriptions waiting to be dispensed.
 *
 * The **count** in the corner is the server's count of every waiting
 * prescription, not of the rows on screen. The urgent ones are listed
 * first, and the patient name is shown — this is the dispensary's
 * queue, and the pharmacist works down it.
 *
 * The **clinical notes are not here.** They need the
 * `prescriptions.clinical_notes.view` permission, which a cashier does
 * not hold, and a dashboard is not the place to leak them.
 */

const statusStyles: Record<string, string> = {
  received: "border-info/25 bg-info/10 text-info",
  partially_dispensed: "border-warning/25 bg-warning/10 text-warning",
};

const statusLabels: Record<string, string> = {
  received: "Waiting",
  partially_dispensed: "Part dispensed",
};

export function PrescriptionQueue() {
  const { data } = useDashboard();

  const prescriptions = data?.pending_prescriptions ?? [];
  const total = data?.stats.pending_prescriptions ?? 0;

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
          {formatQuantity(total)} waiting
        </span>
      </div>

      {prescriptions.length === 0 ? (
        <p className="px-5 py-8 text-center text-[12.5px] text-faint">
          Nothing is waiting to be dispensed.
        </p>
      ) : (
        <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
          {prescriptions.map((prescription) => (
            <li
              key={prescription.prescription_id}
              className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
            >
              <span
                className={cn(
                  "grid size-8 shrink-0 place-items-center rounded-sm",
                  prescription.priority === "urgent"
                    ? "bg-negative/12 text-negative"
                    : "bg-info/12 text-info"
                )}
              >
                <Pill className="size-[15px]" strokeWidth={1.9} />
              </span>

              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-medium text-strong">
                  {prescription.patient_name}
                </p>
                <p className="mt-0.5 truncate text-[11px] text-faint">
                  {prescription.prescription_number} · issued{" "}
                  {formatDate(prescription.issue_date)}
                </p>
              </div>

              <div className="shrink-0 text-right">
                <span
                  className={cn(
                    "inline-flex h-[20px] items-center rounded-sm border px-2 text-[10.5px] font-medium",
                    statusStyles[prescription.status] ??
                      "border-line bg-surface-soft text-subtle"
                  )}
                >
                  {statusLabels[prescription.status] ?? prescription.status}
                </span>
                {prescription.priority === "urgent" ? (
                  <p className="mt-1 text-[10.5px] whitespace-nowrap text-negative">
                    Urgent
                  </p>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}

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
