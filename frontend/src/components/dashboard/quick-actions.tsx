import Link from "next/link";
import {
  ClipboardList,
  Pill,
  ShoppingCart,
  TriangleAlert,
  Truck,
  UserPlus,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useMessages } from "@/components/offline/message-provider";
import { cn } from "@/lib/utils";

type QuickAction = {
  /** The message key for the action's label. */
  key: string;
  href: string;
  icon: LucideIcon;
  primary?: boolean;
};

const actions: QuickAction[] = [
  {
    key: "dashboard.quickActions.newSale",
    href: "/sales/pos",
    icon: ShoppingCart,
    primary: true,
  },
  {
    key: "dashboard.quickActions.addMedicine",
    href: "/inventory/medicines",
    icon: Pill,
  },
  {
    key: "dashboard.quickActions.createPurchaseOrder",
    href: "/purchases/orders",
    icon: ClipboardList,
  },
  {
    key: "dashboard.quickActions.addCustomer",
    href: "/customers",
    icon: UserPlus,
  },
  {
    key: "dashboard.quickActions.addSupplier",
    href: "/purchases/suppliers",
    icon: Truck,
  },
  {
    key: "dashboard.quickActions.reviewExpiry",
    href: "/inventory/expiry",
    icon: TriangleAlert,
  },
];

export function QuickActions() {
  const { t } = useMessages();

  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <h2 className="text-[14px] font-semibold tracking-tight text-foreground">
          {t("dashboard.quickActions.title")}
        </h2>
        <span className="text-[11.5px] text-faint">
          {t("dashboard.quickActions.subtitle")}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-px bg-line sm:grid-cols-3 xl:grid-cols-6">
        {actions.map(({ key: labelKey, href, icon: Icon, primary }) => (
          <Link
            key={labelKey}
            href={href}
            className={cn(
              "group flex items-center gap-2.5 px-3.5 py-3.5 transition-colors focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none",
              primary
                ? "bg-[#173b2a] text-[#eef3e6] hover:bg-[#1d4733] dark:bg-[linear-gradient(135deg,#123a26,#0a2517)] dark:hover:bg-none dark:hover:bg-[#17452c]"
                : "bg-panel text-body hover:bg-surface-hover hover:text-foreground"
            )}
          >
            <span
              className={cn(
                "grid size-8 shrink-0 place-items-center rounded-sm",
                primary
                  ? "bg-white/10 text-signal"
                  : "bg-surface-hover text-subtle group-hover:text-foreground"
              )}
            >
              <Icon className="size-[16px]" strokeWidth={1.9} />
            </span>
            <span className="text-[12.5px] leading-tight font-medium">
              {t(labelKey)}
            </span>
          </Link>
        ))}
      </div>
    </SectionCard>
  );
}
