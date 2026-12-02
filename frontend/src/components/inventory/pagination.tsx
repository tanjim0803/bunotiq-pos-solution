"use client";

import type { ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

type PaginationProps = {
  summary: string;
  page: number;
  totalPages: number;
  onPageChange?: (page: number) => void;
  variant?: "numbers" | "fraction";
};

function PageButton({
  active,
  disabled,
  onClick,
  children,
  label,
}: {
  active?: boolean;
  disabled?: boolean;
  onClick?: () => void;
  children: ReactNode;
  label: string;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-current={active ? "page" : undefined}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "grid size-8 place-items-center rounded-sm text-[12px] font-medium tabular-nums transition-colors focus-visible:ring-2 focus-visible:ring-ring/40",
        active
          ? "bg-primary text-primary-foreground"
          : "text-muted-foreground hover:bg-surface-hover hover:text-foreground",
        disabled && "opacity-40"
      )}
    >
      {children}
    </button>
  );
}

export function Pagination({
  summary,
  page,
  totalPages,
  onPageChange,
  variant = "numbers",
}: PaginationProps) {
  const pages = Math.max(totalPages, 1);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3.5">
      <p className="text-[12px] text-muted-foreground">{summary}</p>

      <div className="flex items-center gap-1">
        <PageButton
          label="Previous page"
          disabled={page <= 1}
          onClick={() => onPageChange?.(page - 1)}
        >
          <ChevronLeft className="size-4" />
        </PageButton>

        {variant === "fraction" ? (
          <span className="px-2 text-[12px] font-medium text-body tabular-nums">
            {page}/{pages}
          </span>
        ) : (
          Array.from({ length: pages }, (_, index) => index + 1).map(
            (pageNumber) => (
              <PageButton
                key={pageNumber}
                label={`Page ${pageNumber}`}
                active={pageNumber === page}
                onClick={() => onPageChange?.(pageNumber)}
              >
                {pageNumber}
              </PageButton>
            )
          )
        )}

        <PageButton
          label="Next page"
          disabled={page >= pages}
          onClick={() => onPageChange?.(page + 1)}
        >
          <ChevronRight className="size-4" />
        </PageButton>
      </div>
    </div>
  );
}
