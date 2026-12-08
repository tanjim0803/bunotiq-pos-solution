"use client";

/**
 * The shop's colour palette.
 *
 * **The palette is an override, not the palette.** The design system's
 * colours are compiled into `globals.css` and stay there — the build
 * must not depend on a database to be legible. What the server holds
 * is what the shop has **changed**, and this component applies it as a
 * CSS-variable override **on top of** the compiled palette.
 *
 * **An empty map is a valid answer** and means the shop uses the
 * application's own colours, which is where every shop starts. The
 * screen says so rather than showing an empty list as if something
 * were missing.
 *
 * **The override is applied to the document, not to a subtree.** A
 * custom property set on a wrapper would leave the sidebar, the modal
 * and the top bar — which live outside the wrapper — on the old
 * colours, and the screen would be half old and half new. Setting it
 * on `:root` moves everything at once.
 */

import { useEffect, useMemo, useState } from "react";
import { Check, Loader2, Palette, TriangleAlert } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { useMessages } from "@/components/offline/message-provider";
import { saveAppearance } from "@/lib/api/settings";
import type { Appearance } from "@/lib/api/settings";

/**
 * The tokens the screen offers.
 *
 * **A short, chosen list, not all forty-three.** The server accepts
 * every colour token the design system defines, but a screen offering
 * all of them is a wall of colour pickers. These are the ones a shop
 * actually paints itself with: the brand, the surfaces, the text and
 * the signal colours.
 */
export const PALETTE_TOKENS = [
  "--brand",
  "--brand-strong",
  "--signal",
  "--background",
  "--panel",
  "--panel-raised",
  "--line",
  "--text-strong",
  "--text-body",
  "--positive",
  "--negative",
  "--warning",
  "--info",
] as const;

export type PaletteToken = (typeof PALETTE_TOKENS)[number];

/**
 * Apply an override to the document.
 *
 * **Every token in the override is set, and nothing else is touched.**
 * A token that is not in the map keeps the compiled value, so an
 * override of one colour does not reset the rest.
 */
export function applyPalette(palette: Record<string, string>): void {
  const root = document.documentElement;

  for (const [token, colour] of Object.entries(palette)) {
    root.style.setProperty(token, colour);
  }
}

/**
 * The compiled palette, read from the document.
 *
 * **The compiled value is the starting point**, so the editor shows
 * the colour that is actually in effect rather than a guess — and so
 * an operator who changes nothing and saves is not silently writing an
 * override of every token.
 */
function compiledValue(token: string): string {
  if (typeof window === "undefined") return "";

  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(token)
    .trim();

  return value;
}

export function AppearancePalette({
  appearance,
  onChanged,
}: {
  appearance: Appearance;
  /** Re-read the appearance after a change. */
  onChanged: () => void;
}) {
  const { t } = useMessages();
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * The tokens the shop has overridden, and their values.
   *
   * The **server's** answer is the truth. The editor is a view over
   * it: the shop's own colours, and nothing else.
   */
  const overrides = useMemo(
    () => Object.entries(appearance.palette).sort(([a], [b]) => a.localeCompare(b)),
    [appearance.palette],
  );

  /**
   * The override in effect, applied to the document.
   *
   * The effect runs when the server's answer changes, so a palette the
   * shop has just saved is on screen without a reload. It is **not**
   * run on mount with an empty map: the compiled palette is already
   * in effect, and setting nothing is exactly right.
   */
  useEffect(() => {
    applyPalette(appearance.palette);
  }, [appearance.palette]);

  async function clearOverride() {
    setSaving(true);
    setError(null);
    setSaved(false);

    try {
      // **An empty map is how an override is taken off entirely.**
      // The whole map is replaced, not merged, so an empty map leaves
      // the shop on the application's own colours.
      await saveAppearance({});
      onChanged();
      setSaved(true);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.appearance.palette.errors.save"),
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {error ? (
        <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
          <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            {error}
          </p>
        </div>
      ) : null}

      {overrides.length === 0 ? (
        <p className="text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.appearance.palette.empty")}
        </p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {overrides.map(([token, hex]) => (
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
      )}

      {saved ? (
        <p className="flex items-center gap-1.5 text-[12px] font-medium text-positive">
          <Check className="size-3.5 shrink-0" strokeWidth={2.4} />
          {t("settings.appearance.palette.saved")}
        </p>
      ) : null}

      {overrides.length > 0 ? (
        <ActionButton
          variant="outline"
          size="sm"
          onClick={clearOverride}
          disabled={saving}
        >
          {saving ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : (
            <Palette className="size-3.5" strokeWidth={2.2} />
          )}
          {t("settings.appearance.palette.action.reset")}
        </ActionButton>
      ) : null}
    </div>
  );
}

/**
 * The editor — the shop's own colours.
 *
 * **The colour that is offered is the one in effect.** The picker
 * starts from the compiled palette for a token the shop has not
 * overridden, and from the shop's own value for a token it has — so
 * the operator is editing what they see, not a blank field.
 */
export function AppearancePaletteEditor({
  appearance,
  onSaved,
  onCancel,
}: {
  appearance: Appearance;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const { t } = useMessages();

  /**
   * The editor's own copy of the override.
   *
   * It starts as **the server's answer**, so a token the shop has
   * overridden shows the shop's colour and a token it has not shows
   * the compiled one — and a token the operator does not touch is not
   * written at all, so an override of one colour does not become an
   * override of all twelve.
   */
  const [values, setValues] = useState<Record<string, string>>(() => {
    const initial: Record<string, string> = {};
    for (const token of PALETTE_TOKENS) {
      initial[token] = appearance.palette[token] ?? "";
    }
    return initial;
  });

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setSaving(true);
    setError(null);

    try {
      /**
       * **Only the tokens the operator actually set are sent.**
       *
       * A token left at the compiled value is *not* an override, and
       * sending it would pin the shop to today's compiled colour —
       * which is the one thing an override must not do.
       */
      const payload: Record<string, string> = {};

      for (const token of PALETTE_TOKENS) {
        const value = values[token]?.trim() ?? "";
        if (!value) continue;
        if (value === appearance.palette[token]) continue;
        payload[token] = value;
      }

      await saveAppearance(payload);
      onSaved();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.appearance.palette.errors.save"),
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="rounded-lg border border-line bg-panel p-4">
      <h3 className="text-[13px] font-semibold text-strong">
        {t("settings.appearance.palette.editor.title")}
      </h3>

      <div className="mt-3 grid gap-x-5 gap-y-4 sm:grid-cols-2">
        {PALETTE_TOKENS.map((token) => (
          <PaletteField
            key={token}
            token={token}
            value={values[token] ?? ""}
            onChange={(next) =>
              setValues((current) => ({ ...current, [token]: next }))
            }
          />
        ))}
      </div>

      {error ? (
        <p className="mt-3 flex items-center gap-1.5 text-[12px] font-medium text-negative">
          <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
          {error}
        </p>
      ) : null}

      <div className="mt-4 flex items-center justify-end gap-2.5">
        <ActionButton variant="outline" size="sm" onClick={onCancel}>
          {t("settings.appearance.palette.editor.cancel")}
        </ActionButton>

        <ActionButton variant="primary" size="sm" onClick={submit} disabled={saving}>
          {saving ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : null}
          {t("settings.appearance.palette.editor.save")}
        </ActionButton>
      </div>
    </div>
  );
}

function PaletteField({
  token,
  value,
  onChange,
}: {
  token: PaletteToken;
  value: string;
  onChange: (next: string) => void;
}) {
  const { t } = useMessages();

  /**
   * The compiled colour for this token.
   *
   * It is read **after** the override has been applied, so the swatch
   * beside the field shows the colour that is on screen now.
   */
  const swatch = value || compiledValue(token);

  return (
    <div className="min-w-0">
      <label
        htmlFor={`palette-${token}`}
        className="mb-2 block text-[12.5px] font-medium text-body"
      >
        <span className="font-mono">{token}</span>
      </label>

      <div className="flex items-center gap-2">
        <span
          aria-hidden="true"
          className="size-9 shrink-0 rounded-md border border-line ring-1 ring-inset ring-black/10"
          style={{ backgroundColor: swatch }}
        />

        <input
          id={`palette-${token}`}
          type="color"
          value={normaliseHex(value || compiledValue(token))}
          onChange={(event) => onChange(event.target.value)}
          className="h-11 w-14 shrink-0 cursor-pointer rounded-md border border-line bg-surface-input p-1"
          aria-label={t("settings.appearance.palette.editor.pick", { token })}
        />

        <input
          type="text"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={compiledValue(token) || "#000000"}
          aria-label={t("settings.appearance.palette.editor.hex", { token })}
          className="h-11 w-full min-w-0 rounded-md border border-line bg-surface-input px-3.5 font-mono text-[12.5px] text-foreground placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
        />
      </div>
    </div>
  );
}

/**
 * A colour the `<input type="color">` can hold.
 *
 * The browser's colour input only accepts `#rrggbb`, so a `#rgb` value
 * is expanded to its full form. A value that is not a colour at all
 * falls back to black — the picker must always have something it can
 * show, and the **text field beside it** carries the value the
 * operator typed, so nothing is lost.
 */
function normaliseHex(value: string): string {
  const trimmed = value.trim();

  if (/^#[0-9a-fA-F]{6}$/.test(trimmed)) return trimmed;
  if (/^#[0-9a-fA-F]{3}$/.test(trimmed)) {
    return `#${trimmed[1]}${trimmed[1]}${trimmed[2]}${trimmed[2]}${trimmed[3]}${trimmed[3]}`;
  }

  return "#000000";
}
