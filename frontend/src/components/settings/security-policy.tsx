"use client";

/**
 * The security policy the server enforces.
 *
 * **Every figure here is the server's.** The endpoint reads the same
 * constants the password validator, the rate limiter and the session
 * service enforce with, so this screen cannot describe a policy the
 * server does not apply.
 *
 * **There is nothing to switch.** This is a **report**, not a setting,
 * and that is the whole point of it. The old screen typed in a minimum
 * length of **8**, a session timeout of **30** minutes and **5** login
 * attempts, and asserted three toggles — but the policy is enforced in
 * the server's code and configuration, so those numbers were guesses
 * that happened to be near the truth. A guess that looks like
 * configuration is the most dangerous kind of wrong, because a
 * pharmacist reading them would believe they were the rules in force.
 *
 * A `PATCH` is **not** built, deliberately: a setting that does not
 * change the enforcement is a lie about the shop's rules.
 */

import { Shield } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import { useMessages } from "@/components/offline/message-provider";
import type { SecurityPolicy } from "@/lib/api/security";

export function SecurityPolicyView({ policy }: { policy: SecurityPolicy }) {
  const { t } = useMessages();

  return (
    <SettingsSection
      title={t("settings.security.policy.title")}
      description={t("settings.security.policy.detail")}
      icon={Shield}
    >
      <dl className="divide-y divide-line-soft">
        <Rule
          title={t("settings.security.policy.minLength")}
          value={`${policy.password_min_length}`}
        />
        <Rule
          title={t("settings.security.policy.requireUppercase")}
          value={
            policy.password_require_uppercase
              ? t("settings.security.policy.required")
              : t("settings.security.policy.notRequired")
          }
        />
        <Rule
          title={t("settings.security.policy.requireDigit")}
          value={
            policy.password_require_digit
              ? t("settings.security.policy.required")
              : t("settings.security.policy.notRequired")
          }
        />
        <Rule
          title={t("settings.security.policy.requireSpecial")}
          value={
            policy.password_require_special
              ? t("settings.security.policy.required")
              : t("settings.security.policy.notRequired")
          }
        />
        <Rule
          title={t("settings.security.policy.resetTtl")}
          value={t("settings.security.policy.minutes", {
            minutes: policy.password_reset_ttl_minutes,
          })}
        />
        <Rule
          title={t("settings.security.policy.maxLoginAttempts")}
          value={`${policy.login_max_attempts}`}
        />
        <Rule
          title={t("settings.security.policy.lockoutMinutes")}
          value={t("settings.security.policy.minutes", {
            minutes: policy.login_lockout_minutes,
          })}
        />
        <Rule
          title={t("settings.security.policy.sessionIdleTimeout")}
          value={t("settings.security.policy.minutes", {
            minutes: policy.session_idle_timeout_minutes,
          })}
        />
        <Rule
          title={t("settings.security.policy.sessionAbsoluteTimeout")}
          value={t("settings.security.policy.minutes", {
            minutes: policy.session_absolute_timeout_minutes,
          })}
        />
      </dl>

      <p className="mt-4 text-[11.5px] leading-relaxed text-faint">
        {t("settings.security.policy.readOnlyNote")}
      </p>
    </SettingsSection>
  );
}

function Rule({ title, value }: { title: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <dt className="min-w-0 text-[13px] text-body">{title}</dt>
      <dd className="shrink-0 text-[13px] font-medium text-strong">{value}</dd>
    </div>
  );
}
