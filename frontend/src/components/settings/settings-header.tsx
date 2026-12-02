"use client";

import { useState } from "react";
import { Check, Save } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";

type SettingsHeaderProps = {
  title: string;
  description: string;
};

export function SettingsHeader({ title, description }: SettingsHeaderProps) {
  const [saved, setSaved] = useState(false);

  function handleSave() {
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2000);
  }

  return (
    <>
      <PageHeader
        title={title}
        description={description}
        actions={
          <ActionButton variant="primary" onClick={handleSave}>
            {saved ? (
              <Check className="size-4" strokeWidth={2.2} />
            ) : (
              <Save className="size-4" strokeWidth={2} />
            )}
            {saved ? "Saved" : "Save changes"}
          </ActionButton>
        }
      />
      <span role="status" aria-live="polite" className="sr-only">
        {saved ? "Settings saved" : ""}
      </span>
    </>
  );
}