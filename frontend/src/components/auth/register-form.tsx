"use client";

import { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Building2,
  CircleCheckBig,
  Lock,
  Mail,
  Phone,
  User,
} from "lucide-react";
import { AuthCheckbox } from "@/components/auth/auth-checkbox";
import { AuthField } from "@/components/auth/auth-field";
import { AuthSubmitButton } from "@/components/auth/auth-submit-button";
import { isValidEmail } from "@/lib/validators";

type FieldErrors = {
  fullName?: string;
  email?: string;
  phone?: string;
  pharmacy?: string;
  password?: string;
  confirmPassword?: string;
};

const initialErrors: FieldErrors = {};

export function RegisterForm() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [pharmacy, setPharmacy] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>(initialErrors);
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState(false);

  function clearError(field: keyof FieldErrors) {
    setFieldErrors((current) =>
      current[field] ? { ...current, [field]: undefined } : current
    );
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (submitting || !agreed) return;

    const errors: FieldErrors = {};

    if (!fullName.trim()) {
      errors.fullName = "Full name is required.";
    }

    if (!email.trim()) {
      errors.email = "Email address is required.";
    } else if (!isValidEmail(email)) {
      errors.email = "Enter a valid email address.";
    }

    if (!phone.trim()) {
      errors.phone = "Phone number is required.";
    }

    if (!pharmacy.trim()) {
      errors.pharmacy = "Pharmacy name is required.";
    }

    if (!password) {
      errors.password = "Password is required.";
    } else if (password.length < 8) {
      errors.password = "Use at least 8 characters.";
    }

    if (!confirmPassword) {
      errors.confirmPassword = "Confirm your password.";
    } else if (confirmPassword !== password) {
      errors.confirmPassword = "Passwords do not match.";
    }

    setFieldErrors(errors);

    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    window.setTimeout(() => {
      setSubmitting(false);
      setCreated(true);
    }, 700);
  }

  if (created) {
    const firstName = fullName.trim().split(/\s+/)[0] || "there";

    return (
      <div className="py-4 text-center">
        <span className="mx-auto grid size-12 place-items-center rounded-md bg-brand-soft text-brand-strong">
          <CircleCheckBig className="size-6" strokeWidth={1.9} />
        </span>
        <h2 className="mt-5 font-display text-[26px] leading-tight font-medium text-foreground">
          Welcome to BunotiQ
        </h2>
        <p className="mx-auto mt-2 max-w-xs text-[13px] leading-relaxed text-muted-foreground">
          Hi {firstName}. Your demo workspace is ready to explore. No live
          account has been created.
        </p>
        <Link
          href="/login"
          className="mt-6 inline-flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary text-[14px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:outline-none"
        >
          Go to sign in
          <ArrowRight className="size-4" strokeWidth={2.2} />
        </Link>
      </div>
    );
  }

  return (
    <>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <AuthField
          id="register-name"
          label="Full name"
          icon={User}
          value={fullName}
          onChange={(value) => {
            setFullName(value);
            clearError("fullName");
          }}
          placeholder="John Smith"
          autoComplete="name"
          maxLength={80}
          required
          error={fieldErrors.fullName}
        />

        <AuthField
          id="register-email"
          label="Email address"
          icon={Mail}
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value);
            clearError("email");
          }}
          placeholder="you@example.com"
          autoComplete="email"
          inputMode="email"
          maxLength={254}
          required
          error={fieldErrors.email}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <AuthField
            id="register-phone"
            label="Phone number"
            icon={Phone}
            type="tel"
            value={phone}
            onChange={(value) => {
              setPhone(value);
              clearError("phone");
            }}
            placeholder="+1-555-0000"
            autoComplete="tel"
            inputMode="tel"
            maxLength={24}
            required
            error={fieldErrors.phone}
          />

          <AuthField
            id="register-pharmacy"
            label="Pharmacy name"
            icon={Building2}
            value={pharmacy}
            onChange={(value) => {
              setPharmacy(value);
              clearError("pharmacy");
            }}
            placeholder="City Pharmacy"
            autoComplete="organization"
            maxLength={80}
            required
            error={fieldErrors.pharmacy}
          />
        </div>

        <AuthField
          id="register-password"
          label="Password"
          icon={Lock}
          type="password"
          value={password}
          onChange={(value) => {
            setPassword(value);
            clearError("password");
          }}
          placeholder="Create a strong password"
          autoComplete="new-password"
          maxLength={128}
          required
          error={fieldErrors.password}
        />

        <AuthField
          id="register-confirm-password"
          label="Confirm password"
          icon={Lock}
          type="password"
          value={confirmPassword}
          onChange={(value) => {
            setConfirmPassword(value);
            clearError("confirmPassword");
          }}
          placeholder="Confirm your password"
          autoComplete="new-password"
          maxLength={128}
          required
          error={fieldErrors.confirmPassword}
        />

        <AuthCheckbox
          id="register-terms"
          checked={agreed}
          onChange={setAgreed}
        >
          I agree to the{" "}
          <Link
            href="/terms"
            className="font-medium text-body underline underline-offset-2 hover:text-brand-strong"
          >
            Terms of Service
          </Link>{" "}
          and{" "}
          <Link
            href="/privacy"
            className="font-medium text-body underline underline-offset-2 hover:text-brand-strong"
          >
            Privacy Policy
          </Link>
        </AuthCheckbox>

        <AuthSubmitButton
          type="submit"
          loading={submitting}
          disabled={!agreed}
          icon={<ArrowRight className="size-4" strokeWidth={2.2} />}
        >
          Create account
        </AuthSubmitButton>
      </form>

      <div className="mt-6 border-t border-line pt-5 text-center">
        <p className="text-[12.5px] text-muted-foreground">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-medium text-body underline-offset-2 transition-colors hover:text-brand-strong hover:underline"
          >
            Sign in
          </Link>
        </p>
        <p className="mt-3 text-[11.5px] text-faint">
          Demo build. This form does not create a live account.
        </p>
      </div>
    </>
  );
}