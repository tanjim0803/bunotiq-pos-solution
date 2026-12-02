"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

type Preset = {
  id: string;
  label: string;
  primary: string;
  accent: string;
};

const presets: Preset[] = [
  { id: "teal", label: "Teal", primary: "#0f3d32", accent: "#c9f15a" },
  { id: "blue", label: "Blue", primary: "#1e3a8a", accent: "#38bdf8" },
  { id: "purple", label: "Purple", primary: "#4c1d95", accent: "#a78bfa" },
  { id: "green", label: "Green", primary: "#14532d", accent: "#4ade80" },
  { id: "red", label: "Red", primary: "#7f1d1d", accent: "#f87171" },
];

export function PresetColors() {
  const [selected, setSelected] = useState("teal");

  return (
    <div className="flex flex-wrap gap-2.5">
      {presets.map((preset) => {
        const active = selected === preset.id;

        return (
          <button
            key={preset.id}
            type="button"
            onClick={() => setSelected(preset.id)}
            aria-pressed={active}
            className={cn(
              "inline-flex h-10 items-center gap-2.5 rounded-lg border px-3 text-[12.5px] font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
              active
                ? "border-brand/60 bg-brand/[0.06] text-strong"
                : "border-line bg-panel-raised text-subtle hover:border-line-strong hover:text-foreground"
            )}
          >
            <span className="flex -space-x-1.5">
              <span
                className="size-4 rounded-full border border-black/20"
                style={{ backgroundColor: preset.primary }}
              />
              <span
                className="size-4 rounded-full border border-black/20"
                style={{ backgroundColor: preset.accent }}
              />
            </span>
            {preset.label}
          </button>
        );
      })}
    </div>
  );
}
