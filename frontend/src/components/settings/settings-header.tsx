import { Save } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";

type SettingsHeaderProps = {
  title: string;
  description: string;
};

export function SettingsHeader({ title, description }: SettingsHeaderProps) {
  return (
    <PageHeader
      title={title}
      description={description}
      actions={
        <ActionButton variant="primary">
          <Save className="size-4" strokeWidth={2} />
          Save Changes
        </ActionButton>
      }
    />
  );
}
