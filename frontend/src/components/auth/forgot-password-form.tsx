"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, Mail, MailCheck } from "lucide-react";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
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
    window.setTimeout(() => {
      setSubmitting(false);
      setSent(true);
    }, 600);
  }

  return (
    <>
      {sent ? (
        <div className="py-2 text-center">
          <span className="mx-auto grid size-12 place-items-center rounded-md bg-brand-soft text-brand-strong">
            <MailCheck className="size-6" strokeWidth={1.8} />
          </span>
          <h2 className="mt-5 font-display text-[26px] leading-tight font-medium text-foreground">
            Check your email
          </h2>
          <p className="mx-auto mt-2 max-w-xs text-[13px] leading-relaxed text-muted-foreground">
            We sent a reset link to{" "}
            <span className="font-medium text-body">{email.trim()}</span>. The
            link expires in 30 minutes.
          </p>
          <p className="mx-auto mt-2 max-w-xs text-[11.5px] leading-relaxed text-faint">
            Demo build. No email is actually sent.
          </p>
          <button
            type="button"
            onClick={() => {
              setSent(false);
              setEmail("");
            }}
            className="mt-4 text-[12.5px] font-medium text-body underline underline-offset-2 transition-colors hover:text-brand-strong focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            Use a different email
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate>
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
            Send reset link
          </AuthSubmitButton>
        </form>
      )}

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