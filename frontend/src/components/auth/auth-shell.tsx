import Link from "next/link";
import {
  ArrowLeft,
  Boxes,
  CalendarClock,
  Cross,
  Pill,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { BrandLogo } from "@/components/auth/brand-logo";

type AuthRoute = "login" | "forgot-password";

/**
 * The tabs above the form.
 *
 * There is **no "create account" tab**, deliberately. Accounts are
 * created by the shop's owner (the CLI) and by a manager (the staff
 * screen); there is no self-registration, because an account that
 * anybody can create is an account that anybody can create.
 */
const tabs: { key: AuthRoute; href: string; label: string }[] = [
  { key: "login", href: "/login", label: "Sign in" },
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
    <div className="pharmacy-pattern grid min-h-dvh bg-background lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-[#173b2a] px-10 py-10 text-[#eef3e6] lg:flex xl:px-14 xl:py-12">
        <Cross
          aria-hidden
          className="pointer-events-none absolute -right-20 -bottom-24 size-[420px] text-[#c3e06a] opacity-[0.055]"
          strokeWidth={0.7}
        />

        <BrandLogo variant="inverse" />

        <div className="relative max-w-[30rem] pb-10">
          <p className="text-[13px] font-medium text-[#c3e06a]">
            Pharmacy operations
          </p>
          <h2 className="mt-3 font-display text-[44px] leading-[1.05] font-medium text-[#f3f7ec] xl:text-[52px]">
            Every script, every shelf, every sale, accounted for.
          </h2>
          <p className="mt-5 max-w-[34ch] text-[14px] leading-relaxed text-[#c6d4c3]">
            One quiet workspace for stock, prescriptions and the day&apos;s
            takings. Built for the counter, not the boardroom.
          </p>

          <div className="mt-8 flex flex-wrap gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-[11.5px] font-medium text-[#c6d4c3]">
              <Pill className="size-3.5 text-[#c3e06a]" strokeWidth={2} />
              Prescriptions
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-[11.5px] font-medium text-[#c6d4c3]">
              <Boxes className="size-3.5 text-[#c3e06a]" strokeWidth={2} />
              Stock control
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-[11.5px] font-medium text-[#c6d4c3]">
              <CalendarClock
                className="size-3.5 text-[#c3e06a]"
                strokeWidth={2}
              />
              Expiry tracking
            </span>
          </div>
        </div>

        <div className="relative border-t border-white/10 pt-5 text-[12px] text-[#a9bca6]">
          © 2026 BunotiQ. All rights reserved.
        </div>
      </aside>

      <div className="flex min-h-dvh flex-col px-5 py-6 sm:px-8 lg:px-10">
        <div className="flex items-center justify-between lg:hidden">
          <BrandLogo />
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="size-3.5" strokeWidth={2} />
            Dashboard
          </Link>
        </div>

        <main
          className={cn(
            "mx-auto flex w-full max-w-[420px] flex-1 flex-col justify-center",
            compact ? "py-6" : "py-10"
          )}
        >
          <nav aria-label="Authentication" className="mb-8 flex items-center gap-6">
            {tabs.map((tab) => {
              const isActive = tab.key === active;
              return (
                <Link
                  key={tab.key}
                  href={tab.href}
                  aria-current={isActive ? "page" : undefined}
                  className={cn(
                    "border-b-2 pb-2 text-[13px] font-medium transition-colors",
                    isActive
                      ? "border-primary text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground"
                  )}
                >
                  {tab.label}
                </Link>
              );
            })}
          </nav>

          <h1 className="font-display text-[32px] leading-[1.05] font-medium text-foreground">
            {title}
          </h1>
          <p className="mt-2 max-w-[42ch] text-[13.5px] leading-relaxed text-muted-foreground">
            {subtitle}
          </p>

          <div className="mt-7">{children}</div>
        </main>

        <footer className="mx-auto flex w-full max-w-[420px] flex-wrap items-center justify-between gap-2 border-t border-line pt-4 text-[11.5px] text-faint">
          <span>© 2026 BunotiQ</span>
          <a
            href="mailto:support@bunotiq.com"
            className="transition-colors hover:text-foreground"
          >
            support@bunotiq.com
          </a>
        </footer>
      </div>
    </div>
  );
}