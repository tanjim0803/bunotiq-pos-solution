import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type IconTone =
  | "blue"
  | "rose"
  | "green"
  | "orange"
  | "violet"
  | "amber"
  | "cyan"
  | "pink"
  | "brand";

export const iconTones: Record<IconTone, string> = {
  blue: "bg-[#eff6ff] text-[#2563eb]",
  rose: "bg-[#fff1f2] text-[#e11d48]",
  green: "bg-[#ecfdf5] text-[#16a34a]",
  orange: "bg-[#fff7ed] text-[#ea580c]",
  violet: "bg-[#f5f3ff] text-[#7c3aed]",
  amber: "bg-[#fefce8] text-[#ca8a04]",
  cyan: "bg-[#ecfeff] text-[#0891b2]",
  pink: "bg-[#fdf2f8] text-[#db2777]",
  brand: "bg-brand/12 text-brand-strong",
};

type IconTileProps = {
  icon: LucideIcon;
  tone?: IconTone;
  size?: "sm" | "md" | "lg";
  className?: string;
};

const sizes = {
  sm: "size-8 rounded-[9px]",
  md: "size-10 rounded-[11px]",
  lg: "size-12 rounded-[13px]",
} as const;

const iconSizes = {
  sm: "size-[15px]",
  md: "size-[18px]",
  lg: "size-[21px]",
} as const;

export function IconTile({
  icon: Icon,
  tone = "brand",
  size = "md",
  className,
}: IconTileProps) {
  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center ring-1 ring-black/[0.04] ring-inset",
        sizes[size],
        iconTones[tone],
        className
      )}
    >
      <Icon className={iconSizes[size]} strokeWidth={1.9} />
    </span>
  );
}
