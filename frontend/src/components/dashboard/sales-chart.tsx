"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type Period = "Daily" | "Weekly" | "Monthly" | "Yearly";

type Dataset = {
  labels: string[];
  sales: number[];
  purchases: number[];
  max: number;
  step: number;
};

const datasets: Record<Period, Dataset> = {
  Daily: {
    labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    sales: [3260, 3840, 3510, 4220, 4680, 5120, 4770],
    purchases: [2120, 2410, 2290, 2860, 3040, 3360, 3180],
    max: 6000,
    step: 2000,
  },
  Weekly: {
    labels: ["W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8"],
    sales: [21300, 23600, 22100, 25900, 24800, 28400, 30200, 32600],
    purchases: [13800, 15100, 14600, 17400, 16900, 19200, 20500, 21800],
    max: 40000,
    step: 10000,
  },
  Monthly: {
    labels: [
      "Jan",
      "Feb",
      "Mar",
      "Apr",
      "May",
      "Jun",
      "Jul",
      "Aug",
      "Sep",
      "Oct",
      "Nov",
      "Dec",
    ],
    sales: [
      18200, 20500, 21400, 19800, 22600, 23800, 25900, 25200, 28600, 29100,
      32400, 36200,
    ],
    purchases: [
      11200, 12800, 13600, 12200, 14800, 15400, 16200, 17800, 17100, 19800,
      20400, 22600,
    ],
    max: 40000,
    step: 10000,
  },
  Yearly: {
    labels: ["2021", "2022", "2023", "2024", "2025", "2026"],
    sales: [96000, 118000, 143000, 178000, 214000, 248000],
    purchases: [61000, 74000, 89500, 112000, 134000, 156000],
    max: 300000,
    step: 100000,
  },
};

const periods: Period[] = ["Daily", "Weekly", "Monthly", "Yearly"];

function formatAxis(value: number) {
  if (value === 0) return "$0";
  if (value >= 1000) return `$${Math.round(value / 1000)}k`;
  return `$${value}`;
}

function smoothPath(points: { x: number; y: number }[]) {
  if (points.length === 0) return "";
  let path = `M ${points[0].x} ${points[0].y}`;

  for (let index = 0; index < points.length - 1; index += 1) {
    const p0 = points[index - 1] ?? points[index];
    const p1 = points[index];
    const p2 = points[index + 1];
    const p3 = points[index + 2] ?? p2;

    const cp1x = p1.x + (p2.x - p0.x) / 6;
    const cp1y = p1.y + (p2.y - p0.y) / 6;
    const cp2x = p2.x - (p3.x - p1.x) / 6;
    const cp2y = p2.y - (p3.y - p1.y) / 6;

    path += ` C ${cp1x.toFixed(2)} ${cp1y.toFixed(2)}, ${cp2x.toFixed(2)} ${cp2y.toFixed(2)}, ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`;
  }

  return path;
}

export function SalesChart() {
  const [period, setPeriod] = useState<Period>("Monthly");
  const [width, setWidth] = useState(760);
  const containerRef = useRef<HTMLDivElement>(null);
  const data = datasets[period];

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

  const chartWidth = Math.max(width, 280);
  const chartHeight = 270;
  const pad = { top: 14, right: 10, bottom: 30, left: 42 };
  const plotWidth = chartWidth - pad.left - pad.right;
  const plotHeight = chartHeight - pad.top - pad.bottom;

  const pointX = (index: number) =>
    pad.left + (index * plotWidth) / (data.labels.length - 1);
  const pointY = (value: number) =>
    pad.top + plotHeight - (value / data.max) * plotHeight;

  const salesPoints = data.sales.map((value, index) => ({
    x: pointX(index),
    y: pointY(value),
  }));
  const purchasePoints = data.purchases.map((value, index) => ({
    x: pointX(index),
    y: pointY(value),
  }));

  const salesLine = smoothPath(salesPoints);
  const purchaseLine = smoothPath(purchasePoints);
  const baseY = pad.top + plotHeight;

  const salesArea = `${salesLine} L ${salesPoints[salesPoints.length - 1].x} ${baseY} L ${salesPoints[0].x} ${baseY} Z`;
  const purchaseArea = `${purchaseLine} L ${purchasePoints[purchasePoints.length - 1].x} ${baseY} L ${purchasePoints[0].x} ${baseY} Z`;

  const gridValues = Array.from(
    { length: data.max / data.step + 1 },
    (_, index) => index * data.step
  ).reverse();

  return (
    <SectionCard className="dash-in flex h-full flex-col p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
            Sales &amp; Purchase Overview
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            Revenue and expenditure comparison
          </p>
        </div>

        <div
          className="flex items-center gap-0.5 rounded-lg border border-line bg-surface-input p-[3px]"
          role="tablist"
          aria-label="Chart period"
        >
          {periods.map((item) => (
            <button
              key={item}
              type="button"
              role="tab"
              aria-selected={period === item}
              onClick={() => setPeriod(item)}
              className={cn(
                "h-[26px] rounded-md px-2.5 text-[11.5px] font-medium transition-colors",
                period === item
                  ? "bg-strong/10 text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.18)]"
                  : "text-subtle hover:text-foreground"
              )}
            >
              {item}
            </button>
          ))}
        </div>
      </div>

      <div ref={containerRef} className="mt-4 w-full overflow-hidden">
        <svg
          role="img"
          aria-label={`Sales and purchase overview chart, ${period.toLowerCase()} view`}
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
            <linearGradient id="purchaseArea" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="0%"
                style={{ stopColor: "var(--chart-purchases)", stopOpacity: 0.13 }}
              />
              <stop
                offset="100%"
                style={{ stopColor: "var(--chart-purchases)", stopOpacity: 0 }}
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
                  {formatAxis(value)}
                </text>
              </g>
            );
          })}

          {data.labels.map((label, index) => (
            <g key={label}>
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
                {label}
              </text>
            </g>
          ))}

          <g key={period} className="chart-donut">
            <path d={purchaseArea} fill="url(#purchaseArea)" />
            <path d={salesArea} fill="url(#salesArea)" />
            <path
              d={purchaseLine}
              fill="none"
              strokeWidth={2}
              strokeLinecap="round"
              className="chart-line stroke-purchases"
            />
            <path
              d={salesLine}
              fill="none"
              strokeWidth={2.2}
              strokeLinecap="round"
              className="chart-line stroke-sales"
            />
            {salesPoints.map((point, index) => (
              <circle
                key={`s-${data.labels[index]}`}
                cx={point.x}
                cy={point.y}
                r={2.4}
                strokeWidth={1.6}
                className="fill-card stroke-sales opacity-0 transition-opacity hover:opacity-100"
              />
            ))}
          </g>
        </svg>
      </div>

      <div className="mt-auto flex items-center justify-center gap-6 pt-2">
        <span className="flex items-center gap-1.5 text-[11.5px] text-subtle">
          <ArrowRight className="size-3.5 text-purchases" strokeWidth={2.2} />
          Purchase Expenditure
        </span>
        <span className="flex items-center gap-1.5 text-[11.5px] text-subtle">
          <ArrowRight className="size-3.5 text-sales" strokeWidth={2.2} />
          Sales Revenue
        </span>
      </div>
    </SectionCard>
  );
}
