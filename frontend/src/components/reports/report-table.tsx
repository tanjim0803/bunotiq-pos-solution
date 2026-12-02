import type { ReactNode } from "react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

export type ReportAlign = "left" | "center" | "right";

export type ReportColumn<T> = {
  header: ReactNode;
  cell: (row: T) => ReactNode;
  align?: ReportAlign;
  className?: string;
  headerClassName?: string;
};

const alignments: Record<ReportAlign, string> = {
  left: "text-left",
  center: "text-center",
  right: "text-right",
};

type ReportTableCardProps<T> = {
  title?: string;
  columns: ReportColumn<T>[];
  rows: T[];
  getRowKey: (row: T) => string;
  minWidth?: string;
  emptyMessage?: string;
  className?: string;
  headerAside?: ReactNode;
};

export function ReportTableCard<T>({
  title,
  columns,
  rows,
  getRowKey,
  minWidth = "min-w-[640px]",
  emptyMessage = "No records found.",
  className,
  headerAside,
}: ReportTableCardProps<T>) {
  return (
    <SectionCard className={cn("dash-in overflow-hidden", className)}>
      {title || headerAside ? (
        <div className="flex items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
          {title ? (
            <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
              {title}
            </h2>
          ) : null}
          {headerAside}
        </div>
      ) : null}

      <div className="scrollbar-thin overflow-x-auto">
        <table className={cn("w-full border-collapse", minWidth)}>
          <thead>
            <tr className="border-b border-line">
              {columns.map((column, index) => (
                <th
                  key={index}
                  scope="col"
                  className={cn(
                    "px-4 py-3 text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase sm:px-5",
                    alignments[column.align ?? "left"],
                    column.headerClassName
                  )}
                >
                  {column.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={getRowKey(row)}
                className="border-b border-line-soft transition-colors last:border-b-0 hover:bg-surface-hover"
              >
                {columns.map((column, index) => (
                  <td
                    key={index}
                    className={cn(
                      "px-4 py-3.5 text-[13px] align-middle text-body sm:px-5",
                      alignments[column.align ?? "left"],
                      column.className
                    )}
                  >
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {rows.length === 0 ? (
        <p className="px-5 py-10 text-center text-[13px] text-faint">
          {emptyMessage}
        </p>
      ) : null}
    </SectionCard>
  );
}
