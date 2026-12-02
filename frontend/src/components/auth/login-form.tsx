"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Lock, Mail } from "lucide-react";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";

type FieldErrors = {
  email?: string;
  password?: string;
};

export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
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

    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);

    // Demo build: there is no account backend, so a valid form opens the
    // workspace directly. Replace this with a real sign-in request later.
    window.setTimeout(() => {
      router.push("/");
    }, 350);
  }

  return (
    <>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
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
          Don&apos;t have an account?{" "}
          <Link
            href="/register"
            className="font-medium text-body underline-offset-2 transition-colors hover:text-brand-strong hover:underline"
          >
            Create one
          </Link>
        </p>
        <p className="mt-3 text-[11.5px] text-faint">
          Demo build. Any valid email and password opens the workspace.
        </p>
      </div>
    </>
  );
}