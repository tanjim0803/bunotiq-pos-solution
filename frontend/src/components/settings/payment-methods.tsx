"use client";

import { useState } from "react";
import {
  Banknote,
  CreditCard,
  Landmark,
  Smartphone,
  Wallet,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { IconTile } from "@/components/inventory/icon-tile";
import { ToggleSwitch } from "@/components/ui/toggle-switch";

type PaymentMethod = {
  id: string;
  title: string;
  description: string;
  icon: LucideIcon;
  enabled: boolean;
};

const initialMethods: PaymentMethod[] = [
  {
    id: "cash",
    title: "Cash",
    description: "Accept cash payments at the counter",
    icon: Banknote,
    enabled: true,
  },
  {
    id: "card",
    title: "Card (Visa/Mastercard)",
    description: "Accept credit and debit card payments",
    icon: CreditCard,
    enabled: true,
  },
  {
    id: "mobile",
    title: "Mobile Payments",
    description: "Apple Pay, Google Pay, and other mobile wallets",
    icon: Smartphone,
    enabled: true,
  },
  {
    id: "bank",
    title: "Bank Transfer",
    description: "Accept direct bank transfers",
    icon: Landmark,
    enabled: true,
  },
  {
    id: "store-credit",
    title: "Store Credit",
    description: "Allow customers to use store credit balance",
    icon: Wallet,
    enabled: true,
  },
];

export function PaymentMethods() {
  const [methods, setMethods] = useState(initialMethods);

  function toggle(id: string, enabled: boolean) {
    setMethods((current) =>
      current.map((method) =>
        method.id === id ? { ...method, enabled } : method
      )
    );
  }

  return (
    <div className="flex flex-col gap-2.5">
      {methods.map((method) => (
        <div
          key={method.id}
          className="flex items-center gap-3.5 rounded-lg border border-line bg-panel-raised p-3"
        >
          <IconTile icon={method.icon} tone="brand" size="md" />
          <div className="min-w-0 flex-1">
            <p className="text-[13.5px] font-medium text-strong">
              {method.title}
            </p>
            <p className="mt-0.5 text-[12px] text-muted-foreground">
              {method.description}
            </p>
          </div>
          <ToggleSwitch
            checked={method.enabled}
            onChange={(checked) => toggle(method.id, checked)}
            label={method.title}
          />
        </div>
      ))}
    </div>
  );
}
