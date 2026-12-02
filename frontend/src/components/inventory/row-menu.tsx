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
        "inline-grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground",
        className
      )}
    >
      <MoreHorizontal className="size-4" />
    </button>
  );
}
