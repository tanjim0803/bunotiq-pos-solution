import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";

export const metadata: Metadata = {
  title: "Sign in — BunotiQ",
  description: "Sign in to your BunotiQ pharmacy dashboard.",
};

export default function LoginPage() {
  return (
    <AuthShell
      active="login"
      title="Welcome back"
      subtitle="Sign in to your pharmacy dashboard"
    >
      <LoginForm />
    </AuthShell>
  );
}
