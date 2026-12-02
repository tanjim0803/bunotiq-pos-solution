import Link from "next/link";
import { Cross } from "lucide-react";
import { cn } from "@/lib/utils";

type BrandLogoProps = {
  variant?: "default" | "inverse";
  className?: string;
};

export function BrandLogo({ variant = "default", className }: BrandLogoProps) {
  const inverse = variant === "inverse";

  return (
    <Link
      href="/"
      className={cn(
        "inline-flex items-center gap-2.5 rounded-sm focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-offset-4 focus-visible:outline-none",
        inverse
          ? "focus-visible:ring-signal/50 focus-visible:ring-offset-[#173b2a]"
          : "focus-visible:ring-offset-background",
        className
      )}
      aria-label="BunotiQ home"
    >
      <span
        className={cn(
          "grid size-9 shrink-0 place-items-center rounded-md",
          inverse
            ? "bg-signal text-[#173b2a]"
            : "bg-primary text-primary-foreground"
        )}
      >
        <Cross className="size-[18px]" strokeWidth={2.4} />
      </span>
      <span
        className={cn(
          "text-[22px] leading-none font-semibold tracking-[-0.03em]",
          inverse ? "text-[#f3f7ec]" : "text-foreground"
        )}
      >
        BunotiQ
      </span>
    </Link>
  );
}