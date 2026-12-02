import {
  Banknote,
  CreditCard,
  Globe,
  Landmark,
  Smartphone,
  Shuffle,
  type LucideIcon,
} from "lucide-react";

const methodIcons: Record<string, LucideIcon> = {
  Cash: Banknote,
  Card: CreditCard,
  "Bank Transfer": Landmark,
  Mobile: Smartphone,
  Online: Globe,
  Mixed: Shuffle,
};

type MethodCellProps = {
  method: string;
};

export function MethodCell({ method }: MethodCellProps) {
  const Icon = methodIcons[method] ?? Banknote;

  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-[12.5px] text-body">
      <Icon className="size-3.5 shrink-0 text-faint" strokeWidth={1.9} />
      {method}
    </span>
  );
}
