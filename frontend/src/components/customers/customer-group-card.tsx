"use client";

/**
 * One customer group, as a card.
 *
 * The name, the discount and the ceiling all come from the API. The
 * old card hardcoded "Senior Citizen" and a list of invented member
 * counts; a group renamed on the server now shows its real name here
 * (defect #16).
 *
 * **The member count is not shown.** The API does not return one — it
 * would need a count query per group — and a card that shows a made-up
 * number is worse than a card that shows none.
 */

import { Percent, ShieldCheck, UsersRound } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { useMessages } from "@/components/offline/message-provider";
import { formatDiscountPercent, formatCurrency } from "@/lib/format";
import type { CustomerGroup } from "@/lib/api/customers";

export function CustomerGroupCard({
  group,
}: {
  group: CustomerGroup;
}) {
  const { t } = useMessages();

  const icon: LucideIcon = group.is_default ? ShieldCheck : UsersRound;
  const tone: IconTone = group.is_default ? "green" : "brand";

  return (
    <article className="flex flex-col rounded-lg border border-line bg-panel p-5 pb-8 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised">
      <div className="flex items-start gap-3">
        <IconTile icon={icon} tone={tone} />
        <div className="min-w-0 flex-1 pt-0.5">
          <h2 className="truncate text-[15px] leading-snug font-semibold text-strong">
            {group.name}
          </h2>
          <p className="mt-0.5 text-[11.5px] text-faint">{group.code}</p>
        </div>
        {group.is_default ? (
          <StatusBadge tone="brand">{t("customerGroups.default")}</StatusBadge>
        ) : null}
      </div>

      <dl className="mt-4 space-y-2.5 border-t border-line-soft pt-3.5">
        <div className="flex items-center justify-between gap-4">
          <dt className="flex items-center gap-2 text-[13px] text-faint">
            <Percent className="size-[13px]" strokeWidth={1.9} />
            {t("customerGroups.discount")}
          </dt>
          <dd className="text-[13.5px] font-semibold text-strong tabular-nums">
            {formatDiscountPercent(group.discount_percent)}
          </dd>
        </div>
        <div className="flex items-center justify-between gap-4">
          <dt className="flex items-center gap-2 text-[13px] text-faint">
            <Percent className="size-[13px]" strokeWidth={1.9} />
            {t("customerGroups.maxDiscount")}
          </dt>
          <dd className="text-[13.5px] font-semibold text-strong tabular-nums">
            {formatDiscountPercent(group.max_discount_percent)}
          </dd>
        </div>
        <div className="flex items-center justify-between gap-4">
          <dt className="text-[13px] text-faint">
            {t("customerGroups.creditLimit")}
          </dt>
          <dd className="text-[13.5px] font-semibold text-strong tabular-nums">
            {formatCurrency(group.credit_limit)}
          </dd>
        </div>
      </dl>
    </article>
  );
}
