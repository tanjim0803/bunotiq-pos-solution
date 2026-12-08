"use client";

import {
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  UserCheck,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { MedicineArt } from "@/components/sales/medicine-art";
import { useDashboard } from "@/components/dashboard/dashboard-provider";
import { useBusinessSettings } from "@/components/settings/business-settings-provider";
import { useMessages } from "@/components/offline/message-provider";
import { formatQuantity } from "@/lib/format";

/**
 * The dispensary at a glance.
 *
 * The shop's name comes from the **business settings** — the same name
 * that is printed on the receipt — so the banner cannot call the shop
 * something the receipt does not.
 *
 * The figures come from the dashboard's one answer, so they cannot
 * disagree with the tiles below.
 */

export function PharmacyPulse() {
  const { t } = useMessages();
  const { data } = useDashboard();
  const { settings } = useBusinessSettings();

  const metrics: { label: string; value: string; icon: LucideIcon }[] = [
    {
      label: t("dashboard.pulse.prescriptionsWaiting"),
      value: formatQuantity(data?.stats.pending_prescriptions ?? 0),
      icon: Stethoscope,
    },
    {
      label: t("dashboard.pulse.batchesExpiring"),
      value: formatQuantity(data?.stats.expiring_soon ?? 0),
      icon: RefreshCw,
    },
    {
      label: t("dashboard.pulse.itemsOutOfStock"),
      value: formatQuantity(data?.stats.out_of_stock_count ?? 0),
      icon: ShieldCheck,
    },
    {
      label: t("dashboard.pulse.businessDate"),
      value: data?.business_date ?? "—",
      icon: UserCheck,
    },
  ];

  const name = settings?.business_name ?? t("dashboard.pulse.yourPharmacy");

  return (
    <section className="relative overflow-hidden rounded-xl border border-[#0d3b27] text-[#eef3e6] shadow-[0_16px_40px_-26px_rgba(0,0,0,0.7)]">
      {/* Layered emerald background */}
      <div className="absolute inset-0 bg-[linear-gradient(120deg,#0e4a2f_0%,#0b3523_48%,#08281a_100%)]" />
      <div className="absolute -top-28 right-4 size-80 rounded-full bg-[rgba(74,222,128,0.26)] blur-3xl" />
      <div className="absolute -bottom-32 left-0 size-80 rounded-full bg-[rgba(45,212,191,0.16)] blur-3xl" />
      <div
        className="absolute inset-0 opacity-[0.07]"
        style={{
          backgroundImage:
            "radial-gradient(circle at 1px 1px, #ffffff 1px, transparent 0)",
          backgroundSize: "18px 18px",
        }}
      />

      <div className="relative grid gap-6 p-5 sm:p-6 lg:grid-cols-[minmax(0,1fr)_360px] lg:items-center">
        <div className="min-w-0">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-signal/30 bg-signal/15 px-2.5 py-1 text-[10.5px] font-medium text-signal">
            <span className="size-1.5 rounded-full bg-signal" />
            {data?.business_date ?? t("dashboard.pulse.today")}
          </span>

          <h2 className="mt-3 font-display text-[27px] leading-tight font-medium tracking-tight text-[#f3f7ec] sm:text-[30px]">
            {name}
          </h2>
          <p className="mt-1 max-w-[46ch] text-[12.5px] leading-relaxed text-[#a9c7b4]">
            {t("dashboard.pulse.description")}
          </p>

          <dl className="mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            {metrics.map(({ label, value, icon: Icon }) => (
              <div
                key={label}
                className="rounded-lg border border-white/10 bg-white/[0.07] p-3 backdrop-blur-sm"
              >
                <span className="grid size-7 place-items-center rounded-sm bg-white/10 text-signal">
                  <Icon className="size-[14px]" strokeWidth={1.9} />
                </span>
                <dt className="mt-2 truncate text-[10px] tracking-wide text-[#a9c7b4] uppercase">
                  {label}
                </dt>
                <dd className="text-[15px] font-semibold whitespace-nowrap text-[#f3f7ec] tabular-nums">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        </div>

        {/* Medicine collage — the bit that makes it read as a pharmacy */}
        <div
          className="relative mx-auto hidden h-[212px] w-[330px] lg:block"
          aria-hidden
        >
          <div className="absolute top-7 left-0 h-[168px] w-[128px] -rotate-[11deg] overflow-hidden rounded-xl border border-white/25 shadow-[0_20px_40px_-16px_rgba(0,0,0,0.65)]">
            <MedicineArt
              tone="green"
              dose="500mg"
              name="Amoxicillin"
              form="Capsule"
              kind="capsule"
            />
          </div>
          <div className="absolute top-1 right-0 h-[168px] w-[128px] rotate-[10deg] overflow-hidden rounded-xl border border-white/25 shadow-[0_20px_40px_-16px_rgba(0,0,0,0.65)]">
            <MedicineArt
              tone="amber"
              dose="10mg"
              name="Cetirizine"
              form="Tablet"
              kind="tablet"
            />
          </div>
          <div className="absolute bottom-0 left-1/2 h-[190px] w-[146px] -translate-x-1/2 overflow-hidden rounded-xl border border-white/30 shadow-[0_26px_48px_-18px_rgba(0,0,0,0.7)]">
            <MedicineArt
              tone="blue"
              dose="250mg"
              name="Paracetamol"
              form="Capsule"
              kind="capsule"
            />
          </div>

          <div className="absolute -right-1 bottom-3 grid size-12 place-items-center rounded-full border border-white/25 bg-signal text-[#0b2a1e] shadow-lg">
            <span className="font-display text-[22px] leading-none font-semibold">
              ℞
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
