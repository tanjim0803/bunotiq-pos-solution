import { cn } from "@/lib/utils";

type CustomerAvatarProps = {
  name: string;
  className?: string;
};

function initials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export function CustomerAvatar({ name, className }: CustomerAvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-[radial-gradient(circle_at_30%_25%,#46542f,#2b3620_58%,#1b2315)] text-[11px] font-semibold tracking-wide text-[#d6f77f] ring-1 ring-brand/15 ring-inset",
        className
      )}
    >
      <span className="absolute inset-0 bg-[linear-gradient(140deg,rgba(201,241,90,0.18),transparent_58%)]" />
      <span className="relative z-10">{initials(name)}</span>
    </span>
  );
}
