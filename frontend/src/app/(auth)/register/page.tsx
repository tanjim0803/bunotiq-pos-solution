import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = {
  title: "Create account — BunotiQ",
  description: "Create your BunotiQ pharmacy account.",
};

export default function RegisterPage() {
  return (
    <AuthShell
      active="register"
      title="Create your account"
      subtitle="Get started with BunotiQ pharmacy management"
      compact
    >
      <RegisterForm />
    </AuthShell>
  );
}
