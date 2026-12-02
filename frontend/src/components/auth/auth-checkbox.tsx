"use client";

import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

type AuthCheckboxProps = {
  checked: boolean;
  onChange: (checked: boolean) => void;
  children: React.ReactNode;
  id?: string;
  name?: string;
  className?: string;
};

export function AuthCheckbox({
  checked,
  onChange,
  children,
  id,
  name,
  className,
}: AuthCheckboxProps) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-2.5 text-[12.5px] leading-5 text-body select-none",
        className
      )}
    >
      <span className="relative mt-px grid size-[18px] shrink-0 place-items-center rounded-sm border border-line-strong bg-panel transition-colors has-[:checked]:border-primary has-[:checked]:bg-primary has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring/40 has-[:focus-visible]:ring-offset-2 has-[:focus-visible]:ring-offset-background">
        <input
          id={id}
          name={name}
          type="checkbox"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          className="peer absolute inset-0 cursor-pointer opacity-0"
        />
        <Check
          aria-hidden
          className="pointer-events-none size-3 text-primary-foreground opacity-0 peer-checked:opacity-100"
          strokeWidth={3.2}
        />
      </span>
      <span>{children}</span>
    </label>
  );
}