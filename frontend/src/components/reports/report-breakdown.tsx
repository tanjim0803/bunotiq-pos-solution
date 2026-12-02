import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

export type BreakdownItem = {
  label: string;
  amount: string;
  meta?: string;
  bar: number;
};

type ReportBreakdownProps = {
  title: string;
  items: BreakdownItem[];
  className?: string;
};

export function ReportBreakdown({
  title,
  items,
  className,
}: ReportBreakdownProps) {
  return (
    <SectionCard className={cn("dash-in flex flex-col p-4 sm:p-5", className)}>
      <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
        {title}
      </h2>

      <ul className="mt-4 flex flex-1 flex-col justify-center gap-4">
        {items.map((item) => (
          <li key={item.label}>
            <div className="flex items-baseline justify-between gap-3 text-[12.5px]">
              <span className="truncate text-body">{item.label}</span>
              <span className="shrink-0 font-medium whitespace-nowrap text-strong tabular-nums">
                {item.amount}
                {item.meta ? (
                  <span className="ml-1 text-subtle">{item.meta}</span>
                ) : null}
              </span>
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-hover">
              <div
                className="h-full rounded-full bg-brand transition-[width] duration-500"
                style={{
                  width: `${Math.min(Math.max(item.bar, 0), 100)}%`,
                }}
              />
            </div>
          </li>
        ))}
      </ul>
    </SectionCard>
  );
}
