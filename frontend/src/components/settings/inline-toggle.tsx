"use client";

import { useState } from "react";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

type InlineToggleProps = {
  label: string;
  defaultChecked?: boolean;
};

export function InlineToggle({
  label,
  defaultChecked = false,
}: InlineToggleProps) {
  const [checked, setChecked] = useState(defaultChecked);

  return (
    <label className="flex cursor-pointer items-center gap-2.5">
      <ToggleSwitch checked={checked} onChange={setChecked} label={label} />
      <span className="text-[13px] text-body">{label}</span>
    </label>
  );
}
