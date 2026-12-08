"use client";

/**
 * The stock on hand, by category.
 *
 * The segments are the shop's own categories and the shop's own
 * figures. A category whose medicine has no category is shown as
 * **"Uncategorised"** rather than dropped — a medicine that vanishes
 * from the chart is a medicine the manager has stopped seeing.
 *
 * The share is of the **value at cost**, so the chart and the
 * inventory tile on the same screen cannot disagree.
 */

import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency } from "@/lib/format";

const COLOURS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
  "var(--chart-6)",
];

const radius = 69;
const circumference = 2 * Math.PI * radius;
const gap = 5;

export function CategoryDonut() {
  const { t } = useMessages();
  const { data } = useDashboard();

  const rows = data?.stock_by_category ?? [];
  const total = rows.reduce((sum, row) => sum + Number(row.value), 0);

  const segments = rows.map((row, index) => ({
    label: row.name,
    value: total > 0 ? (Number(row.value) / total) * 100 : 0,
    amount: row.value,
    color: COLOURS[index % COLOURS.length],
  }));

  return (
    <SectionCard className="flex h-full flex-col p-4 sm:p-5">
      <div>
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          {t("dashboard.categoryDonut.title")}
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          {t("dashboard.categoryDonut.subtitle")}
        </p>
      </div>

      {segments.length === 0 ? (
        <p className="flex flex-1 items-center justify-center py-10 text-center text-[12.5px] text-faint">
          {t("dashboard.noCategoryStock")}
        </p>
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 py-4">
          <svg
            viewBox="0 0 200 200"
            className="size-[184px]"
            role="img"
            aria-label={t("dashboard.categoryDonut.label")}
          >
            <circle
              cx="100"
              cy="100"
              r={radius}
              fill="none"
              strokeWidth="23"
              className="stroke-line-soft"
            />
            <g transform="rotate(-90 100 100)">
              {segments.map((segment, index) => {
                const length = (segment.value / 100) * circumference;
                const dash = Math.max(length - gap, 1);
                const offset =
                  (segments
                    .slice(0, index)
                    .reduce((sum, entry) => sum + entry.value, 0) /
                    100) *
                  circumference;

                return (
                  <circle
                    key={segment.label}
                    cx="100"
                    cy="100"
                    r={radius}
                    fill="none"
                    strokeWidth="23"
                    strokeDasharray={`${dash} ${circumference}`}
                    strokeDashoffset={-offset}
                    strokeLinecap="butt"
                    style={{ stroke: segment.color }}
                    className="transition-[stroke-width] duration-200 hover:stroke-[26]"
                  >
                    <title>{`${segment.label}: ${formatCurrency(segment.amount)}`}</title>
                  </circle>
                );
              })}
            </g>
          </svg>

          <ul className="grid w-full grid-cols-2 gap-x-4 gap-y-2">
            {segments.map((segment) => (
              <li
                key={segment.label}
                className="flex min-w-0 items-center gap-1.5 text-[11.5px]"
              >
                <span
                  className="size-1.5 shrink-0 rounded-full"
                  style={{ backgroundColor: segment.color }}
                />
                <span className="flex-1 truncate text-subtle">{segment.label}</span>
                <span className="shrink-0 font-medium text-faint tabular-nums">
                  {segment.value.toFixed(0)}%
                </span>
              </li>
            ))}
          </ul>

          <p className="text-[11.5px] text-faint">
            {formatCurrency(total.toFixed(2))} of stock, at cost.
          </p>
        </div>
      )}
    </SectionCard>
  );
}
