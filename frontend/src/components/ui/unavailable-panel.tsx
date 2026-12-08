"use client";

/**
 * The panel a screen shows when the server does not serve its data yet.
 *
 * **A screen that lies is worse than a screen that admits it.** The
 * contract specifies stock adjustments, transfers, counts, quotations,
 * notifications and tax rules, and each of those was at some point
 * marked "Phase 8+, specified but not built" — there was no endpoint
 * to call.
 *
 * The three honest options were: hide the screen, show it with fake
 * rows, or show it and say what is missing. Hiding the screen breaks a
 * link in the navigation; fake rows are a lie a pharmacist acts on.
 * So the screen stays, and it says plainly that the server does not
 * serve it yet.
 *
 * The panel names the endpoint, because "it is not built yet" is a
 * vague thing to hear and `POST /stock-adjustments` is a precise one.
 *
 * **Most of what this panel was for is now built.** The tax rules, the
 * stock adjustments, the transfers, the counts and the quotations each
 * have their endpoint and their real screen. What is left is the
 * notifications and the notification preferences — the panel is still
 * the honest answer for those, and still the one the contract asks
 * for (DEC-33).
 */

import { Wrench } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { cn } from "@/lib/utils";

type UnavailablePanelProps = {
  /** The endpoint that is not served, e.g. `/stock-adjustments`. */
  endpoint: string;
  className?: string;
};

export function UnavailablePanel({
  endpoint,
  className,
}: UnavailablePanelProps) {
  const { t } = useMessages();

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-line bg-panel px-5 py-14 text-center",
        className
      )}
    >
      <span className="grid size-11 place-items-center rounded-full bg-surface-soft text-faint">
        <Wrench className="size-5" strokeWidth={1.8} aria-hidden="true" />
      </span>

      <p className="text-[14px] font-semibold text-strong">
        {t("common.notAvailableInThisBuild")}
      </p>

      <p className="max-w-md text-[12.5px] leading-relaxed text-muted-foreground">
        {t("common.notAvailableInThisBuild.detail")}
      </p>

      <code className="rounded-sm border border-line bg-surface-soft px-2 py-1 font-mono text-[11.5px] text-subtle">
        {endpoint}
      </code>
    </div>
  );
}
