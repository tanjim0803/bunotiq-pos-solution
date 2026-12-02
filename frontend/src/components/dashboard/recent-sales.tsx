import { MoreHorizontal } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { cn } from "@/lib/utils";

type SaleStatus = "Paid" | "Partial" | "Unpaid";

type Sale = {
  invoice: string;
  customer: string;
  date: string;
  amount: string;
  status: SaleStatus;
};

const sales: Sale[] = [
  {
    invoice: "PH2401-0001",
    customer: "John Smith",
    date: "Dec 15, 2024",
    amount: "$156.80",
    status: "Paid",
  },
  {
    invoice: "PH2401-0002",
    customer: "Emily Davis",
    date: "Dec 15, 2024",
    amount: "$89.50",
    status: "Paid",
  },
  {
    invoice: "PH2401-0003",
    customer: "Robert Wilson",
    date: "Dec 14, 2024",
    amount: "$234.00",
    status: "Partial",
  },
  {
    invoice: "PH2401-0004",
    customer: "Maria Garcia",
    date: "Dec 14, 2024",
    amount: "$67.25",
    status: "Paid",
  },
  {
    invoice: "PH2401-0005",
    customer: "David Brown",
    date: "Dec 13, 2024",
    amount: "$312.00",
    status: "Unpaid",
  },
  {
    invoice: "PH2401-0006",
    customer: "Sarah Johnson",
    date: "Dec 13, 2024",
    amount: "$45.75",
    status: "Paid",
  },
  {
    invoice: "PH2401-0007",
    customer: "Michael Lee",
    date: "Dec 12, 2024",
    amount: "$178.50",
    status: "Paid",
  },
  {
    invoice: "PH2401-0008",
    customer: "Jennifer White",
    date: "Dec 12, 2024",
    amount: "$92.00",
    status: "Partial",
  },
];

const statusStyles: Record<SaleStatus, string> = {
  Paid: "border-positive/25 bg-positive/10 text-positive",
  Partial: "border-warning/25 bg-warning/10 text-warning",
  Unpaid: "border-negative/25 bg-negative/10 text-negative",
};

export function RecentSales() {
  return (
    <SectionCard className="dash-in h-full overflow-hidden">
      <div className="px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          Recent Sales
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          Latest transactions across the pharmacy
        </p>
      </div>

      <div className="scrollbar-thin overflow-x-auto">
        <table className="w-full min-w-[620px] border-collapse">
          <thead>
            <tr className="border-y border-line-soft bg-surface-soft text-left text-[10.5px] font-medium tracking-[0.08em] text-faint uppercase">
              <th className="py-2.5 pr-2 pl-4 font-medium sm:pl-5">
                Invoice
              </th>
              <th className="px-2 py-2.5 font-medium">Customer</th>
              <th className="px-2 py-2.5 font-medium">Date</th>
              <th className="px-2 py-2.5 text-right font-medium">Amount</th>
              <th className="px-2 py-2.5 text-center font-medium">Status</th>
              <th className="py-2.5 pr-4 pl-2 text-right font-medium sm:pr-5">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            {sales.map((sale) => (
              <tr
                key={sale.invoice}
                className="border-b border-line-soft transition-colors last:border-b-0 hover:bg-surface-hover"
              >
                <td className="py-3 pr-2 pl-4 text-[12.5px] font-medium whitespace-nowrap text-strong sm:pl-5">
                  {sale.invoice}
                </td>
                <td className="px-2 py-3 text-[12.5px] whitespace-nowrap text-body">
                  {sale.customer}
                </td>
                <td className="px-2 py-3 text-[12px] whitespace-nowrap text-faint">
                  {sale.date}
                </td>
                <td className="px-2 py-3 text-right text-[12.5px] font-semibold whitespace-nowrap text-strong tabular-nums">
                  {sale.amount}
                </td>
                <td className="px-2 py-3 text-center">
                  <span
                    className={cn(
                      "inline-flex h-[20px] items-center rounded-full border px-2 text-[10.5px] font-medium",
                      statusStyles[sale.status]
                    )}
                  >
                    {sale.status}
                  </span>
                </td>
                <td className="py-2.5 pr-4 pl-2 text-right sm:pr-5">
                  <button
                    type="button"
                    className="grid size-6 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                    aria-label={`Actions for ${sale.invoice}`}
                  >
                    <MoreHorizontal className="size-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SectionCard>
  );
}
