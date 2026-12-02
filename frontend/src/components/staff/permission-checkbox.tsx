"use client";

import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

type PermissionCheckboxProps = {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
};

export function PermissionCheckbox({
  label,
  checked,
  onChange,
}: PermissionCheckboxProps) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 select-none">
      <span
        className={cn(
          "grid size-[18px] shrink-0 place-items-center rounded-[5px] border transition-colors",
          checked
            ? "border-brand bg-brand text-brand-ink"
            : "border-line-strong bg-surface-soft"
        )}
      >
        <input
          type="checkbox"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          className="sr-only"
        />
        <Check
          aria-hidden
          className={cn("size-3", checked ? "opacity-100" : "opacity-0")}
          strokeWidth={3.2}
        />
      </span>
      <span className="text-[13px] text-body">{label}</span>
    </label>
  );
}
