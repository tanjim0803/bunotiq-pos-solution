"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Lock, Mail } from "lucide-react";
import { AuthAlert } from "@/components/auth/auth-alert";
import { AuthCheckbox } from "@/components/auth/auth-checkbox";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";

const DEMO_EMAIL = "admin@bunotiq.com";
const DEMO_PASSWORD = "password";

type FieldErrors = {
  email?: string;
  password?: string;
};

export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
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

    setFieldErrors(errors);
    setFormError("");

    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);

    window.setTimeout(() => {
      const isDemoAccount =
        email.trim().toLowerCase() === DEMO_EMAIL &&
        password === DEMO_PASSWORD;

      if (isDemoAccount) {
        if (remember) {
          try {
            window.localStorage.setItem("bunotiq-remembered-email", email);
          } catch {
            // Storage can be unavailable in private browsing modes.
          }
        }

        router.push("/");
        return;
      }

      setSubmitting(false);
      setFormError(
        "Those credentials don't match. Try the demo account shown below."
      );
    }, 650);
  }

  return (
    <>
      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        {formError && <AuthAlert>{formError}</AuthAlert>}

        <AuthField
          id="login-email"
          label="Email Address"
          icon={Mail}
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value);
            if (fieldErrors.email) {
              setFieldErrors((current) => ({ ...current, email: undefined }));
            }
          }}
          placeholder={DEMO_EMAIL}
          autoComplete="email"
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
          error={fieldErrors.password}
        />

        <div className="flex items-center justify-between gap-3 pt-0.5">
          <AuthCheckbox
            id="login-remember"
            checked={remember}
            onChange={setRemember}
          >
            Remember me
          </AuthCheckbox>

          <Link
            href="/forgot-password"
            className="text-[13px] font-medium text-[#2f3b3b] underline-offset-2 transition-colors hover:text-[#4d7c0f] hover:underline focus-visible:rounded focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:outline-none"
          >
            Forgot password?
          </Link>
        </div>

        <AuthSubmitButton
          type="submit"
          loading={submitting}
          icon={<ArrowRight className="size-4" strokeWidth={2.2} />}
          className="mt-1"
        >
          Sign In
        </AuthSubmitButton>
      </form>

      <div className="mt-8 border-t border-[#eef1f1] pt-5 pb-2 text-center">
        <p className="text-[12.5px] text-[#6b7878]">
          Don&apos;t have an account?{" "}
          <Link
            href="/register"
            className="font-medium text-[#2f3b3b] underline-offset-2 transition-colors hover:text-[#4d7c0f] hover:underline"
          >
            Create one
          </Link>
        </p>
        <p className="mt-1.5 text-[11.5px] text-[#98a2a2]">
          Demo: {DEMO_EMAIL} / {DEMO_PASSWORD}
        </p>
      </div>
    </>
  );
}
