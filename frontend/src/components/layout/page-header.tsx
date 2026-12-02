import type { ReactNode } from "react";
import { Cross } from "lucide-react";

type PageHeaderProps = {
  title: string;
  description: ReactNode;
  actions?: ReactNode;
};

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <header className="flex flex-col gap-4 border-b border-line pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <div className="flex items-center gap-2.5">
          <span className="grid size-9 shrink-0 place-items-center rounded-md bg-brand/10 text-brand-strong ring-1 ring-brand/15">
            <Cross className="size-[18px]" strokeWidth={2.2} />
          </span>
          <h1 className="font-display text-[30px] leading-[1.05] font-medium text-foreground">
            {title}
          </h1>
        </div>
        <p className="mt-2 max-w-[65ch] text-[13px] leading-relaxed text-muted-foreground">
          {description}
        </p>
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2.5">{actions}</div>
      ) : null}
    </header>
  );
}