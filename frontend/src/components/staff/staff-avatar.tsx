import { cn } from "@/lib/utils";

export type StaffAvatarTone =
  | "green"
  | "blue"
  | "amber"
  | "violet"
  | "rose"
  | "cyan";

const tones: Record<StaffAvatarTone, string> = {
  green:
    "bg-[radial-gradient(circle_at_30%_25%,#3f5a35,#22371c_58%,#13210d)] text-[#cdeb9e]",
  blue: "bg-[radial-gradient(circle_at_30%_25%,#274a63,#183448_58%,#0e2030)] text-[#a9d6f5]",
  amber:
    "bg-[radial-gradient(circle_at_30%_25%,#5a4726,#3a2d15_58%,#221a0b)] text-[#f1d79b]",
  violet:
    "bg-[radial-gradient(circle_at_30%_25%,#463a63,#2d2545_58%,#1a1530)] text-[#d0c2f5]",
  rose: "bg-[radial-gradient(circle_at_30%_25%,#5e3540,#3f2229_58%,#271318)] text-[#f4bccb]",
  cyan: "bg-[radial-gradient(circle_at_30%_25%,#265359,#163a3f_58%,#0c2427)] text-[#a5e6ed]",
};

function initials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

type StaffAvatarProps = {
  name: string;
  tone?: StaffAvatarTone;
  className?: string;
};

export function StaffAvatar({
  name,
  tone = "green",
  className,
}: StaffAvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative grid size-9 shrink-0 place-items-center overflow-hidden rounded-full text-[11px] font-semibold tracking-wide ring-1 ring-black/10 ring-inset",
        tones[tone],
        className
      )}
    >
      <span className="absolute inset-0 bg-[linear-gradient(140deg,rgba(255,255,255,0.14),transparent_55%)]" />
      <span className="relative z-10">{initials(name)}</span>
    </span>
  );
}
