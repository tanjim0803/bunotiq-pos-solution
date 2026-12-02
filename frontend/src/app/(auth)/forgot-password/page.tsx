import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { ForgotPasswordForm } from "@/components/auth/forgot-password-form";

export const metadata: Metadata = {
  title: "Forgot password — BunotiQ",
  description: "Reset the password for your BunotiQ pharmacy account.",
};

export default function ForgotPasswordPage() {
  return (
    <AuthShell
      active="forgot-password"
      title="Forgot password?"
      subtitle="Enter your email and we'll send you a reset link"
    >
      <ForgotPasswordForm />
    </AuthShell>
  );
}
