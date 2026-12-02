"use client";

import { useEffect, useId, useRef, useState } from "react";
import { SectionCard } from "@/components/dashboard/section-card";
import { smoothPath, type ChartPoint } from "@/lib/chart";
import { formatCurrency, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

type ReportTrendChartProps = {
  title: string;
  labels: string[];
  values: number[];
  format?: "currency" | "number";
  color?: string;
  height?: number;
  className?: string;
};

export function ReportTrendChart({
  title,
  labels,
  values,
  format = "number",
  color = "var(--color-brand)",
  height = 260,
  className,
}: ReportTrendChartProps) {
  const formatValue = format === "currency" ? formatCurrency : formatNumber;
  const [width, setWidth] = useState(760);
  const containerRef = useRef<HTMLDivElement>(null);
  const gradientId = `trend-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;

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

  const chartWidth = Math.max(width, 320);
  const pad = { top: 36, right: 18, bottom: 30, left: 18 };
  const plotWidth = chartWidth - pad.left - pad.right;
  const plotHeight = height - pad.top - pad.bottom;
  const peak = Math.max(...values, 1);
  const scaleMax = peak * 1.18;

  const pointX = (index: number) =>
    labels.length > 1
      ? pad.left + (index * plotWidth) / (labels.length - 1)
      : pad.left + plotWidth / 2;
  const pointY = (value: number) =>
    pad.top + plotHeight - (value / scaleMax) * plotHeight;

  const points: ChartPoint[] = values.map((value, index) => ({
    x: pointX(index),
    y: pointY(value),
  }));

  const line = smoothPath(points);
  const baseY = pad.top + plotHeight;
  const area = points.length
    ? `${line} L ${points[points.length - 1].x} ${baseY} L ${points[0].x} ${baseY} Z`
    : "";

  return (
    <SectionCard className={cn("flex flex-col p-4 sm:p-5", className)}>
      <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
        {title}
      </h2>

      <div ref={containerRef} className="mt-3 w-full overflow-hidden">
        <svg
          role="img"
          aria-label={title}
          width="100%"
          height={height}
          viewBox={`0 0 ${chartWidth} ${height}`}
          preserveAspectRatio="none"
          className="block"
        >
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="0%"
                style={{ stopColor: color, stopOpacity: 0.28 }}
              />
              <stop
                offset="100%"
                style={{ stopColor: color, stopOpacity: 0 }}
              />
            </linearGradient>
          </defs>

          <path d={area} fill={`url(#${gradientId})`} />
          <path
            d={line}
            fill="none"
            strokeWidth={2.2}
            strokeLinecap="round"
            className="chart-line"
            style={{ stroke: color }}
          />

          {points.map((point, index) => (
            <g key={labels[index] ?? index}>
              <circle
                cx={point.x}
                cy={point.y}
                r={3}
                strokeWidth={2}
                className="fill-card"
                style={{ stroke: color }}
              />
              <text
                x={point.x}
                y={point.y - 12}
                textAnchor="middle"
                className="fill-strong"
                fontSize={12}
                fontWeight={600}
                fontFamily="inherit"
              >
                {formatValue(values[index])}
              </text>
            </g>
          ))}

          {labels.map((label, index) => (
            <text
              key={label}
              x={pointX(index)}
              y={height - 9}
              textAnchor="middle"
              className="fill-faint"
              fontSize={11}
              fontFamily="inherit"
            >
              {label}
            </text>
          ))}
        </svg>
      </div>
    </SectionCard>
  );
}
