"use client";

import { useState } from "react";
import { SettingRow } from "@/components/settings/setting-row";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

type SettingToggleProps = {
  title: string;
  description?: string;
  defaultChecked?: boolean;
  label?: string;
};

export function SettingToggle({
  title,
  description,
  defaultChecked = false,
  label,
}: SettingToggleProps) {
  const [checked, setChecked] = useState(defaultChecked);

  return (
    <SettingRow title={title} description={description}>
      <ToggleSwitch
        checked={checked}
        onChange={setChecked}
        label={label ?? title}
      />
    </SettingRow>
  );
}
