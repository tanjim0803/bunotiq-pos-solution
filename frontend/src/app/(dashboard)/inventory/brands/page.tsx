"use client";

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { iconTones, type IconTone } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddBrandModal } from "@/components/inventory/add-brand-modal";
import { cn } from "@/lib/utils";

type Brand = {
  name: string;
  initials: string;
  manufacturer: string;
  medicines: number;
  tone: IconTone;
};

const brands: Brand[] = [
  {
    name: "PharmaCorp",
    initials: "PC",
    manufacturer: "PharmaCorp International",
    medicines: 85,
    tone: "blue",
  },
  {
    name: "HealthFirst",
    initials: "HF",
    manufacturer: "HealthFirst Laboratories",
    medicines: 72,
    tone: "green",
  },
  {
    name: "MediCare",
    initials: "MC",
    manufacturer: "MediCare Pharmaceuticals",
    medicines: 58,
    tone: "rose",
  },
  {
    name: "GlobalMed",
    initials: "GM",
    manufacturer: "GlobalMed Distribution",
    medicines: 64,
    tone: "cyan",
  },
  {
    name: "NutriPharm",
    initials: "NP",
    manufacturer: "NutriPharm Supplements",
    medicines: 45,
    tone: "orange",
  },
  {
    name: "BioGenix",
    initials: "BG",
    manufacturer: "BioGenix Laboratories",
    medicines: 32,
    tone: "violet",
  },
];

const columns: TableColumn<Brand>[] = [
  {
    header: "Brand",
    cell: (brand) => (
      <div className="flex items-center gap-3">
        <span
          className={cn(
            "grid size-9 shrink-0 place-items-center rounded-[9px] text-[10.5px] font-semibold tracking-wide ring-1 ring-black/[0.04] ring-inset",
            iconTones[brand.tone]
          )}
        >
          {brand.initials}
        </span>
        <span className="text-[13px] font-medium whitespace-nowrap text-strong">
          {brand.name}
        </span>
      </div>
    ),
  },
  {
    header: "Manufacturer",
    cell: (brand) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {brand.manufacturer}
      </span>
    ),
  },
  {
    header: "Medicines",
    cell: (brand) => (
      <StatusBadge tone="brand" className="min-w-[40px] tabular-nums">
        {brand.medicines}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (brand) => <RowMenu label={brand.name} />,
  },
];

export default function BrandsPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return brands;

    return brands.filter(
      (brand) =>
        brand.name.toLowerCase().includes(term) ||
        brand.manufacturer.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Brands"
        description={`Manage medicine brands (${brands.length} brands)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Brand
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search brands..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(brand) => brand.name}
        minWidth="min-w-[780px]"
        emptyMessage="No brands match your search."
      />

      <AddBrandModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
