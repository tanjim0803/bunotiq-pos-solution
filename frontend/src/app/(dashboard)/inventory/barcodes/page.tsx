"use client";

import { useMemo, useState } from "react";
import {
  Check,
  Copy,
  CopyPlus,
  Download,
  Pencil,
  Plus,
  Printer,
  Trash2,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { Barcode } from "@/components/inventory/barcode";
import { RowMenu } from "@/components/inventory/row-menu";
import { cn } from "@/lib/utils";

type BarcodeItem = {
  code: string;
  name: string;
  sku: string;
  category: string;
  format: "EAN-13" | "CODE-128";
};

const initialBarcodes: BarcodeItem[] = [
  {
    code: "8901234567890",
    name: "Amoxicillin 500mg",
    sku: "MED-001",
    category: "Antibiotics",
    format: "EAN-13",
  },
  {
    code: "8901234567891",
    name: "Paracetamol 500mg",
    sku: "MED-002",
    category: "Analgesics",
    format: "EAN-13",
  },
  {
    code: "8901234567892",
    name: "Omeprazole 20mg",
    sku: "MED-003",
    category: "Gastrointestinal",
    format: "EAN-13",
  },
  {
    code: "8901234567893",
    name: "Metformin 500mg",
    sku: "MED-004",
    category: "Diabetes",
    format: "CODE-128",
  },
  {
    code: "8901234567894",
    name: "Amlodipine 5mg",
    sku: "MED-005",
    category: "Cardiovascular",
    format: "EAN-13",
  },
  {
    code: "8901234567895",
    name: "Cetirizine 10mg",
    sku: "MED-006",
    category: "Antihistamines",
    format: "CODE-128",
  },
  {
    code: "8901234567896",
    name: "Salbutamol Inhaler",
    sku: "MED-007",
    category: "Respiratory",
    format: "EAN-13",
  },
  {
    code: "8901234567897",
    name: "Vitamin D3 1000IU",
    sku: "MED-008",
    category: "Vitamins",
    format: "CODE-128",
  },
  {
    code: "8901234567898",
    name: "Ibuprofen 400mg",
    sku: "MED-009",
    category: "Analgesics",
    format: "EAN-13",
  },
  {
    code: "8901234567899",
    name: "Losartan 50mg",
    sku: "MED-010",
    category: "Cardiovascular",
    format: "CODE-128",
  },
];

function IconButton({
  label,
  icon: Icon,
  onClick,
  danger,
}: {
  label: string;
  icon: LucideIcon;
  onClick?: () => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className={cn(
        "grid size-7 place-items-center rounded-md transition-colors",
        danger
          ? "text-negative/75 hover:bg-negative/10 hover:text-negative"
          : "text-faint hover:bg-surface-hover hover:text-foreground"
      )}
    >
      <Icon className="size-[15px]" strokeWidth={1.8} />
    </button>
  );
}

export default function BarcodeManagementPage() {
  const [items, setItems] = useState(initialBarcodes);
  const [query, setQuery] = useState("");
  const [copied, setCopied] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return items;

    return items.filter(
      (item) =>
        item.name.toLowerCase().includes(term) ||
        item.sku.toLowerCase().includes(term) ||
        item.category.toLowerCase().includes(term) ||
        item.code.includes(term)
    );
  }, [items, query]);

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(code);
      window.setTimeout(() => {
        setCopied((current) => (current === code ? null : current));
      }, 1600);
    } catch {
      setCopied(null);
    }
  }

  function duplicateItem(item: BarcodeItem) {
    setItems((current) => {
      const nextNumber = 90 + current.length;
      return [
        ...current,
        {
          ...item,
          code: `89012345678${nextNumber}`,
          name: `${item.name} (copy)`,
        },
      ];
    });
  }

  function removeItem(code: string) {
    setItems((current) => current.filter((item) => item.code !== code));
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Barcode Management"
        description={`Generate, print, and manage medicine barcodes (${items.length} barcodes)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export All
            </ActionButton>
            <ActionButton
              variant="outline"
              onClick={() => window.print()}
            >
              <Printer className="size-4" strokeWidth={1.9} />
              Print Selected
            </ActionButton>
            <ActionButton variant="primary">
              <Plus className="size-4" strokeWidth={2.2} />
              Generate Barcode
            </ActionButton>
          </>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search by name, barcode, or SKU..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint">
          No barcodes match your search.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item, index) => (
            <article
              key={item.code}
              className="dash-in rounded-xl border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong"
              style={{ animationDelay: `${40 + index * 25}ms` }}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="truncate text-[14px] font-semibold tracking-tight text-strong">
                    {item.name}
                  </h2>
                  <p className="mt-0.5 truncate text-[11px] text-faint">
                    {item.sku} · {item.category}
                  </p>
                </div>
                <RowMenu label={item.name} />
              </div>

              <Barcode value={item.code} className="mt-4" />

              <div className="mt-4 flex items-center justify-between gap-2">
                <span className="text-[11.5px] text-subtle">
                  {item.format}
                </span>
                <div className="flex items-center gap-0.5">
                  <IconButton
                    label={copied === item.code ? "Copied" : "Copy barcode"}
                    icon={copied === item.code ? Check : Copy}
                    onClick={() => copyCode(item.code)}
                  />
                  <IconButton
                    label="Duplicate barcode"
                    icon={CopyPlus}
                    onClick={() => duplicateItem(item)}
                  />
                  <IconButton label="Edit barcode" icon={Pencil} />
                  <IconButton
                    label="Delete barcode"
                    icon={Trash2}
                    onClick={() => removeItem(item.code)}
                    danger
                  />
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
