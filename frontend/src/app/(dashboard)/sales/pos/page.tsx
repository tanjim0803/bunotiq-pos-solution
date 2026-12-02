"use client";

import { useMemo, useState } from "react";
import {
  ChevronDown,
  CreditCard,
  Minus,
  Pill,
  Plus,
  ReceiptText,
  ShoppingCart,
  UserRound,
} from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { IconTile } from "@/components/inventory/icon-tile";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  MedicineArt,
  type MedicineForm,
  type MedicineTone,
} from "@/components/sales/medicine-art";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";

type PosProduct = {
  id: string;
  name: string;
  shortName: string;
  generic: string;
  dose: string;
  form: string;
  kind: MedicineForm;
  category: string;
  price: number;
  stock: number;
  tone: MedicineTone;
};

const products: PosProduct[] = [
  {
    id: "amoxicillin-500",
    name: "Amoxicillin 500mg",
    shortName: "Amoxicillin",
    generic: "Capsules",
    dose: "500mg",
    form: "Capsules",
    kind: "capsule",
    category: "Antibiotics",
    price: 12.99,
    stock: 156,
    tone: "blue",
  },
  {
    id: "paracetamol-500",
    name: "Paracetamol 500mg",
    shortName: "Paracetamol",
    generic: "Tablets",
    dose: "500mg",
    form: "Tablets",
    kind: "tablet",
    category: "Analgesics",
    price: 5.99,
    stock: 420,
    tone: "rose",
  },
  {
    id: "omeprazole-20",
    name: "Omeprazole 20mg",
    shortName: "Omeprazole",
    generic: "Capsules",
    dose: "20mg",
    form: "Capsules",
    kind: "capsule",
    category: "Gastrointestinal",
    price: 18.5,
    stock: 89,
    tone: "green",
  },
  {
    id: "metformin-500",
    name: "Metformin 500mg",
    shortName: "Metformin",
    generic: "Tablets",
    dose: "500mg",
    form: "Tablets",
    kind: "tablet",
    category: "Diabetes",
    price: 15.99,
    stock: 45,
    tone: "orange",
  },
  {
    id: "amlodipine-5",
    name: "Amlodipine 5mg",
    shortName: "Amlodipine",
    generic: "Tablets",
    dose: "5mg",
    form: "Tablets",
    kind: "tablet",
    category: "Cardiovascular",
    price: 19.99,
    stock: 78,
    tone: "pink",
  },
  {
    id: "cetirizine-10",
    name: "Cetirizine 10mg",
    shortName: "Cetirizine",
    generic: "Tablets",
    dose: "10mg",
    form: "Tablets",
    kind: "tablet",
    category: "Antihistamines",
    price: 7.99,
    stock: 210,
    tone: "amber",
  },
  {
    id: "salbutamol-inhaler",
    name: "Salbutamol Inhaler",
    shortName: "Salbutamol",
    generic: "Inhaler",
    dose: "100mcg",
    form: "Inhaler",
    kind: "inhaler",
    category: "Respiratory",
    price: 38.99,
    stock: 34,
    tone: "cyan",
  },
  {
    id: "vitamin-d3-1000",
    name: "Vitamin D3 1000IU",
    shortName: "Vitamin D3",
    generic: "Softgels",
    dose: "1000IU",
    form: "Softgels",
    kind: "softgel",
    category: "Vitamins",
    price: 9.99,
    stock: 167,
    tone: "orange",
  },
  {
    id: "ibuprofen-400",
    name: "Ibuprofen 400mg",
    shortName: "Ibuprofen",
    generic: "Tablets",
    dose: "400mg",
    form: "Tablets",
    kind: "tablet",
    category: "Analgesics",
    price: 6.99,
    stock: 67,
    tone: "orange",
  },
  {
    id: "losartan-50",
    name: "Losartan 50mg",
    shortName: "Losartan",
    generic: "Tablets",
    dose: "50mg",
    form: "Tablets",
    kind: "tablet",
    category: "Cardiovascular",
    price: 17.5,
    stock: 8,
    tone: "violet",
  },
  {
    id: "pantoprazole-40",
    name: "Pantoprazole 40mg",
    shortName: "Pantoprazole",
    generic: "Capsules",
    dose: "40mg",
    form: "Capsules",
    kind: "capsule",
    category: "Gastrointestinal",
    price: 20.99,
    stock: 92,
    tone: "green",
  },
  {
    id: "vitamin-c-1000",
    name: "Vitamin C 1000mg",
    shortName: "Vitamin C",
    generic: "Tablets",
    dose: "1000mg",
    form: "Tablets",
    kind: "tablet",
    category: "Vitamins",
    price: 8.99,
    stock: 280,
    tone: "orange",
  },
  {
    id: "azithromycin-250",
    name: "Azithromycin 250mg",
    shortName: "Azithromycin",
    generic: "Tablets",
    dose: "250mg",
    form: "Tablets",
    kind: "tablet",
    category: "Antibiotics",
    price: 11.99,
    stock: 3,
    tone: "green",
  },
  {
    id: "montelukast-10",
    name: "Montelukast 10mg",
    shortName: "Montelukast",
    generic: "Tablets",
    dose: "10mg",
    form: "Tablets",
    kind: "tablet",
    category: "Respiratory",
    price: 21.5,
    stock: 55,
    tone: "cyan",
  },
  {
    id: "atorvastatin-20",
    name: "Atorvastatin 20mg",
    shortName: "Atorvastatin",
    generic: "Tablets",
    dose: "20mg",
    form: "Tablets",
    kind: "tablet",
    category: "Cardiovascular",
    price: 23.99,
    stock: 95,
    tone: "pink",
  },
  {
    id: "loratadine-10",
    name: "Loratadine 10mg",
    shortName: "Loratadine",
    generic: "Tablets",
    dose: "10mg",
    form: "Tablets",
    kind: "tablet",
    category: "Antihistamines",
    price: 8.5,
    stock: 135,
    tone: "violet",
  },
];

const categories = [
  "All",
  ...Array.from(new Set(products.map((product) => product.category))),
];

const customers = [
  "Walking Customer",
  "John Smith",
  "Emily Davis",
  "Robert Wilson",
  "Maria Garcia",
  "David Brown",
];

type CartLine = {
  id: string;
  qty: number;
};

const TAX_RATE = 0.1;

export default function PointOfSalePage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [customer, setCustomer] = useState(customers[0]);
  const [cart, setCart] = useState<CartLine[]>([]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return products.filter((product) => {
      const matchesQuery =
        term.length === 0 ||
        product.name.toLowerCase().includes(term) ||
        product.generic.toLowerCase().includes(term) ||
        product.category.toLowerCase().includes(term);

      const matchesCategory =
        category === "All" || product.category === category;

      return matchesQuery && matchesCategory;
    });
  }, [query, category]);

  const cartItems = useMemo(
    () =>
      cart.flatMap((line) => {
        const product = products.find((item) => item.id === line.id);
        return product ? [{ product, qty: line.qty }] : [];
      }),
    [cart]
  );

  const itemCount = cart.reduce((total, line) => total + line.qty, 0);
  const subtotal = cartItems.reduce(
    (total, item) => total + item.product.price * item.qty,
    0
  );
  const tax = subtotal * TAX_RATE;
  const total = subtotal + tax;

  function addToCart(product: PosProduct) {
    if (product.stock <= 0) return;

    setCart((current) => {
      const existing = current.find((line) => line.id === product.id);
      if (existing) {
        if (existing.qty >= product.stock) return current;
        return current.map((line) =>
          line.id === product.id ? { ...line, qty: line.qty + 1 } : line
        );
      }
      return [...current, { id: product.id, qty: 1 }];
    });
  }

  function changeQty(id: string, delta: number) {
    setCart((current) =>
      current.flatMap((line) => {
        if (line.id !== id) return [line];

        const product = products.find((item) => item.id === id);
        const nextQty = Math.min(
          line.qty + delta,
          product?.stock ?? line.qty + delta
        );

        return nextQty <= 0 ? [] : [{ ...line, qty: nextQty }];
      })
    );
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_360px] 2xl:grid-cols-[minmax(0,1fr)_380px]">
      <div className="min-w-0 space-y-4">
        <Toolbar className="p-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
            <div className="min-w-0 flex-1">
              <SearchField
                placeholder="Search medicines or scan a barcode…"
                value={query}
                onChange={setQuery}
              />
              <p className="mt-1.5 pl-1 text-[11px] text-faint">
                A USB barcode scanner sends the code straight into this field.
              </p>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-line-soft pt-3">
            {categories.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setCategory(item)}
                className={cn(
                  "h-8 shrink-0 rounded-sm border px-3 text-[12px] font-medium transition-colors",
                  category === item
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-transparent text-subtle hover:bg-surface-hover hover:text-foreground"
                )}
              >
                {item}
              </button>
            ))}
          </div>
        </Toolbar>

        {filtered.length === 0 ? (
          <div className="rounded-lg border border-line bg-panel px-5 py-16 text-center text-[13px] text-faint">
            No products match your search.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 2xl:grid-cols-4">
            {filtered.map((product) => {
              const low = product.stock <= 10;

              return (
                <button
                  key={product.id}
                  type="button"
                  onClick={() => addToCart(product)}
                  className="group flex flex-col overflow-hidden rounded-lg border border-line bg-panel text-left transition-[border-color,background-color] duration-200 hover:border-line-strong hover:bg-panel-raised focus-visible:ring-2 focus-visible:ring-ring/40 focus-visible:outline-none"
                >
                  <div className="relative h-[168px] w-full">
                    {low ? (
                      <span className="absolute top-2.5 left-2.5 z-10 inline-flex h-[20px] items-center rounded-sm border border-warning/40 bg-warning/15 px-2 text-[10.5px] font-semibold text-warning">
                        Low
                      </span>
                    ) : null}
                    <MedicineArt
                      tone={product.tone}
                      dose={product.dose}
                      name={product.shortName}
                      form={product.form}
                      kind={product.kind}
                    />
                  </div>

                  <div className="flex flex-1 flex-col p-3.5">
                    <h2 className="truncate text-[12.5px] font-semibold tracking-tight text-strong">
                      {product.name}
                    </h2>
                    <p className="mt-0.5 truncate text-[10.5px] text-faint">
                      {product.generic} · {product.category}
                    </p>
                    <div className="mt-auto flex items-end justify-between gap-2 pt-3">
                      <span className="text-[15px] leading-none font-semibold text-brand-strong tabular-nums">
                        {formatCurrency(product.price)}
                      </span>
                      <span
                        className={cn(
                          "text-[10px] whitespace-nowrap",
                          low ? "text-warning" : "text-faint"
                        )}
                      >
                        {product.stock} left
                      </span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <aside className="flex flex-col overflow-hidden rounded-lg border border-[#173b2a] bg-[#173b2a] text-[#eef3e6] dark:border-[#1f5c3a] dark:bg-[linear-gradient(160deg,#123a26,#0a2517)] xl:sticky xl:top-[80px] xl:h-[calc(100dvh-104px)]">
        <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-3.5">
          <span className="grid size-8 shrink-0 place-items-center rounded-sm bg-white/10 text-signal">
            <ShoppingCart className="size-[15px]" strokeWidth={1.9} />
          </span>
          <div className="min-w-0">
            <h2 className="text-[13.5px] font-semibold tracking-tight text-[#f3f7ec]">
              Current order
            </h2>
            <p className="text-[10.5px] text-[#a9bca6]" aria-live="polite">
              {itemCount} {itemCount === 1 ? "item" : "items"} in {cart.length}{" "}
              {cart.length === 1 ? "line" : "lines"}
            </p>
          </div>
        </div>

        <div className="border-b border-white/10 px-4 py-3">
          <label className="relative block">
            <span className="sr-only">Select customer</span>
            <UserRound
              className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-[#a9bca6]"
              strokeWidth={1.9}
            />
            <select
              value={customer}
              onChange={(event) => setCustomer(event.target.value)}
              className="h-10 w-full appearance-none rounded-md border border-white/15 bg-white/5 pr-8 pl-9 text-[12.5px] text-[#eef3e6] transition-colors hover:border-white/30 focus:border-signal/60 focus:ring-2 focus:ring-signal/15 focus:outline-none"
            >
              {customers.map((name) => (
                <option key={name} value={name} className="text-foreground">
                  {name}
                </option>
              ))}
            </select>
            <ChevronDown
              className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-[#a9bca6]"
              strokeWidth={2}
            />
          </label>
        </div>

        <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-4">
          {cartItems.length === 0 ? (
            <div className="flex h-full min-h-[220px] flex-col items-center justify-center px-4 text-center">
              <span className="grid size-11 place-items-center rounded-md bg-white/[0.06] text-[#a9bca6]">
                <ShoppingCart className="size-6" strokeWidth={1.6} />
              </span>
              <p className="mt-4 text-[13px] font-medium text-[#e7ece4]">
                No items yet
              </p>
              <p className="mt-1 max-w-[190px] text-[11.5px] leading-relaxed text-[#a9bca6]">
                Add a medicine from the shelf to start an order.
              </p>
            </div>
          ) : (
            <ul>
              {cartItems.map(({ product, qty }) => (
                <li
                  key={product.id}
                  className="flex items-center gap-2.5 border-b border-white/10 py-2.5 last:border-b-0"
                >
                  <IconTile icon={Pill} tone={product.tone} size="sm" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[12px] font-medium text-[#f3f7ec]">
                      {product.name}
                    </p>
                    <p className="text-[10.5px] text-[#a9bca6] tabular-nums">
                      {formatCurrency(product.price)} each
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center rounded-md border border-white/15 bg-white/5">
                    <button
                      type="button"
                      onClick={() => changeQty(product.id, -1)}
                      className="grid size-7 place-items-center rounded-l-sm text-[#c6d4c3] transition-colors hover:bg-white/10 hover:text-white"
                      aria-label={`Decrease ${product.name} quantity`}
                    >
                      <Minus className="size-3" strokeWidth={2.2} />
                    </button>
                    <span className="w-5 text-center text-[11px] font-medium text-[#eef3e6] tabular-nums">
                      {qty}
                    </span>
                    <button
                      type="button"
                      onClick={() => changeQty(product.id, 1)}
                      disabled={qty >= product.stock}
                      className="grid size-7 place-items-center rounded-r-sm text-[#c6d4c3] transition-colors hover:bg-white/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
                      aria-label={`Increase ${product.name} quantity`}
                    >
                      <Plus className="size-3" strokeWidth={2.2} />
                    </button>
                  </div>
                  <span className="w-[52px] shrink-0 text-right text-[11.5px] font-semibold text-[#f3f7ec] tabular-nums">
                    {formatCurrency(product.price * qty)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="mt-auto border-t border-white/10 p-4">
          <dl className="space-y-1.5">
            <div className="flex items-center justify-between text-[12px]">
              <dt className="text-[#a9bca6]">Subtotal</dt>
              <dd className="font-medium text-[#e7ece4] tabular-nums">
                {formatCurrency(subtotal)}
              </dd>
            </div>
            <div className="flex items-center justify-between text-[12px]">
              <dt className="text-[#a9bca6]">Tax (10%)</dt>
              <dd className="font-medium text-[#e7ece4] tabular-nums">
                {formatCurrency(tax)}
              </dd>
            </div>
            <div className="mt-2.5 flex items-center justify-between border-t border-white/10 pt-2.5">
              <dt className="text-[14.5px] font-semibold text-[#f3f7ec]">
                Total
              </dt>
              <dd className="text-[18px] leading-none font-semibold text-signal tabular-nums">
                {formatCurrency(total)}
              </dd>
            </div>
          </dl>

          <div className="mt-3.5 grid grid-cols-2 gap-2">
            <ActionButton
              variant="secondary"
              className="border-white/15 bg-white/5 text-[#eef3e6] hover:border-white/25 hover:bg-white/10 hover:text-white"
              onClick={() => {
                if (cart.length > 0) setCart([]);
              }}
            >
              <ReceiptText className="size-4" strokeWidth={1.9} />
              Receipt
            </ActionButton>
            <ActionButton
              variant="primary"
              className="border-signal bg-signal text-[#173b2a] hover:bg-signal/90"
              onClick={() => {
                if (cart.length > 0) setCart([]);
              }}
            >
              <CreditCard className="size-4" strokeWidth={1.9} />
              Pay {formatCurrency(total)}
            </ActionButton>
          </div>
        </div>
      </aside>
    </div>
  );
}
