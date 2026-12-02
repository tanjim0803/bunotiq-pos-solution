import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type SettingsSectionProps = {
  title: ReactNode;
  description?: ReactNode;
  icon?: LucideIcon;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
};

export function SettingsSection({
  title,
  description,
  icon: Icon,
  action,
  children,
  className,
  bodyClassName,
}: SettingsSectionProps) {
  return (
    <section
      className={cn(
        "dash-in overflow-hidden rounded-xl border border-line bg-panel",
        className
      )}
    >
      <div className="flex items-center justify-between gap-3 px-5 pt-5 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          {Icon ? (
            <Icon
              className="size-[18px] shrink-0 text-brand-strong"
              strokeWidth={1.9}
            />
          ) : null}
          <div className="min-w-0">
            <h2 className="text-[15px] leading-tight font-semibold tracking-tight text-strong">
              {title}
            </h2>
            {description ? (
              <p className="mt-0.5 text-[12.5px] text-muted-foreground">
                {description}
              </p>
            ) : null}
          </div>
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>

      <div className={cn("px-5 pt-4 pb-5 sm:px-6", bodyClassName)}>
        {children}
      </div>
    </section>
  );
}
