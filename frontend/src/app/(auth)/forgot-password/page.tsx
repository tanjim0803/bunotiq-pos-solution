import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { ForgotPasswordForm } from "@/components/auth/forgot-password-form";

export const metadata: Metadata = {
  title: "Forgot password",
  description: "Reset the password for your BunotiQ pharmacy account.",
};

export default function ForgotPasswordPage() {
  return (
    <AuthShell
      active="forgot-password"
      title="Reset your password"
      subtitle="Enter the email tied to your account and we'll send a reset link."
    >
      <ForgotPasswordForm />
    </AuthShell>
  );
}
