"use client";

/**
 * The appearance settings page.
 *
 * **The theme is real; the colours and the layout are not.**
 *
 * The theme works, because the app already has the mechanism:
 * `public/theme-init.js` reads the `bunotiq-theme` key before the first
 * paint, and the top bar's sun/moon toggle writes it. The selector
 * below writes the **same** key, so the two agree.
 *
 * The colours and the layout are a gap. There is no endpoint that
 * reads or writes a theme, and the design system's palette is
 * **compiled into the CSS** — `--brand`, `--signal`, `--line` and the
 * rest are CSS custom properties in `globals.css`, not values a
 * database holds. The old page offered a primary colour of `#0f3d32`
 * while the preset beside it offered `#173b2a` — the screen disagreed
 * with itself — and its colour pickers could not be read back at all,
 * because `ColorField` had no `onChange`.
 *
 * **A theme the shop cannot change is not a broken feature; it is a
 * design decision.** The palette is the application's, and the honest
 * thing is to show the palette that is in effect rather than to offer
 * colour pickers that do nothing.
 */

import { PageHeader } from "@/components/layout/page-header";
import { UnavailablePanel } from "@/components/ui/unavailable-panel";
import { useMessages } from "@/components/offline/message-provider";
import { UNAVAILABLE_ENDPOINTS } from "@/lib/api/stock";
import { ThemeSelector } from "@/components/settings/theme-selector";

export default function AppearanceSettingsPage() {
  const { t } = useMessages();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.appearance.title")}
        description={t("settings.appearance.subtitle")}
      />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[15.5px] font-medium tracking-tight text-strong">
          {t("settings.appearance.theme.title")}
        </h2>

        <div className="mt-4">
          <ThemeSelector />
        </div>
      </div>

      <UnavailablePanel endpoint={UNAVAILABLE_ENDPOINTS.appearance} />

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.appearance.palette.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.appearance.palette.detail")}
        </p>

        <ul className="mt-4 flex flex-wrap gap-2">
          {(
            [
              ["brand", "#173b2a"],
              ["signal", "#c3e06a"],
              ["info", "#2f6fb3"],
              ["warning", "#b26a1b"],
              ["negative", "#a13b34"],
            ] as const
          ).map(([token, hex]) => (
            <li
              key={token}
              className="flex items-center gap-2 rounded-sm border border-line bg-surface-soft px-2.5 py-1.5"
            >
              <span
                aria-hidden="true"
                className="size-4 rounded-sm ring-1 ring-inset ring-black/10"
                style={{ backgroundColor: hex }}
              />
              <span className="font-mono text-[11.5px] text-body">{token}</span>
              <span className="font-mono text-[11.5px] text-faint">{hex}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
