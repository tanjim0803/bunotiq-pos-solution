import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { BrandLogo } from "@/components/auth/brand-logo";

type LegalDocProps = {
  title: string;
  updated: string;
  children: React.ReactNode;
};

export function LegalDoc({ title, updated, children }: LegalDocProps) {
  return (
    <div className="min-h-dvh bg-background">
      <header className="border-b border-line">
        <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <BrandLogo />
          <Link
            href="/register"
            className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="size-3.5" strokeWidth={2} />
            Back to sign up
          </Link>
        </div>
      </header>

      <main className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8 sm:py-14">
        <h1 className="font-display text-[40px] leading-[1.05] font-medium text-foreground">
          {title}
        </h1>
        <p className="mt-2 text-[12px] text-faint">Last updated {updated}</p>

        <div className="mt-8 space-y-7 text-[13.5px] leading-relaxed text-body [&_h2]:text-[15px] [&_h2]:font-semibold [&_h2]:text-strong [&_li]:mt-1.5 [&_p]:mt-2 [&_ul]:mt-2 [&_ul]:list-disc [&_ul]:pl-5">
          {children}
        </div>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center justify-between gap-2 px-5 py-5 text-[11.5px] text-faint sm:px-8">
          <span>© 2026 BunotiQ</span>
          <a
            href="mailto:support@bunotiq.com"
            className="transition-colors hover:text-foreground"
          >
            support@bunotiq.com
          </a>
        </div>
      </footer>
    </div>
  );
}