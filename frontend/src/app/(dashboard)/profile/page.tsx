"use client";

/**
 * Your own profile.
 *
 * **This screen is about the person reading it.** It reads
 * `GET /staff/me` — the caller's own profile, with their roles and the
 * permissions the server resolved on the request — so it shows what
 * the server believes about you, not a name typed into the markup.
 *
 * The old page said "Sarah Mitchell", `+1-555-2001` and "Pharmacy
 * Owner" to whoever opened it, and its "Save changes" button showed a
 * tick for two seconds and changed nothing at all. The password form
 * had no handler at all. Every one of those is now the server's.
 *
 * **What a member may change about themselves is narrow on purpose.**
 * The server edits `full_name`, `phone`, `language` and
 * `notification_preferences` — and nothing else. Roles and permissions
 * are the administrator's to grant, so they are shown here and cannot
 * be edited here.
 *
 * **Changing the password revokes every other session.** The screen
 * says so before the member presses the button, because the effect is
 * surprising if it is not announced.
 */

import { useState, type FormEvent } from "react";
import {
  Check,
  Eye,
  EyeOff,
  KeyRound,
  Save,
  ShieldCheck,
} from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { StatusBadge } from "@/components/inventory/status-badge";
import { SectionCard } from "@/components/dashboard/section-card";
import { Avatar } from "@/components/ui/avatar";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { changePassword } from "@/lib/api/auth";
import {
  getOwnProfile,
  updateOwnProfile,
  type StaffProfile,
} from "@/lib/api/staff";
import { formatDateTime } from "@/lib/format";
import { LOCALES, isLocale, type Locale } from "@/lib/i18n";

const inputClassName =
  "h-11 w-full rounded-md border border-line bg-surface-input px-3.5 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none";

const labelClassName = "block text-[12.5px] font-medium text-body";

/** The role the member holds, as a piece of text. */
function roleNames(profile: StaffProfile): string {
  if (profile.roles.length === 0) return "—";
  return profile.roles.map((role) => role.role_name).join(", ");
}

export default function ProfilePage() {
  const { t, locale, setLocale } = useMessages();

  const profile = useResource<StaffProfile>(() => getOwnProfile(), []);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("profile.title")}
        description={t("profile.subtitle")}
      />

      <ResourceState
        loading={profile.loading}
        error={profile.error}
        empty={profile.data === null}
        emptyMessage={t("profile.empty")}
        onRetry={profile.reload}
      >
        {profile.data ? (
          <ProfileBody
            profile={profile.data}
            locale={locale}
            onLocaleChange={setLocale}
            onSaved={profile.reload}
          />
        ) : null}
      </ResourceState>
    </div>
  );
}

type ProfileBodyProps = {
  profile: StaffProfile;
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
  onSaved: () => void;
};

function ProfileBody({
  profile,
  locale,
  onLocaleChange,
  onSaved,
}: ProfileBodyProps) {
  const { t } = useMessages();

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[330px_minmax(0,1fr)]">
      <SectionCard className="flex flex-col p-6">
        <div className="flex flex-col items-center text-center">
          <Avatar name={profile.full_name} className="size-24 text-[24px]" />

          <h2 className="mt-4 text-[17px] font-semibold tracking-tight text-strong">
            {profile.full_name}
          </h2>
          <p className="mt-0.5 text-[12.5px] text-muted-foreground">
            {roleNames(profile)}
          </p>
          <p className="mt-1 font-mono text-[11px] text-faint">
            {profile.staff_code}
          </p>
        </div>

        <div className="mt-6 space-y-3 border-t border-line pt-5">
          <MetaRow label={t("common.status")}>
            <StatusBadge
              tone={
                profile.status === "active"
                  ? "positive"
                  : profile.status === "inactive"
                    ? "warning"
                    : "negative"
              }
            >
              {t(`staff.status.${profile.status}`)}
            </StatusBadge>
          </MetaRow>

          <MetaRow label={t("profile.lastActive")}>
            {profile.last_login_at
              ? formatDateTime(profile.last_login_at, locale)
              : "—"}
          </MetaRow>

          <MetaRow label={t("profile.permissions")}>
            {profile.permissions.length}
          </MetaRow>
        </div>
      </SectionCard>

      <div className="space-y-5">
        <PersonalInformation
          profile={profile}
          onLocaleChange={onLocaleChange}
          onSaved={onSaved}
        />
        <ChangePassword />
      </div>
    </div>
  );
}

/** The personal-information form. */
function PersonalInformation({
  profile,
  onLocaleChange,
  onSaved,
}: Omit<ProfileBodyProps, "locale">) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const [fullName, setFullName] = useState(profile.full_name);
  const [phone, setPhone] = useState(profile.phone ?? "");
  const [language, setLanguage] = useState<Locale>(
    isLocale(profile.language) ? profile.language : "en",
  );
  const [saved, setSaved] = useState(false);

  /**
   * The language is the one thing that must not be left to the server's
   * record alone.
   *
   * The member's own language lives in the local store, so the screen
   * renders in it **offline** with no server round-trip. Picking a
   * language therefore changes the screen at once *and* tells the
   * server, so the next sign-in opens in the same language.
   */
  function changeLanguage(next: Locale) {
    setLanguage(next);
    onLocaleChange(next);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const failure = await run(() =>
      updateOwnProfile({
        full_name: fullName.trim(),
        phone: phone.trim() || null,
        language,
      }),
    );

    if (failure) return;

    setSaved(true);
    onSaved();
  }

  return (
    <SectionCard className="p-5">
      <h2 className="text-[15.5px] font-medium tracking-tight text-strong">
        {t("profile.personal.title")}
      </h2>

      <form onSubmit={save}>
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="min-w-0">
            <span className={labelClassName}>{t("common.name")}</span>
            <input
              type="text"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              required
              maxLength={200}
              className={`mt-2 ${inputClassName}`}
            />
          </label>

          <label className="min-w-0">
            <span className={labelClassName}>{t("common.email")}</span>
            <input
              type="email"
              value={profile.email}
              readOnly
              className={`mt-2 ${inputClassName} text-subtle`}
            />
          </label>

          <label className="min-w-0">
            <span className={labelClassName}>{t("common.phone")}</span>
            <input
              type="tel"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              maxLength={32}
              className={`mt-2 ${inputClassName}`}
            />
          </label>

          <label className="min-w-0">
            <span className={labelClassName}>{t("profile.language")}</span>
            <select
              value={language}
              onChange={(event) => changeLanguage(event.target.value as Locale)}
              className={`mt-2 ${inputClassName}`}
            >
              {LOCALES.map((item) => (
                <option key={item} value={item}>
                  {item === "en" ? t("profile.language.en") : t("profile.language.bn")}
                </option>
              ))}
            </select>
          </label>
        </div>

        {error ? (
          <p className="mt-4 text-[12px] text-negative" role="alert">
            {error.message}
          </p>
        ) : null}

        <div className="mt-5 flex justify-end">
          <ActionButton variant="primary" type="submit" disabled={busy}>
            {saved ? (
              <Check className="size-4" strokeWidth={2.2} />
            ) : (
              <Save className="size-4" strokeWidth={1.9} />
            )}
            {saved ? t("common.saved") : t("profile.save")}
          </ActionButton>
        </div>
      </form>
    </SectionCard>
  );
}

/** The change-password form. */
function ChangePassword() {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [visible, setVisible] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  /**
   * The confirmation is checked **here**, before the request.
   *
   * The server cannot check it — it never sees the confirmation — so
   * this is the one thing the client is allowed to check. A mismatch is
   * a typo, and a typo is not worth a round-trip.
   */
  const mismatch = confirm.length > 0 && next !== confirm;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (next !== confirm) return;

    const failure = await run(() =>
      changePassword({
        current_password: current,
        new_password: next,
      }),
    );

    if (failure) return;

    setCurrent("");
    setNext("");
    setConfirm("");
    setSaved(true);
  }

  const fields = [
    {
      id: "current-password",
      label: t("profile.password.current"),
      autoComplete: "current-password",
    },
    {
      id: "new-password",
      label: t("profile.password.new"),
      autoComplete: "new-password",
    },
    {
      id: "confirm-password",
      label: t("profile.password.confirm"),
      autoComplete: "new-password",
    },
  ];

  const values: Record<string, string> = {
    "current-password": current,
    "new-password": next,
    "confirm-password": confirm,
  };

  const setters: Record<string, (value: string) => void> = {
    "current-password": setCurrent,
    "new-password": setNext,
    "confirm-password": setConfirm,
  };

  return (
    <SectionCard className="p-5">
      <div className="flex items-center gap-2">
        <span className="grid size-7 place-items-center rounded-md bg-brand/10 text-brand-strong ring-1 ring-brand/15 ring-inset">
          <KeyRound className="size-[15px]" strokeWidth={1.9} />
        </span>
        <h2 className="text-[15.5px] font-medium tracking-tight text-strong">
          {t("profile.password.title")}
        </h2>
      </div>

      <p className="mt-2 flex items-start gap-2 text-[12.5px] leading-relaxed text-muted-foreground">
        <ShieldCheck
          className="mt-0.5 size-4 shrink-0 text-subtle"
          strokeWidth={1.9}
          aria-hidden="true"
        />
        {t("profile.password.revokesSessions")}
      </p>

      <form onSubmit={save} className="mt-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {fields.map((field) => {
            const isVisible = visible === field.id;

            return (
              <label key={field.id} className="min-w-0">
                <span className={labelClassName}>{field.label}</span>
                <span className="relative mt-2 block">
                  <input
                    type={isVisible ? "text" : "password"}
                    name={field.id}
                    value={values[field.id]}
                    onChange={(event) =>
                      setters[field.id]?.(event.target.value)
                    }
                    autoComplete={field.autoComplete}
                    required
                    maxLength={128}
                    className={`${inputClassName} pr-10`}
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setVisible((current) =>
                        current === field.id ? null : field.id
                      )
                    }
                    aria-label={`${isVisible ? t("profile.password.hide") : t("profile.password.show")} ${field.label.toLowerCase()}`}
                    aria-pressed={isVisible}
                    className="absolute top-1/2 right-2 grid size-8 -translate-y-1/2 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                  >
                    {isVisible ? (
                      <EyeOff className="size-[15px]" strokeWidth={1.9} />
                    ) : (
                      <Eye className="size-[15px]" strokeWidth={1.9} />
                    )}
                  </button>
                </span>
              </label>
            );
          })}
        </div>

        {mismatch ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {t("profile.password.mismatch")}
          </p>
        ) : null}

        {error ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {error.message}
          </p>
        ) : null}

        <div className="mt-5 flex justify-end">
          <ActionButton
            variant="primary"
            type="submit"
            disabled={busy || mismatch}
          >
            {saved ? (
              <Check className="size-4" strokeWidth={2.2} />
            ) : (
              <KeyRound className="size-4" strokeWidth={1.9} />
            )}
            {saved ? t("common.saved") : t("profile.password.submit")}
          </ActionButton>
        </div>
      </form>
    </SectionCard>
  );
}

/** A label and a value, side by side. */
function MetaRow({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[12.5px] text-subtle">{label}</span>
      <span className="text-[12.5px] font-medium text-body">{children}</span>
    </div>
  );
}
