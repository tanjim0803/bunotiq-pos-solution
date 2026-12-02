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
  blue: "bg-[#e8eef4] text-[#2f5f8f] dark:bg-[#223140] dark:text-[#9cc4e4]",
  rose: "bg-[#f4e9e7] text-[#a9403a] dark:bg-[#382524] dark:text-[#e8a6a1]",
  green: "bg-[#e7efe4] text-[#2e7d4f] dark:bg-[#22352a] dark:text-[#8fd0aa]",
  orange: "bg-[#f4ede2] text-[#96621a] dark:bg-[#372c1e] dark:text-[#ddb47a]",
  violet: "bg-[#ece8f1] text-[#6f5587] dark:bg-[#2e2838] dark:text-[#c6b3da]",
  amber: "bg-[#f4efdd] text-[#856714] dark:bg-[#362f1c] dark:text-[#d9c27a]",
  cyan: "bg-[#e5eff0] text-[#2b6d74] dark:bg-[#203436] dark:text-[#93c9cf]",
  pink: "bg-[#f3e8ec] text-[#9a4a63] dark:bg-[#38252c] dark:text-[#dfa6b7]",
  brand: "bg-brand/10 text-brand-strong",
};

type IconTileProps = {
  icon: LucideIcon;
  tone?: IconTone;
  size?: "sm" | "md" | "lg";
  className?: string;
};

const sizes = {
  sm: "size-8 rounded-sm",
  md: "size-10 rounded-md",
  lg: "size-12 rounded-md",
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
        "grid shrink-0 place-items-center",
        sizes[size],
        iconTones[tone],
        className
      )}
    >
      <Icon className={iconSizes[size]} strokeWidth={1.9} />
    </span>
  );
}