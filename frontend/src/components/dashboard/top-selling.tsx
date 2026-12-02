import {
  Activity,
  Droplets,
  FlaskConical,
  HeartPulse,
  Pill,
  PillBottle,
  Tablets,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type Medicine = {
  name: string;
  category: string;
  price: string;
  units: number;
  stock: number;
  icon: LucideIcon;
  tone: string;
};

const medicines: Medicine[] = [
  {
    name: "Amoxicillin",
    category: "Antibiotics",
    price: "$2,450.00",
    units: 245,
    stock: 156,
    icon: Pill,
    tone: "bg-info/12 text-info",
  },
  {
    name: "Paracetamol",
    category: "Analgesics",
    price: "$1,560.00",
    units: 312,
    stock: 420,
    icon: Tablets,
    tone: "bg-negative/12 text-negative",
  },
  {
    name: "Omeprazole",
    category: "Gastrointestinal",
    price: "$2,835.00",
    units: 189,
    stock: 89,
    icon: PillBottle,
    tone: "bg-positive/12 text-positive",
  },
  {
    name: "Metformin",
    category: "Diabetes",
    price: "$2,004.00",
    units: 167,
    stock: 45,
    icon: FlaskConical,
    tone: "bg-warning/12 text-warning",
  },
  {
    name: "Amlodipine",
    category: "Cardiovascular",
    price: "$2,145.00",
    units: 143,
    stock: 78,
    icon: HeartPulse,
    tone: "bg-brand/10 text-brand-strong",
  },
  {
    name: "Cetirizine",
    category: "Antihistamines",
    price: "$1,188.00",
    units: 108,
    stock: 210,
    icon: Activity,
    tone: "bg-info/12 text-info",
  },
  {
    name: "Salbutamol",
    category: "Respiratory",
    price: "$2,610.00",
    units: 87,
    stock: 34,
    icon: Droplets,
    tone: "bg-[#14b8a6]/12 text-[#0f766e] dark:text-[#2dd4bf]",
  },
  {
    name: "Vitamin D3",
    category: "Vitamins",
    price: "$1,872.00",
    units: 234,
    stock: 167,
    icon: Pill,
    tone: "bg-warning/12 text-warning",
  },
];

export function TopSelling() {
  return (
    <SectionCard className="dash-in h-full overflow-hidden">
      <div className="px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          Top Selling Medicines
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          Best performers this month
        </p>
      </div>

      <ul className="scrollbar-thin max-h-[420px] overflow-y-auto">
        {medicines.map((medicine, index) => {
          const Icon = medicine.icon;
          const lowStock = medicine.stock < 50;

          return (
            <li
              key={medicine.name}
              className="flex items-center gap-2.5 border-t border-line-soft px-4 py-2.5 transition-colors hover:bg-surface-hover sm:px-5"
            >
              <span className="w-4 shrink-0 text-[11px] font-medium text-faint tabular-nums">
                #{index + 1}
              </span>

              <span
                className={cn(
                  "grid size-8 shrink-0 place-items-center rounded-[9px]",
                  medicine.tone
                )}
              >
                <Icon className="size-[15px]" strokeWidth={1.9} />
              </span>

              <div className="min-w-0 flex-1">
                <p className="truncate text-[12.5px] font-medium text-strong">
                  {medicine.name}
                </p>
                <p className="truncate text-[10.5px] text-faint">
                  {medicine.category}
                </p>
              </div>

              <div className="shrink-0 text-right">
                <p className="text-[12px] font-semibold whitespace-nowrap text-strong tabular-nums">
                  {medicine.price}
                </p>
                <p className="text-[10.5px] whitespace-nowrap text-faint">
                  {medicine.units} units
                </p>
              </div>

              <span
                className={cn(
                  "ml-1 inline-flex h-[19px] w-[48px] shrink-0 items-center justify-center rounded-md border text-[10px] font-medium tabular-nums",
                  lowStock
                    ? "border-warning/25 bg-warning/10 text-warning"
                    : "border-positive/25 bg-positive/10 text-positive"
                )}
              >
                {medicine.stock} left
              </span>
            </li>
          );
        })}
      </ul>
    </SectionCard>
  );
}
