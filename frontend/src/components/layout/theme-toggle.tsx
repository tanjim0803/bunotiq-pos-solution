"use client";

import { Moon, Sun } from "lucide-react";

export function ThemeToggle() {
  function toggleTheme() {
    const root = document.documentElement;
    const isDark = root.classList.toggle("dark");

    try {
      localStorage.setItem("pharmaly-theme", isDark ? "dark" : "light");
    } catch {
      // Theme still applies for this session when storage is unavailable.
    }
  }

  return (
    <button
      type="button"
      onClick={toggleTheme}
      className="grid size-9 place-items-center rounded-lg text-subtle transition-colors hover:bg-surface-hover hover:text-foreground"
      aria-label="Toggle color theme"
      title="Toggle color theme"
    >
      <Sun
        className="hidden size-[18px] dark:block"
        strokeWidth={1.8}
      />
      <Moon
        className="size-[18px] dark:hidden"
        strokeWidth={1.8}
      />
    </button>
  );
}
