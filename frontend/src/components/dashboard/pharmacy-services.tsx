import Link from "next/link";
import {
  ArrowUpRight,
  ClipboardList,
  FileText,
  PackageSearch,
  Truck,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { SectionCard } from "@/components/dashboard/section-card";
import { useMessages } from "@/components/offline/message-provider";
import { cn } from "@/lib/utils";

type Service = {
  /** The message key for the service's name. */
  key: string;
  href: string;
  icon: LucideIcon;
  tone: string;
};

/**
 * The screens the shop actually has.
 *
 * The old panel advertised **Vaccinations**, **Health checks** and
 * **Home delivery** — and each one linked somewhere that did something
 * else entirely: "Vaccinations" opened the till, and "Health checks"
 * opened the help page. A staff member who tapped "Vaccinations"
 * expecting an immunisation screen found a search box for medicines.
 *
 * So the panel lists the screens that exist, and every one of them
 * leads where it says it does.
 */
const services: Service[] = [
  {
    key: "dashboard.services.prescriptions",
    href: "/prescriptions",
    icon: FileText,
    tone: "bg-brand/10 text-brand-strong",
  },
  {
    key: "dashboard.services.customers",
    href: "/customers",
    icon: Users,
    tone: "bg-info/12 text-info",
  },
  {
    key: "dashboard.services.suppliers",
    href: "/purchases/suppliers",
    icon: Truck,
    tone: "bg-warning/12 text-warning",
  },
  {
    key: "dashboard.services.stock",
    href: "/inventory/stock",
    icon: PackageSearch,
    tone: "bg-negative/12 text-negative",
  },
  {
    key: "dashboard.services.purchases",
    href: "/purchases/orders",
    icon: ClipboardList,
    tone: "bg-positive/12 text-positive",
  },
];

export function PharmacyServices() {
  const { t } = useMessages();

  return (
    <SectionCard className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-5">
        <h2 className="text-[14px] font-semibold tracking-tight text-foreground">
          {t("dashboard.services.title")}
        </h2>
        <span className="text-[11.5px] text-faint">
          {t("dashboard.services.subtitle")}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-px bg-line sm:grid-cols-2 xl:grid-cols-5">
        {services.map(({ key: labelKey, href, icon: Icon, tone }) => (
          <Link
            key={labelKey}
            href={href}
            className="group flex items-center gap-3 bg-panel px-4 py-3.5 transition-colors hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <span
              className={cn(
                "grid size-10 shrink-0 place-items-center rounded-md",
                tone
              )}
            >
              <Icon className="size-[19px]" strokeWidth={1.9} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-strong">
                {t(labelKey)}
              </p>
              <p className="truncate text-[11px] text-muted-foreground">
                {t(`${labelKey}.detail`)}
              </p>
            </div>
            <ArrowUpRight
              className="size-4 shrink-0 text-faint transition-colors group-hover:text-brand-strong"
              strokeWidth={1.9}
            />
          </Link>
        ))}
      </div>
    </SectionCard>
  );
}
