import Link from "next/link";
import { ArrowUpRight, HeartPulse, Pill, Syringe, Truck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type Service = {
  label: string;
  description: string;
  href: string;
  icon: LucideIcon;
  tone: string;
};

const services: Service[] = [
  {
    label: "Prescription refills",
    description: "Repeat Rx & dispensing",
    href: "/prescriptions",
    icon: Pill,
    tone: "bg-brand/10 text-brand-strong",
  },
  {
    label: "Vaccinations",
    description: "Walk-in immunisation",
    href: "/sales/pos",
    icon: Syringe,
    tone: "bg-info/12 text-info",
  },
  {
    label: "Health checks",
    description: "BP, sugar & vitals",
    href: "/support",
    icon: HeartPulse,
    tone: "bg-negative/12 text-negative",
  },
  {
    label: "Home delivery",
    description: "Same-day medicine drop",
    href: "/sales",
    icon: Truck,
    tone: "bg-warning/12 text-warning",
  },
];

export function PharmacyServices() {
  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-5">
        <h2 className="text-[14px] font-semibold tracking-tight text-foreground">
          Pharmacy services
        </h2>
        <span className="text-[11.5px] text-faint">Everyday care</span>
      </div>

      <div className="grid grid-cols-1 gap-px bg-line sm:grid-cols-2 xl:grid-cols-4">
        {services.map(({ label, description, href, icon: Icon, tone }) => (
          <Link
            key={label}
            href={href}
            className="group flex items-center gap-3 bg-panel px-4 py-3.5 transition-colors hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <span
              className={cn(
                "grid size-10 shrink-0 place-items-center rounded-md",
                tone
              )}
            >
              <Icon className="size-[19px]" strokeWidth={1.9} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-strong">
                {label}
              </p>
              <p className="truncate text-[11px] text-muted-foreground">
                {description}
              </p>
            </div>
            <ArrowUpRight
              className="size-4 shrink-0 text-faint transition-colors group-hover:text-brand-strong"
              strokeWidth={1.9}
            />
          </Link>
        ))}
      </div>
    </SectionCard>
  );
}