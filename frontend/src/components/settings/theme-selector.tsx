"use client";

import { useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type ThemeOption = {
  id: string;
  label: string;
  description: string;
  icon: LucideIcon;
};

const themes: ThemeOption[] = [
  {
    id: "light",
    label: "Light",
    description: "Clean and bright interface",
    icon: Sun,
  },
  {
    id: "dark",
    label: "Dark",
    description: "Easy on the eyes in low light",
    icon: Moon,
  },
  {
    id: "system",
    label: "System",
    description: "Follow your device settings",
    icon: Monitor,
  },
];

export function ThemeSelector() {
  const [selected, setSelected] = useState("light");

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {themes.map((theme) => {
        const active = selected === theme.id;
        const Icon = theme.icon;

        return (
          <button
            key={theme.id}
            type="button"
            onClick={() => setSelected(theme.id)}
            aria-pressed={active}
            className={cn(
              "flex flex-col items-start gap-2.5 rounded-lg border p-4 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
              active
                ? "border-brand/60 bg-brand/[0.06]"
                : "border-line bg-panel-raised hover:border-line-strong hover:bg-surface-hover"
            )}
          >
            <Icon
              className={cn(
                "size-[18px]",
                active ? "text-brand-strong" : "text-subtle"
              )}
              strokeWidth={1.9}
            />
            <span>
              <span className="block text-[13.5px] font-medium text-strong">
                {theme.label}
              </span>
              <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                {theme.description}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
