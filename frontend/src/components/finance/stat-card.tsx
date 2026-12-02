import type { LucideIcon } from "lucide-react";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { cn } from "@/lib/utils";

type FinanceStatCardProps = {
  label: string;
  value: string;
  icon: LucideIcon;
  tone?: IconTone;
  valueClassName?: string;
};

export function FinanceStatCard({
  label,
  value,
  icon,
  tone = "brand",
  valueClassName,
}: FinanceStatCardProps) {
  return (
    <div className="dash-in flex items-center gap-3.5 rounded-xl border border-line bg-panel p-4">
      <IconTile icon={icon} tone={tone} />
      <div className="min-w-0">
        <p className="truncate text-[12.5px] font-medium text-subtle">{label}</p>
        <p
          className={cn(
            "mt-1.5 truncate text-[24px] leading-none font-semibold tracking-tight text-foreground tabular-nums",
            valueClassName
          )}
        >
          {value}
        </p>
      </div>
    </div>
  );
}
