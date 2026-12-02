"use client";

import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type FilterChipProps = {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
};

export function FilterChip({ active, onClick, children }: FilterChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        "inline-flex h-8 items-center rounded-full border px-3.5 text-[12px] font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
        active
          ? "border-brand bg-brand text-brand-ink"
          : "border-line bg-panel text-subtle hover:border-line-strong hover:bg-surface-hover hover:text-foreground"
      )}
    >
      {children}
    </button>
  );
}
