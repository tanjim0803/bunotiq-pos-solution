"use client";

/**
 * The 404.
 *
 * The catch-all route this replaced answered **"Coming soon — this page
 * is still being built"**, for any URL under the dashboard that did not
 * match a screen. That is a lie in both directions: it told the
 * operator that a page they had simply mistyped was under construction,
 * and it told the developers that a page they had never asked for was
 * being built. Both were wrong, and the second one hid a real gap.
 *
 * **A URL that does not exist says so.** If a screen is genuinely being
 * built, it is the screen's own page that says so — by name, and with
 * the endpoint it is waiting for (DEC-33). The not-found page has one
 * job, and it is to say that the address is wrong.
 */

import Link from "next/link";
import { ArrowLeft, FileQuestion } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";

export default function NotFoundPage() {
  const { t } = useMessages();

  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="flex w-full max-w-md flex-col items-center rounded-lg border border-line bg-panel px-8 py-12 text-center">
        <span className="grid size-12 place-items-center rounded-md bg-brand/10 text-brand-strong">
          <FileQuestion className="size-6" strokeWidth={1.8} aria-hidden="true" />
        </span>

        <h1 className="mt-5 font-display text-[26px] leading-tight font-medium text-foreground">
          {t("common.notFound.title")}
        </h1>

        <p className="mt-2 max-w-xs text-[13.5px] leading-relaxed text-muted-foreground">
          {t("common.notFound.detail")}
        </p>

        <Link
          href="/"
          className="mt-6 inline-flex h-9 items-center gap-2 rounded-md bg-primary px-4 text-[13px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          <ArrowLeft className="size-3.5" strokeWidth={2.4} aria-hidden="true" />
          {t("common.notFound.backToDashboard")}
        </Link>
      </div>
    </div>
  );
}
