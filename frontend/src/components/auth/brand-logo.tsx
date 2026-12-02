import Link from "next/link";
import { Pill } from "lucide-react";

export function BrandLogo() {
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-3 rounded-xl focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:ring-offset-4 focus-visible:ring-offset-[#003032] focus-visible:outline-none"
      aria-label="BunotiQ home"
    >
      <span className="grid size-10 shrink-0 place-items-center rounded-[12px] bg-[#c9f15a]">
        <Pill className="size-[21px] text-[#12200a]" strokeWidth={2.5} />
      </span>
      <span className="text-[26px] leading-none font-semibold tracking-[-0.03em] text-white">
        BunotiQ
      </span>
    </Link>
  );
}
