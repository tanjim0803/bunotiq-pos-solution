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
 * **Nothing here is switched.** The tenders are the shop's
 * configuration and the server does not expose a way to change them —
 * there is no `PATCH /payment-methods/{id}` route, even though
 * api-contracts §12 names one. So the screen shows what the till
 * accepts, and the toggles are gone rather than decorative. A toggle
 * that cannot be turned off is a lie about the shop's configuration.
 */

import {
  Banknote,
  CreditCard,
  Landmark,
  Smartphone,
  Wallet,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { IconTile } from "@/components/inventory/icon-tile";
import { useMessages } from "@/components/offline/message-provider";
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

export function PaymentMethods({ methods }: { methods: PaymentMethod[] }) {
  const { t } = useMessages();

  return (
    <div className="flex flex-col gap-2.5">
      {methods.map((method) => {
        const Icon = ICONS[method.code] ?? Wallet;

        return (
          <div
            key={method.id}
            className="flex items-center gap-3.5 rounded-lg border border-line bg-panel-raised p-3"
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
          </div>
        );
      })}
    </div>
  );
}
