"use client";

/**
 * The appearance settings page.
 *
 * **The theme is real, and the colours are real too.**
 *
 * The theme works, because the app already has the mechanism:
 * `public/theme-init.js` reads the `bunotiq-theme` key before the first
 * paint, and the top bar's sun/moon toggle writes it. The selector
 * below writes the **same** key, so the two agree.
 *
 * The colours come from `GET /api/v1/settings/appearance`, which holds
 * the shop's palette as an **override** on top of the design system's
 * compiled-in one. The compiled palette stays compiled in — the build
 * must not depend on a database to be legible — and what the server
 * holds is what the shop has **changed**, applied as a CSS-variable
 * override on the document.
 *
 * The old page listed five **invented** hexes — `#173b2a`, `#c3e06a`,
 * `#2f6fb3`, `#b26a1b`, `#a13b34` — that the server had never heard
 * of, and offered a primary colour of `#0f3d32` beside a preset of
 * `#173b2a`: the screen disagreed with itself, and neither value was
 * the colour that was actually in effect. There was also no endpoint
 * to change them — `PUT /api/v1/settings/appearance` is that endpoint
 * now — and its colour pickers could not be read back at all, because
 * `ColorField` had no `onChange`.
 */

import { useState } from "react";
import { Loader2, Palette, Plus, X } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { ErrorState } from "@/components/ui/resource-state";
import { useResource } from "@/hooks/use-resource";
import { useMessages } from "@/components/offline/message-provider";
import { fetchAppearance } from "@/lib/api/settings";
import { ThemeSelector } from "@/components/settings/theme-selector";
import {
  AppearancePalette,
  AppearancePaletteEditor,
} from "@/components/settings/appearance-palette";

export default function AppearanceSettingsPage() {
  const { t } = useMessages();
  const appearance = useResource(() => fetchAppearance(), []);
  const [editing, setEditing] = useState(false);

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

      <div className="rounded-lg border border-line bg-panel p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-[13.5px] font-semibold text-strong">
            {t("settings.appearance.palette.title")}
          </h2>

          {appearance.data ? (
            <ActionButton
              variant="primary"
              size="sm"
              onClick={() => setEditing((open) => !open)}
              disabled={editing}
            >
              {editing ? (
                <X className="size-3.5" strokeWidth={2.2} />
              ) : (
                <Plus className="size-3.5" strokeWidth={2.2} />
              )}
              {editing
                ? t("settings.appearance.palette.editor.cancel")
                : t("settings.appearance.palette.action.edit")}
            </ActionButton>
          ) : null}
        </div>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.appearance.palette.detail")}
        </p>

        {appearance.error ? (
          <div className="mt-4">
            <ErrorState
              message={appearance.error.message}
              onRetry={appearance.reload}
            />
          </div>
        ) : appearance.data ? (
          <div className="mt-4">
            <AppearancePalette
              appearance={appearance.data}
              onChanged={appearance.reload}
            />
          </div>
        ) : (
          <p className="mt-4 flex items-center gap-1.5 text-[12.5px] text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
            {t("common.loading")}
          </p>
        )}

        {editing && appearance.data ? (
          <div className="mt-4">
            <AppearancePaletteEditor
              appearance={appearance.data}
              onSaved={() => {
                setEditing(false);
                appearance.reload();
              }}
              onCancel={() => setEditing(false)}
            />
          </div>
        ) : null}
      </div>

      <p className="flex items-start gap-1.5 text-[11.5px] leading-relaxed text-faint">
        <Palette className="mt-0.5 size-3.5 shrink-0" strokeWidth={2} />
        {t("settings.appearance.palette.note")}
      </p>
    </div>
  );
}
