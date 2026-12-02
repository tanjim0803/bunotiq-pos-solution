import { Clock, TriangleAlert } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

const alerts = [
  {
    name: "Amoxicillin 250mg",
    batch: "BAT-2026-015",
    date: "Nov 28, 2026",
    remaining: "Expired",
    expired: true,
  },
  {
    name: "Paracetamol Syrup",
    batch: "BAT-2026-008",
    date: "Dec 8, 2026",
    remaining: "6 days",
    expired: false,
  },
  {
    name: "Ibuprofen 400mg",
    batch: "BAT-2026-022",
    date: "Dec 14, 2026",
    remaining: "12 days",
    expired: false,
  },
  {
    name: "Cough Syrup DX",
    batch: "BAT-2026-011",
    date: "Dec 20, 2026",
    remaining: "18 days",
    expired: false,
  },
  {
    name: "Vitamin D Complex",
    batch: "BAT-2026-019",
    date: "Jan 5, 2027",
    remaining: "34 days",
    expired: false,
  },
  {
    name: "Losartan 50mg",
    batch: "BAT-2026-013",
    date: "Jan 12, 2027",
    remaining: "41 days",
    expired: false,
  },
];

export function ExpiryAlerts() {
  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong">
          <TriangleAlert className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            Expiry alerts
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            Batches nearing their expiry date
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-negative/25 bg-negative/10 px-2.5 py-1 text-[11px] font-medium text-negative">
          6 alerts
        </span>
      </div>

      <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
        {alerts.map((alert) => (
          <li
            key={alert.batch}
            className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
          >
            <span className="grid size-8 shrink-0 place-items-center rounded-sm border border-warning/25 bg-warning/10 text-warning">
              <Clock className="size-[15px]" strokeWidth={1.8} />
            </span>

            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-medium text-strong">
                {alert.name}
              </p>
              <p className="mt-0.5 text-[11px] text-faint">
                Batch: <span className="text-subtle">{alert.batch}</span>
              </p>
            </div>

            <div className="shrink-0 text-right">
              <p
                className={cn(
                  "text-[11.5px] font-medium",
                  alert.expired ? "text-negative" : "text-warning"
                )}
              >
                {alert.remaining}
              </p>
              <p className="mt-0.5 text-[11px] whitespace-nowrap text-faint">
                {alert.date}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </SectionCard>
  );
}
