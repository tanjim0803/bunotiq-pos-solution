import {
  ClipboardList,
  Pill,
  ShoppingCart,
  TriangleAlert,
  Truck,
  UserPlus,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type QuickAction = {
  label: string;
  icon: LucideIcon;
  className: string;
  solid?: boolean;
};

const actions: QuickAction[] = [
  {
    label: "New Sale",
    icon: ShoppingCart,
    className:
      "bg-brand text-brand-ink shadow-[0_8px_22px_-8px_rgba(201,241,90,0.8)]",
    solid: true,
  },
  {
    label: "Add Medicine",
    icon: Pill,
    className:
      "bg-[#d6f78a] text-[#20300c] shadow-[0_8px_22px_-10px_rgba(214,247,138,0.55)]",
    solid: true,
  },
  {
    label: "Create PO",
    icon: ClipboardList,
    className: "bg-info/15 text-info",
  },
  {
    label: "Add Customer",
    icon: UserPlus,
    className: "bg-positive/15 text-positive",
  },
  {
    label: "Add Supplier",
    icon: Truck,
    className: "bg-warning/15 text-warning",
  },
  {
    label: "Expiry Alerts",
    icon: TriangleAlert,
    className: "bg-negative/15 text-negative",
  },
];

export function QuickActions() {
  return (
    <SectionCard className="dash-in p-4 sm:p-5">
      <h2 className="text-[14.5px] font-medium tracking-tight text-foreground">
        Quick Actions
      </h2>
      <div className="mt-4 grid grid-cols-3 gap-x-2 gap-y-5 sm:grid-cols-6">
        {actions.map(({ label, icon: Icon, className, solid }) => (
          <button
            key={label}
            type="button"
            className="group flex flex-col items-center gap-2.5 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
          >
            <span
              className={cn(
                "grid size-11 place-items-center rounded-xl transition-transform duration-200 group-hover:-translate-y-0.5 group-hover:scale-[1.04]",
                className
              )}
            >
              <Icon
                className="size-[19px]"
                strokeWidth={solid ? 2.1 : 1.9}
              />
            </span>
            <span className="text-[12.5px] font-medium text-body transition-colors group-hover:text-foreground">
              {label}
            </span>
          </button>
        ))}
      </div>
    </SectionCard>
  );
}
