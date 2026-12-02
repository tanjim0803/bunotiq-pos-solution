import { MoreHorizontal } from "lucide-react";
import { cn } from "@/lib/utils";

type RowMenuProps = {
  label: string;
  className?: string;
};

export function RowMenu({ label, className }: RowMenuProps) {
  return (
    <button
      type="button"
      aria-label={`Actions for ${label}`}
      className={cn(
        "inline-grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40",
        className
      )}
    >
      <MoreHorizontal className="size-4" />
    </button>
  );
}