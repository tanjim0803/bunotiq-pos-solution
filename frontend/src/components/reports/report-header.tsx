"use client";

/**
 * The report's header.
 *
 * **The export button downloads the report's CSV.** The CSV carries the
 * **same figures** as the JSON — a different rendering, not a different
 * calculation — so the download is the report the user is looking at,
 * not a re-run of it.
 */

import { Download } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { useMessages } from "@/components/offline/message-provider";

type ReportHeaderProps = {
  title: string;
  description: string;
  /** Called when the export button is pressed. */
  onExport?: () => void;
  /** Whether the export is in flight. */
  busy?: boolean;
};

export function ReportHeader({
  title,
  description,
  onExport,
  busy,
}: ReportHeaderProps) {
  const { t } = useMessages();

  return (
    <PageHeader
      title={title}
      description={description}
      actions={
        <ActionButton variant="outline" onClick={onExport} disabled={busy}>
          <Download className="size-4" strokeWidth={1.9} />
          {t("reports.export")}
        </ActionButton>
      }
    />
  );
}
