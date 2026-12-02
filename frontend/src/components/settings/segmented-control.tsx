"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

type SegmentedControlProps = {
  options: string[];
  defaultValue: string;
  label?: string;
};

export function SegmentedControl({
  options,
  defaultValue,
  label = "Option",
}: SegmentedControlProps) {
  const [value, setValue] = useState(defaultValue);

  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex items-center gap-1 rounded-lg border border-line bg-panel-raised p-1"
    >
      {options.map((option) => {
        const active = value === option;

        return (
          <button
            key={option}
            type="button"
            onClick={() => setValue(option)}
            aria-pressed={active}
            className={cn(
              "h-8 rounded-md px-4 text-[12.5px] font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
              active
                ? "bg-brand text-brand-ink"
                : "text-subtle hover:bg-surface-hover hover:text-foreground"
            )}
          >
            {option}
          </button>
        );
      })}
    </div>
  );
}
