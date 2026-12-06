"use client";

/**
 * One supplier, as a card.
 *
 * Every field comes from the API. The **code** is server-minted
 * (`SUP-{NNNN}`) and shown, because it is the identifier the pharmacist
 * reads off an invoice.
 *
 * **The balance is not shown.** The API does not return an outstanding
 * balance for a supplier — that would need a purchase aggregate per
 * supplier — so the card shows the credit limit instead, which is the
 * figure the API does return. A card that shows a made-up number is
 * worse than a card that shows none.
 */

import type { ReactNode } from "react";
import { Truck } from "lucide-react";
import { StatusBadge } from "@/components/inventory/status-badge";
import { useMessages } from "@/components/offline/message-provider";
import { formatCurrency } from "@/lib/format";
import type { Supplier } from "@/lib/api/purchasing";

function DetailRow({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <dt className="shrink-0 text-[12.5px] text-faint">{label}</dt>
      <dd className="min-w-0 truncate text-right text-[12.5px] font-medium text-body">
        {children}
      </dd>
    </div>
  );
}

export function SupplierCard({ supplier }: { supplier: Supplier }) {
  const { t } = useMessages();

  return (
    <article className="flex flex-col rounded-lg border border-line bg-panel p-5 transition-colors hover:border-line-strong hover:bg-panel-raised">
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-sm bg-brand/12 text-brand-strong ring-1 ring-black/[0.04] ring-inset">
          <Truck className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[14px] leading-snug font-semibold text-strong">
            {supplier.name}
          </h3>
          <p className="mt-0.5 truncate text-[11.5px] text-faint">
            {supplier.supplier_code}
          </p>
        </div>
        <StatusBadge tone={supplier.is_active ? "positive" : "neutral"}>
          {supplier.is_active ? t("suppliers.active") : t("suppliers.inactive")}
        </StatusBadge>
      </div>

      <dl className="mt-4 flex flex-col gap-2.5">
        <DetailRow label={t("suppliers.contactPerson")}>
          {supplier.contact_person ?? "—"}
        </DetailRow>
        <DetailRow label={t("common.phone")}>{supplier.phone ?? "—"}</DetailRow>
        <DetailRow label={t("common.email")}>{supplier.email ?? "—"}</DetailRow>
        <DetailRow label={t("suppliers.paymentTerms")}>
          {supplier.payment_terms_days}
        </DetailRow>
        <DetailRow label={t("suppliers.creditLimit")}>
          <span className="font-semibold text-strong tabular-nums">
            {formatCurrency(supplier.credit_limit)}
          </span>
        </DetailRow>
      </dl>
    </article>
  );
}
