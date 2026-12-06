"use client";

/**
 * The report's date filters.
 *
 * **The filter drives the request.** The old component held its two
 * dates and did nothing with them — the submit handler only stopped the
 * form's default — so the report on screen was never the report for
 * the dates the user picked. The window is now handed **up**, and the
 * page re-fetches with it.
 *
 * The dates are the server's **business dates** — the Asia/Dhaka
 * calendar day. The server does the day-boundary shift, so the client
 * sends a plain `YYYY-MM-DD` and never has to think about the offset.
 */

import { useState, type FormEvent } from "react";
import { CalendarDays } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { useMessages } from "@/components/offline/message-provider";

type ReportFiltersProps = {
  /** The window's start, `YYYY-MM-DD`. */
  from: string;
  /** The window's end, `YYYY-MM-DD`. */
  to: string;
  /**
   * Called with the chosen window.
   *
   * The dates are sent only when the form is submitted, so the report is
   * not re-fetched on every keystroke.
   */
  onApply?: (window: { from: string; to: string }) => void;
  /** Whether a request is in flight. */
  busy?: boolean;
};

export function ReportFilters({ from, to, onApply, busy }: ReportFiltersProps) {
  const { t } = useMessages();

  const [fromValue, setFromValue] = useState(from);
  const [toValue, setToValue] = useState(to);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onApply?.({ from: fromValue, to: toValue });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-lg border border-line bg-panel p-3.5"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block min-w-0">
            <span className="mb-1.5 block text-[12px] font-medium text-subtle">
              {t("reports.filters.from")}
            </span>
            <input
              type="date"
              value={fromValue}
              onChange={(event) => setFromValue(event.target.value)}
              className="h-11 w-full rounded-md border border-line bg-surface-input px-3.5 text-[13px] text-body transition-colors focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
            />
          </label>
          <label className="block min-w-0">
            <span className="mb-1.5 block text-[12px] font-medium text-subtle">
              {t("reports.filters.to")}
            </span>
            <input
              type="date"
              value={toValue}
              onChange={(event) => setToValue(event.target.value)}
              className="h-11 w-full rounded-md border border-line bg-surface-input px-3.5 text-[13px] text-body transition-colors focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
            />
          </label>
        </div>

        <ActionButton
          type="submit"
          variant="primary"
          disabled={busy}
          className="h-11 shrink-0 lg:w-[104px]"
        >
          <CalendarDays className="size-4" strokeWidth={1.9} />
          {t("reports.filters.apply")}
        </ActionButton>
      </div>
    </form>
  );
}
