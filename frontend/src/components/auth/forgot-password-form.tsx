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
    }, 700);
  }

  return (
    <>
      {sent ? (
        <div className="py-2 text-center">
          <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-[#f2fadf] text-[#4d7c0f]">
            <MailCheck className="size-7" strokeWidth={1.8} />
          </span>
          <h2 className="mt-5 text-[19px] font-semibold tracking-tight text-[#1f2b2b]">
            Check your email
          </h2>
          <p className="mx-auto mt-2 max-w-xs text-[13px] leading-relaxed text-[#6b7878]">
            We sent a password reset link to{" "}
            <span className="font-medium text-[#2f3b3b]">{email.trim()}</span>.
            The link expires in 30 minutes.
          </p>
          <button
            type="button"
            onClick={() => {
              setSent(false);
              setEmail("");
            }}
            className="mt-4 text-[12.5px] font-medium text-[#5c6a6a] underline underline-offset-2 transition-colors hover:text-[#4d7c0f] focus-visible:rounded focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:outline-none"
          >
            Use a different email
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate>
          <AuthField
            id="forgot-email"
            label="Email Address"
            icon={Mail}
            type="email"
            value={email}
            onChange={(value) => {
              setEmail(value);
              if (error) setError("");
            }}
            placeholder="admin@bunotiq.com"
            autoComplete="email"
            error={error}
          />

          <AuthSubmitButton
            type="submit"
            loading={submitting}
            className="mt-6"
          >
            Send Reset Link
          </AuthSubmitButton>
        </form>
      )}

      <div className="mt-10 text-center">
        <Link
          href="/login"
          className="inline-flex items-center gap-2 text-[13px] font-medium text-[#5c6a6a] transition-colors hover:text-[#4d7c0f] focus-visible:rounded focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:outline-none"
        >
          <ArrowLeft className="size-4" strokeWidth={2} />
          Back to login
        </Link>
      </div>
    </>
  );
}
