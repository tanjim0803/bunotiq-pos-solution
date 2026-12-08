"use client";

/**
 * The tenders the till accepts.
 *
 * **These rows come from the server.** `GET /api/v1/payment-methods`
 * returns the shop's own tender configuration — the cash, card, mobile
 * wallet, store credit and credit card rows that migration `0005` seeds.
 *
 * The old component held five **invented** rows in local state —
 * "Card (Visa/Mastercard)", "Apple Pay, Google Pay, and other mobile
 * wallets" — none of which the server had ever heard of, and its toggle
 * wrote to that local state and nowhere else. A tender the shop had not
 * configured was shown as if it were configured, and could be switched
 * on.
 *
 * **The switch is real now.** `PATCH /api/v1/payment-methods/{id}`
 * turns a tender on or off, and the row is re-read from the server
 * afterwards rather than being flipped in local state — a switch that
 * shows a change the server refused would be a lie about the till's
 * configuration.
 *
 * **A tender is switched off, never deleted.** A tender used on a
 * posted sale is paper: the sale's receipt names it, and deleting it
 * would leave that paper pointing at something that no longer exists.
 */

import { useState } from "react";
import {
  Banknote,
  CreditCard,
  Landmark,
  Loader2,
  Smartphone,
  TriangleAlert,
  Wallet,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { IconTile } from "@/components/inventory/icon-tile";
import { ToggleSwitch } from "@/components/ui/toggle-switch";
import { useMessages } from "@/components/offline/message-provider";
import { setPaymentMethodActive } from "@/lib/api/sales";
import type { PaymentMethod } from "@/lib/api/sales";

/**
 * The icon for each tender.
 *
 * The tender's **code** picks the icon, not its name: the name is the
 * shop's to change, and an icon that changed with the name would make
 * the list unreadable at a glance.
 */
const ICONS: Record<string, LucideIcon> = {
  cash: Banknote,
  card: CreditCard,
  mobile_wallet: Smartphone,
  mobile: Smartphone,
  bank_transfer: Landmark,
  bank: Landmark,
  store_credit: Wallet,
  credit_card: CreditCard,
};

export function PaymentMethods({
  methods,
  onChanged,
}: {
  methods: PaymentMethod[];
  /** Re-read the tenders after a change. */
  onChanged: () => void;
}) {
  const { t } = useMessages();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function toggle(method: PaymentMethod, next: boolean) {
    setBusyId(method.id);
    setError(null);
    try {
      await setPaymentMethodActive(method.id, next);
      onChanged();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.payment.errors.toggle"),
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="flex flex-col gap-2.5">
      {error ? (
        <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
          <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            {error}
          </p>
        </div>
      ) : null}

      {methods.map((method) => {
        const Icon = ICONS[method.code] ?? Wallet;
        const busy = busyId === method.id;

        return (
          <div
            key={method.id}
            className={
              "flex items-center gap-3.5 rounded-lg border border-line bg-panel-raised p-3 " +
              (method.is_active ? "" : "opacity-60")
            }
          >
            <IconTile icon={Icon} tone="brand" size="md" />
            <div className="min-w-0 flex-1">
              <p className="text-[13.5px] font-medium text-strong">
                {method.name}
              </p>
              <p className="mt-0.5 text-[12px] text-muted-foreground">
                {method.is_cash
                  ? t("settings.payment.traits.cash")
                  : method.is_credit
                    ? t("settings.payment.traits.credit")
                    : method.requires_reference
                      ? t("settings.payment.traits.reference")
                      : method.is_online
                        ? t("settings.payment.traits.online")
                        : t("settings.payment.traits.card")}
              </p>
            </div>

            {busy ? (
              <Loader2
                className="size-4 shrink-0 animate-spin text-faint"
                strokeWidth={2}
              />
            ) : (
              <ToggleSwitch
                checked={method.is_active}
                onChange={(next) => toggle(method, next)}
                label={
                  method.is_active
                    ? t("settings.payment.switch.off")
                    : t("settings.payment.switch.on")
                }
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
