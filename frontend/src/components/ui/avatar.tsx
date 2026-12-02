import { cn } from "@/lib/utils";

type AvatarProps = {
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

export function Avatar({ name, className }: AvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative grid size-8 shrink-0 place-items-center overflow-hidden rounded-full bg-[radial-gradient(circle_at_30%_25%,#4d604a,#26332b_55%,#161f1a)] text-[11px] font-semibold tracking-wide text-[#d8f3a8] ring-1 ring-line-strong ring-offset-2 ring-offset-background",
        className
      )}
    >
      <span className="absolute inset-0 bg-[linear-gradient(140deg,rgba(201,241,90,0.16),transparent_55%)]" />
      <span className="relative z-10">{initials(name)}</span>
    </span>
  );
}
