import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { cn } from "@/lib/utils";
import { BrandLogo } from "@/components/auth/brand-logo";

type AuthRoute = "login" | "register" | "forgot-password";

const tabs: { key: AuthRoute; href: string; label: string }[] = [
  { key: "login", href: "/login", label: "Login" },
  { key: "register", href: "/register", label: "Register" },
  {
    key: "forgot-password",
    href: "/forgot-password",
    label: "Forgot Password",
  },
];

type AuthShellProps = {
  active: AuthRoute;
  title: string;
  subtitle: string;
  children: React.ReactNode;
  compact?: boolean;
};

export function AuthShell({
  active,
  title,
  subtitle,
  children,
  compact = false,
}: AuthShellProps) {
  return (
    <div className="relative flex min-h-dvh flex-col overflow-hidden bg-[#003032] text-white">
      <header className="relative z-10 mx-auto w-full max-w-[452px] -translate-y-4 px-5 pt-8 sm:px-0">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-[13px] font-medium text-white/55 transition-colors hover:text-white focus-visible:rounded focus-visible:ring-2 focus-visible:ring-[#c9f15a]/50 focus-visible:outline-none"
        >
          <ArrowLeft className="size-4" strokeWidth={2} />
          Back to Dashboard
        </Link>

        <nav
          aria-label="Authentication"
          className="mt-4 grid h-[38px] grid-cols-3 rounded-[10px] bg-[#0d3a3c] p-0"
        >
          {tabs.map((tab) => {
            const isActive = tab.key === active;

            return (
              <Link
                key={tab.key}
                href={tab.href}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex h-full items-center justify-center rounded-[10px] text-[13.5px] font-medium transition-colors focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:outline-none",
                  isActive
                    ? "bg-[#c9f15a] text-[#14200a]"
                    : "text-white/60 hover:bg-white/[0.04] hover:text-white"
                )}
              >
                {tab.label}
              </Link>
            );
          })}
        </nav>
      </header>

      <main className="relative z-10 flex flex-1 flex-col items-center justify-center px-5 py-6">
        <BrandLogo />

        <h1 className="mt-4 text-center text-[22px] leading-tight font-semibold tracking-tight text-white">
          {title}
        </h1>
        <p className="mt-1.5 max-w-sm text-center text-[13.5px] leading-relaxed text-white/55">
          {subtitle}
        </p>

        <div
          className={cn(
            "mt-5 w-full max-w-[452px] rounded-[14px] bg-white text-[#1f2b2b] shadow-[0_30px_80px_-32px_rgba(0,0,0,0.7)]",
            compact ? "p-6 sm:px-8 sm:py-7" : "p-6 sm:p-8"
          )}
        >
          {children}
        </div>
      </main>

      <footer className="relative z-10 -translate-y-2 pb-6 text-center text-[11px] text-white/35">
        © 2026 BunotiQ. All rights reserved.
      </footer>
    </div>
  );
}
