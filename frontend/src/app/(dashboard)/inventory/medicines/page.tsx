"use client";

import { useMemo, useState } from "react";
import {
  Download,
  Pill,
  Plus,
  SlidersHorizontal,
} from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { Pagination } from "@/components/inventory/pagination";
import { AddMedicineModal } from "@/components/inventory/add-medicine-modal";
import { cn } from "@/lib/utils";

type Medicine = {
  sku: string;
  name: string;
  generic: string;
  category: string;
  stock: number;
  unit: string;
  price: number;
  tone: IconTone;
};

const medicines: Medicine[] = [
  {
    sku: "MED-001",
    name: "Amoxicillin 500mg",
    generic: "Amoxicillin",
    category: "Antibiotics",
    stock: 156,
    unit: "capsules",
    price: 12.99,
    tone: "blue",
  },
  {
    sku: "MED-002",
    name: "Paracetamol 500mg",
    generic: "Acetaminophen",
    category: "Analgesics",
    stock: 420,
    unit: "tablets",
    price: 5.99,
    tone: "rose",
  },
  {
    sku: "MED-003",
    name: "Omeprazole 20mg",
    generic: "Omeprazole",
    category: "Gastrointestinal",
    stock: 89,
    unit: "capsules",
    price: 18.5,
    tone: "green",
  },
  {
    sku: "MED-004",
    name: "Metformin 500mg",
    generic: "Metformin HCl",
    category: "Diabetes",
    stock: 45,
    unit: "tablets",
    price: 15.99,
    tone: "orange",
  },
  {
    sku: "MED-005",
    name: "Amlodipine 5mg",
    generic: "Amlodipine Besylate",
    category: "Cardiovascular",
    stock: 78,
    unit: "tablets",
    price: 19.99,
    tone: "pink",
  },
  {
    sku: "MED-006",
    name: "Cetirizine 10mg",
    generic: "Cetirizine HCl",
    category: "Antihistamines",
    stock: 210,
    unit: "tablets",
    price: 7.99,
    tone: "amber",
  },
  {
    sku: "MED-007",
    name: "Salbutamol Inhaler",
    generic: "Salbutamol",
    category: "Respiratory",
    stock: 34,
    unit: "inhalers",
    price: 38.99,
    tone: "cyan",
  },
  {
    sku: "MED-008",
    name: "Vitamin D3 1000IU",
    generic: "Cholecalciferol",
    category: "Vitamins",
    stock: 167,
    unit: "capsules",
    price: 9.99,
    tone: "orange",
  },
  {
    sku: "MED-009",
    name: "Ciprofloxacin 500mg",
    generic: "Ciprofloxacin",
    category: "Antibiotics",
    stock: 0,
    unit: "tablets",
    price: 14.99,
    tone: "blue",
  },
  {
    sku: "MED-010",
    name: "Ibuprofen 400mg",
    generic: "Ibuprofen",
    category: "Analgesics",
    stock: 67,
    unit: "tablets",
    price: 6.99,
    tone: "orange",
  },
  {
    sku: "MED-011",
    name: "Amoxicillin 250mg",
    generic: "Amoxicillin",
    category: "Antibiotics",
    stock: 45,
    unit: "capsules",
    price: 9.99,
    tone: "blue",
  },
  {
    sku: "MED-012",
    name: "Paracetamol Syrup",
    generic: "Acetaminophen",
    category: "Analgesics",
    stock: 0,
    unit: "bottles",
    price: 8.5,
    tone: "rose",
  },
  {
    sku: "MED-013",
    name: "Losartan 50mg",
    generic: "Losartan Potassium",
    category: "Cardiovascular",
    stock: 8,
    unit: "tablets",
    price: 11.25,
    tone: "violet",
  },
  {
    sku: "MED-014",
    name: "Azithromycin 250mg",
    generic: "Azithromycin",
    category: "Antibiotics",
    stock: 3,
    unit: "tablets",
    price: 16.4,
    tone: "cyan",
  },
  {
    sku: "MED-015",
    name: "Cough Syrup DX",
    generic: "Dextromethorphan",
    category: "Respiratory",
    stock: 23,
    unit: "bottles",
    price: 7.2,
    tone: "green",
  },
  {
    sku: "MED-016",
    name: "Vitamin B Complex",
    generic: "B-Complex",
    category: "Vitamins",
    stock: 89,
    unit: "capsules",
    price: 10.5,
    tone: "amber",
  },
  {
    sku: "MED-017",
    name: "Omeprazole 10mg",
    generic: "Omeprazole",
    category: "Gastrointestinal",
    stock: 67,
    unit: "capsules",
    price: 12.99,
    tone: "green",
  },
  {
    sku: "MED-018",
    name: "Metformin 250mg",
    generic: "Metformin HCl",
    category: "Diabetes",
    stock: 55,
    unit: "tablets",
    price: 13.5,
    tone: "orange",
  },
  {
    sku: "MED-019",
    name: "Ibuprofen 200mg",
    generic: "Ibuprofen",
    category: "Analgesics",
    stock: 120,
    unit: "tablets",
    price: 4.99,
    tone: "rose",
  },
  {
    sku: "MED-020",
    name: "Aspirin 75mg",
    generic: "Acetylsalicylic Acid",
    category: "Cardiovascular",
    stock: 0,
    unit: "tablets",
    price: 3.99,
    tone: "violet",
  },
];

const PAGE_SIZE = 10;

const categoryOptions = [
  { value: "all", label: "All Categories" },
  ...Array.from(new Set(medicines.map((item) => item.category)))
    .sort()
    .map((category) => ({ value: category, label: category })),
];

const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "in", label: "In Stock" },
  { value: "out", label: "Out of Stock" },
];

const columns: TableColumn<Medicine>[] = [
  {
    header: "Medicine",
    cell: (medicine) => (
      <div className="flex items-center gap-3">
        <IconTile icon={Pill} tone={medicine.tone} />
        <div className="min-w-0">
          <p className="truncate text-[13px] font-medium text-strong">
            {medicine.name}
          </p>
          <p className="mt-0.5 truncate text-[11px] text-faint">
            {medicine.generic}
          </p>
        </div>
      </div>
    ),
  },
  {
    header: "SKU",
    cell: (medicine) => (
      <span className="text-[12px] whitespace-nowrap text-faint">
        {medicine.sku}
      </span>
    ),
  },
  {
    header: "Category",
    cell: (medicine) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {medicine.category}
      </span>
    ),
  },
  {
    header: "Stock",
    align: "right",
    cell: (medicine) => {
      const out = medicine.stock === 0;
      return (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            out ? "text-negative" : "text-strong"
          )}
        >
          {medicine.stock}{" "}
          <span
            className={cn(
              "text-[12px] font-normal",
              out ? "text-negative" : "text-subtle"
            )}
          >
            {medicine.unit}
          </span>
        </span>
      );
    },
  },
  {
    header: "Price",
    cell: (medicine) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
        ${medicine.price.toFixed(2)}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (medicine) =>
      medicine.stock === 0 ? (
        <StatusBadge tone="negative">Out of Stock</StatusBadge>
      ) : (
        <StatusBadge tone="positive">In Stock</StatusBadge>
      ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (medicine) => <RowMenu label={medicine.name} />,
  },
];

export default function MedicinesPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return medicines.filter((medicine) => {
      const matchesQuery =
        term.length === 0 ||
        medicine.name.toLowerCase().includes(term) ||
        medicine.generic.toLowerCase().includes(term) ||
        medicine.sku.toLowerCase().includes(term);

      const matchesStatus =
        status === "all" ||
        (status === "out" ? medicine.stock === 0 : medicine.stock > 0);

      const matchesCategory =
        category === "all" || medicine.category === category;

      return matchesQuery && matchesStatus && matchesCategory;
    });
  }, [query, status, category]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
  const to = Math.min(currentPage * PAGE_SIZE, filtered.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Medicines"
        description={`Manage your medicine inventory (${medicines.length} products)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Medicine
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <SearchField
            className="flex-1"
            placeholder="Search by name, generic name, SKU, or barcode..."
            value={query}
            onChange={setQuery}
          />
          <div className="flex items-center gap-2">
            <ActionButton
              variant={filtersOpen ? "primary" : "outline"}
              onClick={() => setFiltersOpen((open) => !open)}
              aria-expanded={filtersOpen}
            >
              <SlidersHorizontal className="size-4" strokeWidth={1.9} />
              Filters
            </ActionButton>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
          </div>
        </div>

        {filtersOpen ? (
          <div className="dash-in flex flex-wrap items-center gap-2 border-t border-line-soft pt-3">
            <Select
              ariaLabel="Filter by category"
              options={categoryOptions}
              value={category}
              onChange={(value) => {
                setCategory(value);
                setPage(1);
              }}
            />
            <Select
              ariaLabel="Filter by stock status"
              options={statusOptions}
              value={status}
              onChange={(value) => {
                setStatus(value);
                setPage(1);
              }}
            />
            <button
              type="button"
              onClick={() => {
                setCategory("all");
                setStatus("all");
                setQuery("");
                setPage(1);
              }}
              className="h-11 rounded-lg px-3 text-[12.5px] font-medium text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              Reset
            </button>
          </div>
        ) : null}
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(medicine) => medicine.sku}
        minWidth="min-w-[1000px]"
        emptyMessage="No medicines match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length} medicines`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <AddMedicineModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
