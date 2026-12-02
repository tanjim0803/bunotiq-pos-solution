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
        "grid size-9 shrink-0 place-items-center rounded-full bg-brand-soft text-[11px] font-semibold tracking-wide text-brand-strong ring-1 ring-line-strong/70",
        className
      )}
    >
      {initials(name)}
    </span>
  );
}