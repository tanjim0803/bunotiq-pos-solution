"use client";

import { useState } from "react";
import { SettingRow } from "@/components/settings/setting-row";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

type SettingToggleProps = {
  title: string;
  description?: string;
  /** The uncontrolled starting state. */
  defaultChecked?: boolean;
  /**
   * The controlled state. When this is given the toggle is driven from
   * the outside — which is what a form that tracks unsaved edits
   * needs — and `onChange` reports the new value.
   */
  checked?: boolean;
  onChange?: (checked: boolean) => void;
  label?: string;
};

export function SettingToggle({
  title,
  description,
  defaultChecked = false,
  checked,
  onChange,
  label,
}: SettingToggleProps) {
  const [internal, setInternal] = useState(defaultChecked);
  const controlled = checked !== undefined;

  function handleChange(next: boolean) {
    if (!controlled) setInternal(next);
    onChange?.(next);
  }

  return (
    <SettingRow title={title} description={description}>
      <ToggleSwitch
        checked={controlled ? checked : internal}
        onChange={handleChange}
        label={label ?? title}
      />
    </SettingRow>
  );
}
