import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in to your BunotiQ pharmacy dashboard.",
};

export default function LoginPage() {
  return (
    <AuthShell
      active="login"
      title="Sign in to the counter"
      subtitle="Use your pharmacy account to open today's workspace."
    >
      <LoginForm />
    </AuthShell>
  );
}
