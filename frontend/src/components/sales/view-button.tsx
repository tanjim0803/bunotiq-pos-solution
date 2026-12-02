import { Eye } from "lucide-react";
import { cn } from "@/lib/utils";

type ViewButtonProps = {
  label: string;
  className?: string;
};

export function ViewButton({ label, className }: ViewButtonProps) {
  return (
    <button
      type="button"
      aria-label={`View ${label}`}
      title={`View ${label}`}
      className={cn(
        "inline-grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40",
        className
      )}
    >
      <Eye className="size-4" strokeWidth={1.8} />
    </button>
  );
}