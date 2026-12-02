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
        "flex cursor-pointer items-start gap-2.5 text-[13px] leading-5 text-[#5f6b6b] select-none",
        className
      )}
    >
      <span className="relative mt-px grid size-[18px] shrink-0 place-items-center rounded-[5px] border border-[#cfd8d8] bg-white transition-colors has-[:checked]:border-[#c9f15a] has-[:checked]:bg-[#c9f15a]">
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
          className="pointer-events-none size-3 text-[#15200c] opacity-0 peer-checked:opacity-100"
          strokeWidth={3.2}
        />
      </span>
      <span>{children}</span>
    </label>
  );
}
