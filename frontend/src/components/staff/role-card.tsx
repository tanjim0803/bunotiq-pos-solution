import { ShieldCheck, Users } from "lucide-react";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { RowMenu } from "@/components/inventory/row-menu";
import { cn } from "@/lib/utils";

export type RoleTag = {
  label: string;
  tone?: "brand" | "neutral";
};

export type Role = {
  name: string;
  members: number;
  description: string;
  tone: IconTone;
  tags: RoleTag[];
};

export function RoleCard({ role }: { role: Role }) {
  return (
    <article className="dash-in flex flex-col rounded-xl border border-line bg-panel p-5 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised">
      <div className="flex items-start gap-3">
        <IconTile icon={ShieldCheck} tone={role.tone} />
        <div className="min-w-0 flex-1 pt-0.5">
          <h2 className="truncate text-[15px] leading-snug font-semibold text-strong">
            {role.name}
          </h2>
          <p className="mt-0.5 flex items-center gap-1.5 text-[11.5px] text-faint">
            <Users className="size-[13px] shrink-0" strokeWidth={1.9} />
            {role.members} {role.members === 1 ? "member" : "members"}
          </p>
        </div>
        <RowMenu label={role.name} />
      </div>

      <p className="mt-4 text-[13px] leading-relaxed text-body">
        {role.description}
      </p>

      <div className="mt-auto flex flex-wrap gap-2 pt-5">
        {role.tags.map((tag) => (
          <span
            key={tag.label}
            className={cn(
              "inline-flex h-6 items-center rounded-md border px-2 text-[10.5px] font-medium whitespace-nowrap",
              tag.tone === "brand"
                ? "border-brand/35 bg-brand/10 text-brand-strong"
                : "border-line bg-surface-soft text-subtle"
            )}
          >
            {tag.label}
          </span>
        ))}
      </div>
    </article>
  );
}
