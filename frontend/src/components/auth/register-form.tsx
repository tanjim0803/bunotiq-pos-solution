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
    }, 800);
  }

  if (created) {
    const firstName = fullName.trim().split(/\s+/)[0] || "there";

    return (
      <div className="py-4 text-center">
        <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-[#f2fadf] text-[#4d7c0f]">
          <CircleCheckBig className="size-7" strokeWidth={1.9} />
        </span>
        <h2 className="mt-5 text-[19px] font-semibold tracking-tight text-[#1f2b2b]">
          Account created
        </h2>
        <p className="mx-auto mt-2 max-w-xs text-[13px] leading-relaxed text-[#6b7878]">
          Welcome to BunotiQ, {firstName}. Your pharmacy workspace is ready to
          set up.
        </p>
        <Link
          href="/login"
          className="mt-6 inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#c9f15a] text-[15px] font-semibold text-[#16220b] shadow-[0_10px_24px_-14px_rgba(201,241,90,0.9)] transition-all hover:bg-[#d5f66d] focus-visible:ring-2 focus-visible:ring-[#c9f15a]/70 focus-visible:ring-offset-2 focus-visible:ring-offset-white focus-visible:outline-none active:translate-y-px"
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
          label="Full Name"
          icon={User}
          value={fullName}
          onChange={(value) => {
            setFullName(value);
            clearError("fullName");
          }}
          placeholder="John Smith"
          autoComplete="name"
          error={fieldErrors.fullName}
        />

        <AuthField
          id="register-email"
          label="Email Address"
          icon={Mail}
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value);
            clearError("email");
          }}
          placeholder="you@example.com"
          autoComplete="email"
          error={fieldErrors.email}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <AuthField
            id="register-phone"
            label="Phone Number"
            icon={Phone}
            type="tel"
            value={phone}
            onChange={(value) => {
              setPhone(value);
              clearError("phone");
            }}
            placeholder="+1-555-0000"
            autoComplete="tel"
            error={fieldErrors.phone}
          />

          <AuthField
            id="register-pharmacy"
            label="Pharmacy Name"
            icon={Building2}
            value={pharmacy}
            onChange={(value) => {
              setPharmacy(value);
              clearError("pharmacy");
            }}
            placeholder="City Pharmacy"
            autoComplete="organization"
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
          error={fieldErrors.password}
        />

        <AuthField
          id="register-confirm-password"
          label="Confirm Password"
          icon={Lock}
          type="password"
          value={confirmPassword}
          onChange={(value) => {
            setConfirmPassword(value);
            clearError("confirmPassword");
          }}
          placeholder="Confirm your password"
          autoComplete="new-password"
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
            className="font-medium text-[#2f3b3b] underline underline-offset-2 hover:text-[#4d7c0f]"
          >
            Terms of Service
          </Link>{" "}
          and{" "}
          <Link
            href="/privacy"
            className="font-medium text-[#2f3b3b] underline underline-offset-2 hover:text-[#4d7c0f]"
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
          Create Account
        </AuthSubmitButton>
      </form>

      <div className="mt-6 border-t border-[#eef1f1] pt-5 text-center">
        <p className="text-[12.5px] text-[#6b7878]">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-medium text-[#2f3b3b] underline-offset-2 transition-colors hover:text-[#4d7c0f] hover:underline"
          >
            Sign in
          </Link>
        </p>
      </div>
    </>
  );
}
