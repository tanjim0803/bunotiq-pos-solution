"use client";

import type { ReactNode } from "react";
import { ChevronDown, Search } from "lucide-react";
import { cn } from "@/lib/utils";

type ToolbarProps = {
  children: ReactNode;
  className?: string;
};

export function Toolbar({ children, className }: ToolbarProps) {
  return (
    <div
      className={cn(
        "dash-in rounded-xl border border-line bg-panel p-3",
        className
      )}
    >
      {children}
    </div>
  );
}

type SearchFieldProps = {
  placeholder: string;
  value?: string;
  onChange?: (value: string) => void;
  className?: string;
  ariaLabel?: string;
};

export function SearchField({
  placeholder,
  value,
  onChange,
  className,
  ariaLabel,
}: SearchFieldProps) {
  return (
    <label className={cn("relative block min-w-0", className)}>
      <span className="sr-only">{ariaLabel ?? placeholder}</span>
      <Search
        className="pointer-events-none absolute top-1/2 left-3.5 size-[15px] -translate-y-1/2 text-faint"
        strokeWidth={1.9}
      />
      <input
        type="search"
        value={value}
        onChange={(event) => onChange?.(event.target.value)}
        placeholder={placeholder}
        className="h-11 w-full rounded-lg border border-line bg-surface-input pr-3 pl-10 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
      />
    </label>
  );
}

export type SelectOption = {
  value: string;
  label: string;
};

type SelectProps = {
  options: SelectOption[];
  value: string;
  onChange: (value: string) => void;
  ariaLabel: string;
  className?: string;
};

export function Select({
  options,
  value,
  onChange,
  ariaLabel,
  className,
}: SelectProps) {
  return (
    <div className={cn("relative shrink-0", className)}>
      <select
        aria-label={ariaLabel}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-11 w-full min-w-[132px] appearance-none rounded-lg border border-line bg-panel-raised pr-9 pl-3.5 text-[13px] text-body transition-colors hover:border-line-strong focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-faint"
        strokeWidth={2}
      />
    </div>
  );
}
