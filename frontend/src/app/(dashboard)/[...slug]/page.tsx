import Link from "next/link";
import { ArrowLeft, Construction } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";

export default function ComingSoonPage() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <SectionCard className="dash-in flex w-full max-w-md flex-col items-center px-8 py-12 text-center">
        <span className="grid size-12 place-items-center rounded-2xl bg-brand/10 text-brand-strong">
          <Construction className="size-6" strokeWidth={1.8} />
        </span>
        <h1 className="mt-5 text-[21px] font-semibold tracking-tight text-foreground">
          Coming soon
        </h1>
        <p className="mt-2 max-w-xs text-[13.5px] leading-relaxed text-muted-foreground">
          This page is still being built. The dashboard is ready to explore
          while the rest of BunotiQ takes shape.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex h-9 items-center gap-2 rounded-lg bg-primary px-4 text-[13px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-brand/40 focus-visible:outline-none"
        >
          <ArrowLeft className="size-3.5" strokeWidth={2.4} />
          Back to dashboard
        </Link>
      </SectionCard>
    </div>
  );
}
