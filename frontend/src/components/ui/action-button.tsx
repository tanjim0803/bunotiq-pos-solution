import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

type ActionButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "outline" | "secondary" | "soft";
  size?: "md" | "sm";
};

const variants = {
  primary:
    "border-primary bg-primary text-primary-foreground hover:bg-primary/90",
  outline:
    "border-line bg-panel text-body hover:border-line-strong hover:bg-surface-hover hover:text-foreground",
  secondary:
    "border-line bg-panel-raised text-body hover:border-line-strong hover:bg-surface-hover hover:text-foreground",
  soft: "border-brand/20 bg-brand/[0.06] text-brand-strong hover:bg-brand/10",
} as const;

const sizes = {
  md: "h-10 px-4 text-[13px]",
  sm: "h-9 px-3.5 text-[12.5px]",
} as const;

export function ActionButton({
  variant = "secondary",
  size = "md",
  className,
  type = "button",
  ...props
}: ActionButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex shrink-0 items-center justify-center gap-2 rounded-md border font-semibold whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:shrink-0",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}