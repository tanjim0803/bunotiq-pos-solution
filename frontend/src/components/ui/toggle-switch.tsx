"use client";

import { cn } from "@/lib/utils";

type ToggleSwitchProps = {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  className?: string;
};

export function ToggleSwitch({
  checked,
  onChange,
  label,
  className,
}: ToggleSwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={cn(
        "relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/40 focus-visible:ring-offset-2 focus-visible:ring-offset-panel",
        checked
          ? "border-primary bg-primary"
          : "border-line-strong bg-surface-hover",
        className
      )}
    >
      <span
        className={cn(
          "absolute left-[3px] size-[18px] rounded-full bg-white shadow-sm transition-transform duration-200",
          checked && "translate-x-[20px]"
        )}
      />
    </button>
  );
}