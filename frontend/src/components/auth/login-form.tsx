"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Lock, Mail, ShieldCheck } from "lucide-react";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";
import { login } from "@/lib/api/auth";
import { ApiError } from "@/lib/offline/api";

type FieldErrors = {
  email?: string;
  password?: string;
  totpCode?: string;
};

/**
 * The sign-in failure, in the words the staff guide uses.
 *
 * The server's own message is used wherever it has one — it is written
 * for the person at the counter, and a wrong password and an unknown
 * identifier produce the **same** answer on purpose. This mapping only
 * adds wording for the codes that need context the server does not
 * have.
 */
function explain(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "The sign-in could not be completed. Check the terminal's network and try again.";
  }

  switch (error.code) {
    case "auth.invalid_credentials":
      return "That email address and password do not match an account.";
    case "auth.rate_limited":
      return "Too many attempts. Wait 15 minutes, then try again. If it keeps happening, tell your manager.";
    case "auth.account_inactive":
    case "auth.account_disabled":
      return "This account is not active. Tell your manager.";
    case "auth.two_factor_required":
      return "This account has two-factor authentication. Enter the code from your authenticator.";
    case "auth.two_factor_invalid":
      return "That code is not right. Check your authenticator and try again.";
    case "network.unreachable":
      return "The server could not be reached. Check the terminal's network.";
    default:
      return error.message;
  }
}

export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  /**
   * Whether the server has asked for a two-factor code.
   *
   * The server refuses the first attempt on a 2FA account with
   * `auth.two_factor_required`, and the code is asked for **here** —
   * not on a separate page — so the operator types the code once and
   * the form keeps the identifier and the password they already gave.
   */
  const [needsTwoFactor, setNeedsTwoFactor] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (submitting) return;

    const errors: FieldErrors = {};

    if (!email.trim()) {
      errors.email = "Email address is required.";
    } else if (!isValidEmail(email)) {
      errors.email = "Enter a valid email address.";
    }

    if (!password) {
      errors.password = "Password is required.";
    }

    if (needsTwoFactor && !totpCode.trim()) {
      errors.totpCode = "Enter the 6-digit code from your authenticator.";
    }

    setFieldErrors(errors);

    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    setFormError(null);

    try {
      const result = await login({
        identifier: email.trim(),
        password,
        totp_code: needsTwoFactor ? totpCode.trim() : null,
      });

      // The owner — and any staff member — is sent to change their
      // password when the account says it must be changed. Going to the
      // workspace first would leave them working on a password they
      // were told to replace.
      if (result.must_change_password) {
        router.push("/profile?changePassword=1");
        return;
      }

      router.push("/");
    } catch (error) {
      // The account has two-factor authentication: ask for the code
      // rather than refusing them. The identifier and the password are
      // kept, so the second attempt is one field, not the whole form.
      if (
        error instanceof ApiError &&
        error.code === "auth.two_factor_required"
      ) {
        setNeedsTwoFactor(true);
        setFormError(null);
        return;
      }

      // A failed sign-in leaves the form exactly as it was, with the
      // reason above it. The password field is **not** cleared: a
      // mistyped password that has to be retyped in full is the sort of
      // thing that produces the sixth failed attempt and a lockout.
      setFormError(explain(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {formError ? (
          <p
            role="alert"
            className="rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative"
          >
            {formError}
          </p>
        ) : null}

        <AuthField
          id="login-email"
          label="Email address"
          icon={Mail}
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value);
            if (fieldErrors.email) {
              setFieldErrors((current) => ({ ...current, email: undefined }));
            }
          }}
          placeholder="you@pharmacy.com"
          autoComplete="email"
          inputMode="email"
          maxLength={254}
          required
          error={fieldErrors.email}
        />

        <AuthField
          id="login-password"
          label="Password"
          icon={Lock}
          type="password"
          value={password}
          onChange={(value) => {
            setPassword(value);
            if (fieldErrors.password) {
              setFieldErrors((current) => ({
                ...current,
                password: undefined,
              }));
            }
          }}
          placeholder="Enter your password"
          autoComplete="current-password"
          maxLength={128}
          required
          error={fieldErrors.password}
        />

        <div className="flex items-center justify-end pt-0.5">
          <Link
            href="/forgot-password"
            className="text-[12.5px] font-medium text-body underline-offset-2 transition-colors hover:text-brand-strong hover:underline"
          >
            Forgot password?
          </Link>
        </div>

        {needsTwoFactor ? (
          <AuthField
            id="login-totp"
            label="Authenticator code"
            icon={ShieldCheck}
            type="text"
            value={totpCode}
            onChange={(value) => {
              setTotpCode(value.replace(/\D/g, ""));
              if (fieldErrors.totpCode) {
                setFieldErrors((current) => ({
                  ...current,
                  totpCode: undefined,
                }));
              }
            }}
            placeholder="6-digit code"
            autoComplete="one-time-code"
            inputMode="numeric"
            maxLength={6}
            required
            error={fieldErrors.totpCode}
          />
        ) : null}

        <AuthSubmitButton
          type="submit"
          loading={submitting}
          icon={<ArrowRight className="size-4" strokeWidth={2.2} />}
          className="mt-1"
        >
          Sign in
        </AuthSubmitButton>
      </form>

      <div className="mt-8 border-t border-line pt-5">
        <p className="text-[12.5px] text-muted-foreground">
          {"Can't sign in? "}
          <Link
            href="/forgot-password"
            className="font-medium text-body underline-offset-2 transition-colors hover:text-brand-strong hover:underline"
          >
            Reset your password
          </Link>
          {" — or ask your manager. Accounts are created by the shop, not by you."}
        </p>
      </div>
    </>
  );
}
