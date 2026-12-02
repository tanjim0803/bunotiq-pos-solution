import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

type ActionButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "outline" | "secondary" | "soft";
  size?: "md" | "sm";
};

const variants = {
  primary:
    "border-brand bg-brand text-brand-ink shadow-[0_10px_26px_-14px_rgba(201,241,90,0.85)] hover:bg-[#d6f77f]",
  outline:
    "border-brand/35 bg-brand/[0.04] text-brand-strong hover:bg-brand/10",
  secondary:
    "border-line bg-panel-raised text-body hover:border-line-strong hover:bg-surface-hover hover:text-foreground",
  soft: "border-brand/20 bg-brand/[0.06] text-body hover:bg-brand/10 hover:text-strong",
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
        "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border font-semibold whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40 disabled:pointer-events-none disabled:opacity-50 [&_svg]:shrink-0",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}
