"use client";

/**
 * The payment method cell.
 *
 * **The key is the API's code, not a display string.** The server's
 * payment methods are `cash`, `card`, `mobile_banking`, `bank_transfer`
 * and `store_credit`; a sale can also be tendered `mixed`. The old cell
 * keyed on the display strings — `"Bank Transfer"`, `"Mobile"`,
 * `"Online"` — so a method the server called `mobile_banking` fell
 * through to the default icon and showed the raw code as its label.
 *
 * The label is the server's code, translated. A code the catalogue does
 * not know falls back to the code itself, which is honest: an
 * untranslated method should not be hidden behind a wrong name.
 */

import {
  Banknote,
  CreditCard,
  Landmark,
  type LucideIcon,
  Smartphone,
  Shuffle,
  Ticket,
} from "lucide-react";
import { useMessages } from "@/components/offline/message-provider";

const methodIcons: Record<string, LucideIcon> = {
  cash: Banknote,
  card: CreditCard,
  mobile_banking: Smartphone,
  bank_transfer: Landmark,
  store_credit: Ticket,
  mixed: Shuffle,
};

/** The catalogue key for each method's label. */
const methodLabelKeys: Record<string, string> = {
  cash: "common.cash",
  card: "common.card",
  mobile_banking: "common.mobileBanking",
  bank_transfer: "common.bankTransfer",
  store_credit: "common.storeCredit",
  mixed: "common.mixed",
};

type MethodCellProps = {
  /** The API's payment-method code. */
  method: string | null;
};

export function MethodCell({ method }: MethodCellProps) {
  const { t } = useMessages();

  if (!method) {
    return (
      <span className="inline-flex items-center gap-2 whitespace-nowrap text-[12.5px] text-faint">
        —
      </span>
    );
  }

  const Icon = methodIcons[method] ?? Banknote;
  const labelKey = methodLabelKeys[method];

  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-[12.5px] text-body">
      <Icon className="size-3.5 shrink-0 text-faint" strokeWidth={1.9} />
      {labelKey ? t(labelKey) : method}
    </span>
  );
}
