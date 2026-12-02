import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type Align = "left" | "center" | "right";

export type TableColumn<T> = {
  header: ReactNode;
  cell: (row: T) => ReactNode;
  align?: Align;
  headerClassName?: string;
  cellClassName?: string;
};

type DataTableProps<T> = {
  columns: TableColumn<T>[];
  rows: T[];
  getRowKey: (row: T) => string;
  minWidth?: string;
  className?: string;
  emptyMessage?: string;
  footer?: ReactNode;
};

const alignments: Record<Align, string> = {
  left: "text-left",
  center: "text-center",
  right: "text-right",
};

export function DataTable<T>({
  columns,
  rows,
  getRowKey,
  minWidth = "min-w-[960px]",
  className,
  emptyMessage = "No records found.",
  footer,
}: DataTableProps<T>) {
  return (
    <div
      className={cn(
        "dash-in overflow-hidden rounded-xl border border-line bg-panel",
        className
      )}
    >
      <div className="scrollbar-thin overflow-x-auto">
        <table className={cn("w-full border-collapse", minWidth)}>
          <thead>
            <tr className="border-b border-line bg-surface-soft">
              {columns.map((column, index) => (
                <th
                  key={index}
                  scope="col"
                  className={cn(
                    "px-5 py-3.5 text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase",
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
                      "px-5 py-3.5 text-[13px] align-middle text-body",
                      alignments[column.align ?? "left"],
                      column.cellClassName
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

      {footer}
    </div>
  );
}
