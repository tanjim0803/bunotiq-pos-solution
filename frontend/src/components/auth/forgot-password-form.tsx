"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, KeyRound, Mail } from "lucide-react";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";
import { requestPasswordReset, resetPassword } from "@/lib/api/auth";
import { ApiError } from "@/lib/offline/api";

/**
 * The password reset.
 *
 * **There is no email in this system.** A pharmacy's shop computer is
 * on the shop's own LAN, and there is no SMTP server to talk to, so a
 * "reset link sent to your email" screen would be a screen that lies.
 *
 * The token is minted by the **manager**, on the shop computer, with
 * `python -m app.cli issue-reset-token`. The staff member is given the
 * token and types it here. That is what the runbook says, and this
 * screen is what the runbook describes.
 *
 * The request for a token still goes to the server — the server records
 * the attempt and answers identically whether or not the account exists,
 * so the screen cannot be used to find out who has an account.
 */
export function ForgotPasswordForm() {
  const router = useRouter();

  const [step, setStep] = useState<"identify" | "token">("identify");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function requestToken(
    event: React.FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    if (submitting) return;

    const nextError = !email.trim()
      ? "Email address is required."
      : !isValidEmail(email)
        ? "Enter a valid email address."
        : "";
    setError(nextError);
    if (nextError) return;

    setSubmitting(true);
    try {
      await requestPasswordReset(email.trim());
      // The answer is the same whether or not the account exists, so
      // the screen moves on without saying which it was.
      setStep("token");
      setError("");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "The request could not be completed. Check the terminal's network.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function spendToken(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    if (!token.trim()) {
      setError("The reset token is required.");
      return;
    }
    if (!newPassword) {
      setError("A new password is required.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("The two passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await resetPassword({
        token: token.trim(),
        new_password: newPassword,
      });
      router.push("/login?reset=1");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "The password could not be reset. The token may have expired.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (step === "token") {
    return (
      <>
        <form onSubmit={spendToken} noValidate className="space-y-4">
          {error ? (
            <p
              role="alert"
              className="rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative"
            >
              {error}
            </p>
          ) : null}

          <p className="text-[12.5px] leading-relaxed text-muted-foreground">
            Ask your manager for a reset token. They can mint one on the shop
            computer. The token expires in 30 minutes and can be used once.
          </p>

          <AuthField
            id="reset-token"
            label="Reset token"
            icon={KeyRound}
            type="text"
            value={token}
            onChange={(value) => {
              setToken(value);
              if (error) setError("");
            }}
            placeholder="Paste the token your manager gave you"
            autoComplete="one-time-code"
            maxLength={256}
            required
          />

          <AuthField
            id="reset-password"
            label="New password"
            icon={KeyRound}
            type="password"
            value={newPassword}
            onChange={(value) => {
              setNewPassword(value);
              if (error) setError("");
            }}
            placeholder="Choose a new password"
            autoComplete="new-password"
            maxLength={128}
            required
          />

          <AuthField
            id="reset-confirm"
            label="Confirm new password"
            icon={KeyRound}
            type="password"
            value={confirmPassword}
            onChange={(value) => {
              setConfirmPassword(value);
              if (error) setError("");
            }}
            placeholder="Type it again"
            autoComplete="new-password"
            maxLength={128}
            required
          />

          <AuthSubmitButton type="submit" loading={submitting} className="mt-2">
            Set the new password
          </AuthSubmitButton>
        </form>

        <div className="mt-10 text-center">
          <Link
            href="/login"
            className="inline-flex items-center gap-2 text-[12.5px] font-medium text-body transition-colors hover:text-brand-strong focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <ArrowLeft className="size-4" strokeWidth={2} />
            Back to sign in
          </Link>
        </div>
      </>
    );
  }

  return (
    <>
      <form onSubmit={requestToken} noValidate>
        {error ? (
          <p
            role="alert"
            className="mb-4 rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative"
          >
            {error}
          </p>
        ) : null}

        <AuthField
          id="forgot-email"
          label="Email address"
          icon={Mail}
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value);
            if (error) setError("");
          }}
          placeholder="you@pharmacy.com"
          autoComplete="email"
          inputMode="email"
          maxLength={254}
          required
          error={error}
        />

        <AuthSubmitButton type="submit" loading={submitting} className="mt-6">
          Continue
        </AuthSubmitButton>
      </form>

      <p className="mt-8 border-t border-line pt-5 text-[12.5px] leading-relaxed text-muted-foreground">
        Your manager can mint a reset token on the shop computer if you are
        locked out.
      </p>

      <div className="mt-10 text-center">
        <Link
          href="/login"
          className="inline-flex items-center gap-2 text-[12.5px] font-medium text-body transition-colors hover:text-brand-strong focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          <ArrowLeft className="size-4" strokeWidth={2} />
          Back to sign in
        </Link>
      </div>
    </>
  );
}
