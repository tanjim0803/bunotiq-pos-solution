"use client";

/**
 * The sales trend.
 *
 * The chart is drawn from the server's `trend` array — fourteen
 * business days, oldest first, **including the days with no sales**.
 * The empty days are the point: a chart that omitted them would draw a
 * line straight through a quiet Tuesday and make it look like a quiet
 * Saturday.
 *
 * The amounts are converted to numbers here, and **only** here, to
 * place the points on the canvas. They arrive as strings so that
 * nothing upstream has to hold money in a float, and the numbers that
 * reach the screen are the numbers the server sent.
 */

import { useEffect, useRef, useState } from "react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency } from "@/lib/format";
import { weekdayLabel } from "@/lib/api/dashboard";
import { smoothPath } from "@/lib/chart";

export function SalesChart() {
  const { t } = useMessages();
  const { data } = useDashboard();
  const [width, setWidth] = useState(760);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;

    const observer = new ResizeObserver((entries) => {
      const nextWidth = entries[0]?.contentRect.width;
      if (nextWidth) setWidth(nextWidth);
    });

    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const trend = data?.trend ?? [];
  const labels = trend.map((point) => weekdayLabel(point.date));
  const values = trend.map((point) => Number(point.sales));

  const chartWidth = Math.max(width, 280);
  const chartHeight = 270;
  const pad = { top: 14, right: 10, bottom: 30, left: 52 };
  const plotWidth = chartWidth - pad.left - pad.right;
  const plotHeight = chartHeight - pad.top - pad.bottom;

  const highest = values.length ? Math.max(...values) : 0;
  // The axis is rounded up to a tidy step, so the top gridline is
  // always above the highest point. A flat week gets a non-zero axis
  // rather than a divide by zero.
  const rawStep = highest > 0 ? highest / 4 : 1;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const step = Math.max(1, Math.ceil(rawStep / magnitude) * magnitude);
  const max = Math.max(step, Math.ceil(highest / step) * step);

  const pointX = (index: number) =>
    pad.left +
    (trend.length > 1 ? (index * plotWidth) / (trend.length - 1) : plotWidth / 2);
  const pointY = (value: number) =>
    pad.top + plotHeight - (value / max) * plotHeight;

  const points = values.map((value, index) => ({
    x: pointX(index),
    y: pointY(value),
  }));

  const line = smoothPath(points);
  const baseY = pad.top + plotHeight;
  const area =
    points.length > 1
      ? `${line} L ${points[points.length - 1].x} ${baseY} L ${points[0].x} ${baseY} Z`
      : "";

  const gridValues = Array.from(
    { length: Math.round(max / step) + 1 },
    (_, index) => index * step
  ).reverse();

  const total = trend.reduce((sum, point) => sum + Number(point.sales), 0);
  const busiest = trend.reduce(
    (best, point) => (Number(point.sales) > Number(best.sales) ? point : best),
    trend[0] ?? { date: "", sales: "0", count: 0 },
  );

  return (
    <SectionCard className="flex h-full flex-col p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            {t("dashboard.salesChart.title")}
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            {t("dashboard.salesChart.subtitle")}
          </p>
        </div>

        <dl className="flex items-center gap-5 text-right">
          <div>
            <dt className="text-[11px] text-faint">{t("common.total")}</dt>
            <dd className="text-[13px] font-semibold text-strong tabular-nums">
              {formatCurrency(total.toFixed(2))}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-faint">
              {t("dashboard.salesChart.busiestDay")}
            </dt>
            <dd className="text-[13px] font-semibold text-strong tabular-nums">
              {busiest.date ? formatCurrency(busiest.sales) : "—"}
            </dd>
          </div>
        </dl>
      </div>

      <div ref={containerRef} className="mt-4 w-full overflow-hidden">
        <svg
          role="img"
          aria-label={t("dashboard.salesChart.label")}
          width="100%"
          height={chartHeight}
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
          preserveAspectRatio="none"
          className="block"
        >
          <defs>
            <linearGradient id="salesArea" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="0%"
                style={{ stopColor: "var(--chart-sales)", stopOpacity: 0.26 }}
              />
              <stop
                offset="100%"
                style={{ stopColor: "var(--chart-sales)", stopOpacity: 0 }}
              />
            </linearGradient>
          </defs>

          {gridValues.map((value) => {
            const y = pointY(value);
            return (
              <g key={value}>
                <line
                  x1={pad.left}
                  x2={chartWidth - pad.right}
                  y1={y}
                  y2={y}
                  className="stroke-line-soft"
                  strokeWidth={1}
                />
                <text
                  x={pad.left - 9}
                  y={y + 3}
                  textAnchor="end"
                  className="fill-faint"
                  fontSize={10.5}
                  fontFamily="inherit"
                >
                  {formatCurrency(value.toFixed(2))}
                </text>
              </g>
            );
          })}

          {trend.map((point, index) => (
            <g key={point.date}>
              <line
                x1={pointX(index)}
                x2={pointX(index)}
                y1={pad.top}
                y2={baseY}
                className="stroke-line-soft"
                strokeWidth={1}
                opacity={0.55}
              />
              <text
                x={pointX(index)}
                y={chartHeight - 8}
                textAnchor="middle"
                className="fill-faint"
                fontSize={10.5}
                fontFamily="inherit"
              >
                {labels[index]}
              </text>
            </g>
          ))}

          {points.length > 1 ? (
            <g className="chart-donut">
              <path d={area} fill="url(#salesArea)" />
              <path
                d={line}
                fill="none"
                strokeWidth={2.2}
                strokeLinecap="round"
                className="chart-line stroke-sales"
              />
              {points.map((point, index) => (
                <circle
                  key={trend[index].date}
                  cx={point.x}
                  cy={point.y}
                  r={2.4}
                  strokeWidth={1.6}
                  className="fill-card stroke-sales opacity-0 transition-opacity hover:opacity-100"
                />
              ))}
            </g>
          ) : null}
        </svg>
      </div>

      <p className="mt-auto pt-2 text-[11.5px] text-faint">
        A day with no sales is drawn as a flat line at zero. It is a
        real day, not a missing one.
      </p>
    </SectionCard>
  );
}
