"use client";

import { useState, type FormEvent } from "react";
import { CalendarDays } from "lucide-react";
import { ActionButton } from "@/components/inventory/action-button";

type ReportFiltersProps = {
  from: string;
  to: string;
};

export function ReportFilters({ from, to }: ReportFiltersProps) {
  const [fromValue, setFromValue] = useState(from);
  const [toValue, setToValue] = useState(to);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="dash-in rounded-xl border border-line bg-panel p-3.5"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block min-w-0">
            <span className="mb-1.5 block text-[12px] font-medium text-subtle">
              From
            </span>
            <input
              type="date"
              value={fromValue}
              onChange={(event) => setFromValue(event.target.value)}
              className="h-11 w-full rounded-lg border border-line bg-surface-input px-3.5 text-[13px] text-body transition-colors focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
            />
          </label>
          <label className="block min-w-0">
            <span className="mb-1.5 block text-[12px] font-medium text-subtle">
              To
            </span>
            <input
              type="date"
              value={toValue}
              onChange={(event) => setToValue(event.target.value)}
              className="h-11 w-full rounded-lg border border-line bg-surface-input px-3.5 text-[13px] text-body transition-colors focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
            />
          </label>
        </div>

        <ActionButton
          type="submit"
          variant="primary"
          className="h-11 shrink-0 lg:w-[104px]"
        >
          <CalendarDays className="size-4" strokeWidth={1.9} />
          Apply
        </ActionButton>
      </div>
    </form>
  );
}
