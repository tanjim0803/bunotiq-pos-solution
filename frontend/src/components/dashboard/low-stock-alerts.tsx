import Link from "next/link";
import { PackageX, Pill, PillBottle, Tablets } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type StockItem = {
  name: string;
  category: string;
  left: number;
  reorder: number;
  critical: boolean;
  icon: LucideIcon;
  tone: string;
};

const items: StockItem[] = [
  {
    name: "Amoxicillin 500mg",
    category: "Antibiotics",
    left: 8,
    reorder: 25,
    critical: true,
    icon: Pill,
    tone: "bg-info/12 text-info",
  },
  {
    name: "Insulin Glargine",
    category: "Diabetes",
    left: 4,
    reorder: 15,
    critical: true,
    icon: PillBottle,
    tone: "bg-warning/12 text-warning",
  },
  {
    name: "Salbutamol Inhaler",
    category: "Respiratory",
    left: 11,
    reorder: 30,
    critical: false,
    icon: PillBottle,
    tone: "bg-brand/10 text-brand-strong",
  },
  {
    name: "Omeprazole 20mg",
    category: "Gastrointestinal",
    left: 14,
    reorder: 25,
    critical: false,
    icon: Tablets,
    tone: "bg-positive/12 text-positive",
  },
  {
    name: "Cetirizine 10mg",
    category: "Antihistamines",
    left: 18,
    reorder: 40,
    critical: false,
    icon: Tablets,
    tone: "bg-info/12 text-info",
  },
];

export function LowStockAlerts() {
  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center gap-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-warning/12 text-warning">
          <PackageX className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            Low stock &amp; reorder
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            Medicines at or below reorder level
          </p>
        </div>
        <span className="ml-auto rounded-sm border border-warning/25 bg-warning/10 px-2.5 py-1 text-[11px] font-medium text-warning">
          5 items
        </span>
      </div>

      <ul className="scrollbar-thin max-h-[292px] overflow-y-auto border-t border-line-soft">
        {items.map((item) => {
          const Icon = item.icon;
          const fill = Math.min(100, Math.round((item.left / item.reorder) * 100));

          return (
            <li
              key={item.name}
              className="flex items-center gap-3 border-b border-line-soft px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover sm:px-5"
            >
              <span
                className={cn(
                  "grid size-8 shrink-0 place-items-center rounded-sm",
                  item.tone
                )}
              >
                <Icon className="size-[15px]" strokeWidth={1.9} />
              </span>

              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-[13px] font-medium text-strong">
                    {item.name}
                  </p>
                  <span
                    className={cn(
                      "shrink-0 text-[11.5px] font-semibold tabular-nums",
                      item.critical ? "text-negative" : "text-warning"
                    )}
                  >
                    {item.left} left
                  </span>
                </div>
                <p className="mt-0.5 truncate text-[11px] text-faint">
                  {item.category} · reorder at {item.reorder}
                </p>
                <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-line-soft">
                  <div
                    className={cn(
                      "h-full rounded-full",
                      item.critical ? "bg-negative" : "bg-warning"
                    )}
                    style={{ width: `${fill}%` }}
                  />
                </div>
              </div>
            </li>
          );
        })}
      </ul>

      <div className="border-t border-line-soft px-4 py-2.5 sm:px-5">
        <Link
          href="/inventory/stock"
          className="text-[12px] font-medium text-brand-strong transition-colors hover:text-brand"
        >
          Manage stock levels →
        </Link>
      </div>
    </SectionCard>
  );
}