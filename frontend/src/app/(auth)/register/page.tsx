import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = {
  title: "Create account",
  description: "Create your BunotiQ pharmacy account.",
};

export default function RegisterPage() {
  return (
    <AuthShell
      active="register"
      title="Set up your workspace"
      subtitle="One account for stock, prescriptions and sales."
      compact
    >
      <RegisterForm />
    </AuthShell>
  );
}
