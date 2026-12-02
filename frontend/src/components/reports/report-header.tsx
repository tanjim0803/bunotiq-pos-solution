import { Download } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";

type ReportHeaderProps = {
  title: string;
  description: string;
};

export function ReportHeader({ title, description }: ReportHeaderProps) {
  return (
    <PageHeader
      title={title}
      description={description}
      actions={
        <ActionButton variant="outline">
          <Download className="size-4" strokeWidth={1.9} />
          Export Report
        </ActionButton>
      }
    />
  );
}
