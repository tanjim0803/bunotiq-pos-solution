"use client";

import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

type PermissionCheckboxProps = {
  label: string;
  /** The permission's own description, shown as the tooltip. */
  title?: string;
  /** A sensitive permission is marked, so the operator knows what it opens. */
  sensitive?: boolean;
  checked: boolean;
  onChange: (checked: boolean) => void;
};

export function PermissionCheckbox({
  label,
  title,
  sensitive = false,
  checked,
  onChange,
}: PermissionCheckboxProps) {
  return (
    <label
      title={title}
      className="flex cursor-pointer items-center gap-2.5 select-none"
    >
      <span
        className={cn(
          "grid size-[18px] shrink-0 place-items-center rounded-sm border transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring/40 has-[:focus-visible]:ring-offset-2 has-[:focus-visible]:ring-offset-panel",
          checked
            ? "border-primary bg-primary text-primary-foreground"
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
      {sensitive ? (
        <span
          aria-label="Sensitive permission"
          title="This permission opens something that changes money or stock."
          className="inline-grid size-[14px] shrink-0 place-items-center rounded-sm bg-warning/15 text-[9px] font-bold text-warning"
        >
          !
        </span>
      ) : null}
    </label>
  );
}
