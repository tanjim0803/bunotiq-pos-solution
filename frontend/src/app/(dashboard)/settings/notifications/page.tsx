"use client";

/**
 * The notification settings page.
 *
 * **The preferences are the server's.** They live in the
 * `staff_members.notification_preferences` **JSONB column**, and
 * `GET`/`PATCH /api/v1/notifications/preferences` (§11.4) reads and
 * writes it. The endpoint takes **no member id**: the row written is
 * the one the session belongs to, always. So this page cannot write
 * somebody else's preferences, and does not try.
 *
 * **The closed set is the server's.** The answer carries every key the
 * server knows about — `low_stock`, `expiry`, `sale`, `purchase`,
 * `system` — whatever the column happens to hold, so the toggles always
 * have a value to show. A member who has never opened this screen sees
 * the same shape as one who has turned everything off, and a member who
 * has turned an alert **off** sees it off.
 *
 * **Absent means on.** A key the column does not hold is an alert the
 * member has never been asked about, and the server treats that as
 * *wanting it*. The screen reads the server's answer rather than
 * assuming a default, so the two can never disagree.
 *
 * **An unknown key is refused by the server** with `422
 * validation.failed`. A setting that is stored and never read is a
 * setting that silently does nothing, so this page never sends one.
 *
 * **The old page held five invented preferences** in local state, each
 * with an email toggle and a push toggle, and **no save button**. A
 * toggle that flips and then vanishes on refresh is worse than no
 * toggle: it tells the operator their choice was taken.
 */

import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { ToggleSwitch } from "@/components/ui/toggle-switch";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  getNotificationPreferences,
  updateNotificationPreferences,
  NOTIFICATION_TYPES,
  type NotificationPreferences,
} from "@/lib/api/notifications";

export default function NotificationSettingsPage() {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const stored = useResource(
    () => getNotificationPreferences(),
    [],
  );

  /**
   * The toggles' own state — **only the keys that were changed**.
   *
   * **The server's answer is the source of truth, and it is read as
   * one.** A key that is not in `changes` shows what the server holds;
   * a key that is in it shows the operator's pending choice. So there is
   * nothing to copy out of the server's answer and nothing to copy back
   * into it — the draft is *the difference*, not a second copy of the
   * settings. That also means a reload cannot leave a stale copy
   * behind: the difference is recomputed from the server's answer every
   * render.
   */
  const [changes, setChanges] = useState<NotificationPreferences>({});

  /** What the server holds. */
  const saved = stored.data?.preferences ?? {};

  /**
   * Whether a key is on, as the screen shows it.
   *
   * **Absent means on.** The server treats a key the column does not
   * hold as *wanting the alert*, so the screen does the same — a
   * member who has never opened this screen sees every alert on, which
   * is what they will actually receive.
   */
  function isOn(type: string): boolean {
    if (type in changes) return changes[type];
    return saved[type] ?? true;
  }

  /** Whether the draft differs from what the server holds. */
  const dirty = Object.keys(changes).length > 0;

  /**
   * Save the toggles.
   *
   * **Only the changed keys are sent.** The server treats the body as a
   * merge, so a client that sent the whole set would be saying the same
   * thing about the keys it did not touch — and a key that vanished
   * would keep its stored value either way. Sending the changed keys is
   * the honest form of the request.
   */
  async function save() {
    const failure = await run(() => updateNotificationPreferences(changes));
    if (failure) return;
    setChanges({});
    stored.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.notifications.title")}
        description={t("settings.notifications.subtitle")}
      />

      <div className="rounded-lg border border-line bg-panel p-5">
        <ResourceState
          loading={stored.loading}
          error={stored.error}
          onRetry={stored.reload}
        >
          <div className="divide-y divide-line-soft">
            {NOTIFICATION_TYPES.map((type) => (
              <div
                key={type}
                className="flex items-start justify-between gap-4 py-4 first:pt-0 last:pb-0"
              >
                <div className="min-w-0">
                  <p className="text-[13.5px] font-semibold text-strong">
                    {t(`notifications.type.${type}`)}
                  </p>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted-foreground">
                    {t(`notifications.type.${type}.detail`)}
                  </p>
                </div>
                <ToggleSwitch
                  className="mt-0.5"
                  label={t(`notifications.type.${type}`)}
                  checked={isOn(type)}
                  onChange={(checked) =>
                    setChanges((current) => ({
                      ...current,
                      [type]: checked,
                    }))
                  }
                />
              </div>
            ))}
          </div>

          {error ? (
            <p className="mt-4 text-[12.5px] text-negative" role="alert">
              {error.message}
            </p>
          ) : null}

          <div className="mt-5 flex items-center justify-end gap-3 border-t border-line-soft pt-4">
            <ActionButton
              variant="outline"
              size="sm"
              disabled={busy || !dirty}
              onClick={() => setChanges({})}
            >
              {t("common.reset")}
            </ActionButton>
            <ActionButton
              variant="primary"
              size="sm"
              disabled={busy || !dirty}
              onClick={() => void save()}
            >
              {t("common.save")}
            </ActionButton>
          </div>
        </ResourceState>
      </div>

      <p className="text-[11.5px] leading-relaxed text-faint">
        {t("settings.notifications.onlyYours.detail")}
      </p>
    </div>
  );
}
