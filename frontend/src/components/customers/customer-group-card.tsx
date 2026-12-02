import { DollarSign, Percent } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { RowMenu } from "@/components/inventory/row-menu";
import { formatCurrency } from "@/lib/format";

export type CustomerGroup = {
  name: string;
  members: number;
  description: string;
  discount: number;
  totalSpent: number;
  icon: LucideIcon;
  tone: IconTone;
};

export function CustomerGroupCard({ group }: { group: CustomerGroup }) {
  return (
    <article className="dash-in flex flex-col rounded-xl border border-line bg-panel p-5 pb-8 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised">
      <div className="flex items-start gap-3">
        <IconTile icon={group.icon} tone={group.tone} />
        <div className="min-w-0 flex-1 pt-0.5">
          <h2 className="truncate text-[15px] leading-snug font-semibold text-strong">
            {group.name}
          </h2>
          <p className="mt-0.5 text-[11.5px] text-faint">
            {group.members} members
          </p>
        </div>
        <RowMenu label={group.name} />
      </div>

      <p className="mt-4 text-[13px] leading-relaxed text-body">
        {group.description}
      </p>

      <dl className="mt-4 space-y-2.5 border-t border-line-soft pt-3.5">
        <div className="flex items-center justify-between gap-4">
          <dt className="flex items-center gap-2 text-[13px] text-faint">
            <Percent className="size-[13px]" strokeWidth={1.9} />
            Discount
          </dt>
          <dd className="text-[13.5px] font-semibold text-strong tabular-nums">
            {group.discount}%
          </dd>
        </div>
        <div className="flex items-center justify-between gap-4">
          <dt className="flex items-center gap-2 text-[13px] text-faint">
            <DollarSign className="size-[13px]" strokeWidth={1.9} />
            Total Spent
          </dt>
          <dd className="text-[13.5px] font-semibold text-strong tabular-nums">
            {formatCurrency(group.totalSpent)}
          </dd>
        </div>
      </dl>
    </article>
  );
}
