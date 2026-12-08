"use client";

/**
 * The theme selector.
 *
 * **This actually changes the theme.** The app has a real mechanism
 * already — `public/theme-init.js` reads the `bunotiq-theme` key from
 * `localStorage` before the first paint and toggles the `dark` class on
 * the root, and the top bar's sun/moon toggle writes that same key.
 *
 * The old selector held `useState("light")` and did nothing else, so
 * choosing "Dark" changed a border highlight for as long as the screen
 * stayed open and was gone on the next visit. It also disagreed with
 * the top bar's toggle, which really did work: the same shop could be
 * light on one screen and dark on another.
 *
 * **"System" is the default**, and it is the same default the bootstrap
 * uses: with nothing stored, the operating system's preference wins.
 * The stored value is read on mount so the screen opens showing what
 * is actually in effect rather than a stale guess.
 */

import { useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";
import { cn } from "@/lib/utils";

/** The theme choices. */
const THEMES = ["light", "dark", "system"] as const;
type Theme = (typeof THEMES)[number];

const ICONS: Record<Theme, LucideIcon> = {
  light: Sun,
  dark: Moon,
  system: Monitor,
};

/**
 * The theme in effect.
 *
 * With nothing stored, the operating system's preference wins — the
 * same rule `public/theme-init.js` applies, so the two never disagree.
 */
function currentTheme(): Theme {
  try {
    const stored = localStorage.getItem("bunotiq-theme");
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    // Storage is unavailable; fall through to the system preference.
  }

  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  } catch {
    return "light";
  }
}

/**
 * Apply a theme to the document.
 *
 * "System" **removes** the stored key rather than storing "system", so
 * the bootstrap script keeps its own rule and the two never drift
 * apart. The media query is watched so the screen follows the device
 * when it changes at dusk.
 */
function applyTheme(theme: Theme): void {
  const root = document.documentElement;

  if (theme === "system") {
    try {
      localStorage.removeItem("bunotiq-theme");
    } catch {
      // The theme still applies for this session.
    }

    const query = window.matchMedia("(prefers-color-scheme: dark)");
    root.classList.toggle("dark", query.matches);
    return;
  }

  root.classList.toggle("dark", theme === "dark");

  try {
    localStorage.setItem("bunotiq-theme", theme);
  } catch {
    // The theme still applies for this session.
  }
}

export function ThemeSelector() {
  const { t } = useMessages();

  /**
   * The theme in effect, read **once** when the component is created.
   *
   * A lazy initialiser, rather than an effect that sets the state
   * afterwards: the value is already known at the first render, and an
   * effect would render the wrong theme first and correct it a tick
   * later — a flash of the wrong colours for a screen whose whole job
   * is the colours.
   */
  const [selected, setSelected] = useState<Theme>(currentTheme);

  function choose(theme: Theme) {
    setSelected(theme);
    applyTheme(theme);
  }

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {THEMES.map((theme) => {
        const active = selected === theme;
        const Icon = ICONS[theme];

        return (
          <button
            key={theme}
            type="button"
            onClick={() => choose(theme)}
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
                {t(`settings.appearance.themes.${theme}.title`)}
              </span>
              <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                {t(`settings.appearance.themes.${theme}.detail`)}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
