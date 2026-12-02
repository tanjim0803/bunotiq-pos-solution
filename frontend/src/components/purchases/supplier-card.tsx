import type { ReactNode } from "react";
import { Truck } from "lucide-react";
import { RowMenu } from "@/components/inventory/row-menu";
import { formatCurrency } from "@/lib/format";

export type Supplier = {
  name: string;
  contact: string;
  phone: string;
  email: string;
  city: string;
  balance: number;
};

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
  return (
    <article className="dash-in flex flex-col rounded-xl border border-line bg-panel p-5 transition-colors hover:border-line-strong hover:bg-panel-raised">
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-[9px] bg-brand/12 text-brand-strong ring-1 ring-black/[0.04] ring-inset">
          <Truck className="size-[17px]" strokeWidth={1.9} />
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[14px] leading-snug font-semibold text-strong">
            {supplier.name}
          </h3>
          <p className="mt-0.5 truncate text-[11.5px] text-faint">
            {supplier.contact}
          </p>
        </div>
        <RowMenu label={supplier.name} />
      </div>

      <dl className="mt-4 flex flex-col gap-2.5">
        <DetailRow label="Phone">{supplier.phone}</DetailRow>
        <DetailRow label="Email">{supplier.email}</DetailRow>
        <DetailRow label="City">{supplier.city}</DetailRow>
        <DetailRow label="Balance">
          <span className="font-semibold text-strong tabular-nums">
            {formatCurrency(supplier.balance)}
          </span>
        </DetailRow>
      </dl>
    </article>
  );
}
