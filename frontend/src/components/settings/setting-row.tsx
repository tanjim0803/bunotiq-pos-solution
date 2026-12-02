import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type SettingRowProps = {
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  className?: string;
};

export function SettingRow({
  title,
  description,
  children,
  className,
}: SettingRowProps) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-4 py-3.5",
        className
      )}
    >
      <div className="min-w-0">
        <p className="text-[13.5px] font-medium text-strong">{title}</p>
        {description ? (
          <p className="mt-0.5 text-[12px] text-muted-foreground">
            {description}
          </p>
        ) : null}
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}
