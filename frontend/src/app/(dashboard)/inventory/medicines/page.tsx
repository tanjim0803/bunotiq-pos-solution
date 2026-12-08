"use client";

/**
 * The medicines page.
 *
 * The list comes from `GET /medicines`, and the **filters are the
 * server's**. The search term, the category and the stock status are
 * query parameters, so the filtering happens where the data is — the
 * page does not hold twenty rows and filter them itself.
 *
 * The old page held twenty hardcoded medicines with float prices and
 * invented stock figures (defect #20 and the money discipline in
 * `lib/format`). Now the price and the stock are the server's strings,
 * formatted for reading and never recomputed.
 *
 * The stock column shows the medicine's `total_available` — the sum
 * across every location and batch. There is no "in stock" flag to
 * guess: `total_available` of zero is out of stock, and the badge says
 * so.
 */

import { useMemo, useState } from "react";
import { Download, Pill, Plus, SlidersHorizontal } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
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
import { ResourceState } from "@/components/ui/resource-state";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  deleteMedicine,
  listCategories,
  listMedicines,
  type Category,
  type Medicine,
} from "@/lib/api/catalogue";
import { formatCurrency, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 25;

/** The tone a medicine's tile wears, derived from its own id. */
function toneFor(id: string): IconTone {
  const tones: IconTone[] = ["blue", "rose", "green", "orange", "violet", "amber"];
  let sum = 0;
  for (const character of id) sum += character.charCodeAt(0);
  return tones[sum % tones.length];
}

/** Whether the medicine has any stock at all. */
function isOutOfStock(medicine: Medicine): boolean {
  const available = medicine.total_available;
  if (available === null) return false;
  return Number(available) <= 0;
}

export default function MedicinesPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [pendingDelete, setPendingDelete] = useState<Medicine | null>(null);

  // The filters go to the server. The category list is the complete
  // set, so the dropdown never offers a subset of the vocabulary.
  const categories = useResource<Category[]>(() => listCategories(), []);

  const medicines = useResource<Medicine[]>(
    () =>
      listMedicines({
        search: query.trim() || undefined,
        category_id: category === "all" ? undefined : category,
        stock_status:
          status === "all" ? undefined : (status as "in_stock" | "low" | "out_of_stock"),
        page,
        page_size: PAGE_SIZE,
      }),
    [query, category, status, page],
  );

  const categoryOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.medicines.allCategories") },
      ...(categories.data ?? []).map((item) => ({
        value: item.id,
        label: item.name,
      })),
    ],
    [categories.data, t],
  );

  const statusOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.medicines.allStatus") },
      { value: "in_stock", label: t("inventory.medicines.inStock") },
      { value: "low", label: t("inventory.medicines.lowStock") },
      { value: "out_of_stock", label: t("inventory.medicines.outOfStock") },
    ],
    [t],
  );

  const rows = medicines.data ?? [];

  const columns: TableColumn<Medicine>[] = [
    {
      header: t("inventory.medicines.modal.name"),
      cell: (medicine) => (
        <div className="flex items-center gap-3">
          <IconTile icon={Pill} tone={toneFor(medicine.id)} />
          <div className="min-w-0">
            <p className="truncate text-[13px] font-medium text-strong">
              {medicine.name}
            </p>
            <p className="mt-0.5 truncate text-[11px] text-faint">
              {medicine.generic_name ?? medicine.medicine_code}
            </p>
          </div>
        </div>
      ),
    },
    {
      header: t("inventory.medicines.sku"),
      cell: (medicine) => (
        <span className="text-[12px] whitespace-nowrap text-faint">
          {medicine.medicine_code}
        </span>
      ),
    },
    {
      header: t("inventory.medicines.category"),
      cell: (medicine) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {medicine.category?.name ?? "—"}
        </span>
      ),
    },
    {
      header: t("inventory.medicines.stock"),
      align: "right",
      cell: (medicine) => {
        const out = isOutOfStock(medicine);
        const available = medicine.total_available;
        return (
          <span
            className={cn(
              "text-[13px] font-semibold whitespace-nowrap tabular-nums",
              out ? "text-negative" : "text-strong",
            )}
          >
            {available === null ? "—" : formatQuantity(available, locale)}
            <span
              className={cn(
                "text-[12px] font-normal",
                out ? "text-negative" : "text-subtle",
              )}
            >
              {" "}
              {medicine.sale_unit?.name ?? ""}
            </span>
          </span>
        );
      },
    },
    {
      header: t("inventory.medicines.price"),
      cell: (medicine) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(medicine.default_selling_price, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (medicine) =>
        isOutOfStock(medicine) ? (
          <StatusBadge tone="negative">
            {t("inventory.medicines.outOfStock")}
          </StatusBadge>
        ) : (
          <StatusBadge tone="positive">
            {t("inventory.medicines.inStock")}
          </StatusBadge>
        ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (medicine) => (
        <RowMenu
          label={medicine.name}
          actions={[
            {
              label: t("inventory.delete"),
              destructive: true,
              onSelect: () => setPendingDelete(medicine),
            },
          ]}
        />
      ),
    },
  ];

  async function remove(medicine: Medicine) {
    await deleteMedicine(medicine.id);
    medicines.reload();
  }

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const from = rows.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
  const to = Math.min(currentPage * PAGE_SIZE, rows.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.medicines.title")}
        description={t("inventory.medicines.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("inventory.medicines.add")}
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <SearchField
            className="flex-1"
            placeholder={t("inventory.medicines.searchPlaceholder")}
            value={query}
            onChange={(value) => {
              setQuery(value);
              setPage(1);
            }}
            ariaLabel={t("common.search")}
          />
          <div className="flex items-center gap-2">
            <ActionButton
              variant={filtersOpen ? "primary" : "outline"}
              onClick={() => setFiltersOpen((open) => !open)}
              aria-expanded={filtersOpen}
            >
              <SlidersHorizontal className="size-4" strokeWidth={1.9} />
              {t("inventory.medicines.filters")}
            </ActionButton>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("inventory.medicines.export")}
            </ActionButton>
          </div>
        </div>

        {filtersOpen ? (
          <div className="flex flex-wrap items-center gap-2 border-t border-line-soft pt-3">
            <Select
              ariaLabel={t("inventory.medicines.category")}
              options={categoryOptions}
              value={category}
              onChange={(value) => {
                setCategory(value);
                setPage(1);
              }}
            />
            <Select
              ariaLabel={t("inventory.medicines.allStatus")}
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
              className="h-11 rounded-md px-3 text-[12.5px] font-medium text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              {t("inventory.medicines.reset")}
            </button>
          </div>
        ) : null}
      </Toolbar>

      <ResourceState
        loading={medicines.loading && rows.length === 0}
        error={medicines.error}
        empty={rows.length === 0}
        hasRows={rows.length > 0}
        emptyMessage={t("inventory.medicines.empty")}
        onRetry={medicines.reload}
      >
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(medicine) => medicine.id}
          minWidth="min-w-[1000px]"
          emptyMessage={t("inventory.medicines.empty")}
          footer={
            <Pagination
              summary={`${from}–${to} · ${rows.length}`}
              page={currentPage}
              totalPages={totalPages}
              onPageChange={setPage}
            />
          }
        />
      </ResourceState>

      <AddMedicineModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={medicines.reload}
      />

      <ConfirmDialog
        open={pendingDelete !== null}
        onClose={() => setPendingDelete(null)}
        name={pendingDelete?.name ?? ""}
        onConfirm={async () => {
          if (!pendingDelete) return;
          await remove(pendingDelete);
        }}
      />
    </div>
  );
}
