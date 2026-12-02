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
    "bg-[#e7efe4] text-[#2e7d4f] dark:bg-[#22352a] dark:text-[#8fd0aa]",
  blue: "bg-[#e8eef4] text-[#2f5f8f] dark:bg-[#223140] dark:text-[#9cc4e4]",
  amber: "bg-[#f4efdd] text-[#856714] dark:bg-[#362f1c] dark:text-[#d9c27a]",
  violet: "bg-[#ece8f1] text-[#6f5587] dark:bg-[#2e2838] dark:text-[#c6b3da]",
  rose: "bg-[#f4e9e7] text-[#a9403a] dark:bg-[#382524] dark:text-[#e8a6a1]",
  cyan: "bg-[#e5eff0] text-[#2b6d74] dark:bg-[#203436] dark:text-[#93c9cf]",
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
        "grid size-9 shrink-0 place-items-center rounded-full text-[11px] font-semibold tracking-wide ring-1 ring-line-strong/50",
        tones[tone],
        className
      )}
    >
      {initials(name)}
    </span>
  );
}