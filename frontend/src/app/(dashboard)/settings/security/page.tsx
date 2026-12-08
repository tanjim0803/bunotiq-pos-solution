"use client";

/**
 * The security settings page.
 *
 * **Two different things are on this screen, and both of them are real
 * now.**
 *
 * The password change is real. `POST /api/v1/auth/password/change`
 * exists, it records a security event and an audit row, and the server
 * enforces its own policy. The old page had three password fields that
 * could be typed into and went nowhere — and **no button at all**, so
 * the section titled "Change Password" could not change a password.
 *
 * The policy is now **the server's own answer**.
 * `GET /api/v1/settings/security` reads the same constants the password
 * validator, the rate limiter and the session service enforce with, so
 * the figures below are the rules actually in force — not the guesses
 * the old screen typed in. That screen showed a minimum length of
 * **8**, a session timeout of **30** minutes and **5** login attempts,
 * and asserted three toggles; the numbers were near the truth by
 * accident, which is the most dangerous kind of wrong, because they
 * looked like configuration.
 *
 * **The policy is read-only, deliberately.** There is no `PATCH` for
 * it: the policy is enforced in code, and a setting that does not
 * change the enforcement is a lie about the shop's rules.
 */

import { useState } from "react";
import { KeyRound, Lock, Shield } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ResourceState } from "@/components/ui/resource-state";
import { ActionButton } from "@/components/ui/action-button";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { changePassword } from "@/lib/api/auth";
import { fetchSecurityPolicy } from "@/lib/api/security";
import { PasswordField } from "@/components/settings/password-field";
import { SecurityPolicyView } from "@/components/settings/security-policy";

export default function SecuritySettingsPage() {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const policy = useResource(() => fetchSecurityPolicy(), []);

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [saved, setSaved] = useState(false);

  /**
   * The confirmation is checked **here**, because the server never sees
   * it. The server receives the current and the new password and checks
   * them against its own policy; it cannot check a confirmation it was
   * never sent.
   */
  const mismatch = confirm.length > 0 && next !== confirm;

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (next !== confirm) return;

    const failure = await run(() =>
      changePassword({ current_password: current, new_password: next }),
    );

    if (failure) return;

    setCurrent("");
    setNext("");
    setConfirm("");
    setSaved(true);
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("settings.security.title")}
        description={t("settings.security.subtitle")}
      />

      <form
        onSubmit={submit}
        className="rounded-lg border border-line bg-panel p-5"
      >
        <h2 className="flex items-center gap-2 text-[15.5px] font-medium tracking-tight text-strong">
          <Lock className="size-4" strokeWidth={1.9} aria-hidden="true" />
          {t("settings.security.changePassword.title")}
        </h2>

        <div className="mt-5 grid gap-x-5 gap-y-4 sm:grid-cols-3">
          <PasswordField
            label={t("settings.security.changePassword.current")}
            autoComplete="current-password"
            value={current}
            onChange={setCurrent}
          />
          <PasswordField
            label={t("settings.security.changePassword.new")}
            autoComplete="new-password"
            value={next}
            onChange={setNext}
          />
          <PasswordField
            label={t("settings.security.changePassword.confirm")}
            autoComplete="new-password"
            value={confirm}
            onChange={setConfirm}
          />
        </div>

        {mismatch ? (
          <p role="alert" className="mt-3 text-[12.5px] text-negative">
            {t("settings.security.changePassword.mismatch")}
          </p>
        ) : null}

        {error ? (
          <p role="alert" className="mt-3 text-[12.5px] text-negative">
            {error.message}
          </p>
        ) : null}

        {saved ? (
          <p role="status" className="mt-3 text-[12.5px] text-positive">
            {t("settings.security.changePassword.saved")}
          </p>
        ) : null}

        <div className="mt-5">
          <ActionButton
            variant="primary"
            type="submit"
            disabled={busy || mismatch}
          >
            {t("settings.security.changePassword.submit")}
          </ActionButton>
        </div>
      </form>

      {/*
        The policy is **read**, and it is the server's answer. An error
        here is shown as an error — a screen that rendered nothing when
        the request failed would read as "the shop has no policy", which
        is a claim about the world rather than about the connection.
      */}
      <ResourceState
        loading={policy.loading}
        error={policy.error}
        onRetry={policy.reload}
      >
        {policy.data ? <SecurityPolicyView policy={policy.data} /> : null}
      </ResourceState>

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="flex items-center gap-2 text-[15.5px] font-medium tracking-tight text-strong">
          <Shield className="size-4" strokeWidth={1.9} aria-hidden="true" />
          {t("settings.security.twoFactor.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.security.twoFactor.detail")}
        </p>
      </div>

      <div className="rounded-lg border border-line bg-panel p-5">
        <h2 className="flex items-center gap-2 text-[15.5px] font-medium tracking-tight text-strong">
          <KeyRound className="size-4" strokeWidth={1.9} aria-hidden="true" />
          {t("settings.security.twoFactor.enrol.title")}
        </h2>

        <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.security.twoFactor.enrol.detail")}
        </p>
      </div>
    </div>
  );
}
