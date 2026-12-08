"use client";

/**
 * The stock levels page.
 *
 * **The row is a (batch, location) pair, not a medicine.** The same
 * medicine appears once per batch and once per location, and that is
 * the truth of a shelf: the same box is not "78 tablets", it is 40
 * tablets in Shelf A and 38 in Shelf C.
 *
 * **Three figures, not one.** On-hand, reserved and available are
 * separate columns. The available figure is the sellable one — on-hand
 * minus reserved — and it is the one the badge is judged by. The old
 * page showed an "available" column computed from nothing and a
 * "reorder" column the server never sent (F-32).
 *
 * The **status filter is the server's**, and the server implements all
 * three statuses — `in_stock`, `low` and `out_of_stock`. `low` is the
 * medicine at or below its reorder level, and the filter returns the
 * **rows** of such a medicine: this list is a shelf, not a summary, so
 * one low medicine in two locations gives two rows. An unrecognised
 * value is a `422` rather than a filter that quietly returns
 * everything.
 */

import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listStock, type StockLevel } from "@/lib/api/stock";
import { formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

type StockStatus = "In Stock" | "Out Of-Stock";

function getStatus(row: StockLevel): StockStatus {
  return Number(row.quantity_available) > 0 ? "In Stock" : "Out Of-Stock";
}

export default function StockLevelsPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const stock = useResource<StockLevel[]>(
    () =>
      listStock({
        stock_status:
          status === "all" ? undefined : (status as "in_stock" | "low" | "out_of_stock"),
        page_size: 100,
      }),
    [status],
  );

  // The stock list has no `search` parameter, so the search here is
  // over the rows the server sent.
  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = stock.data ?? [];
    if (!term) return all;

    return all.filter(
      (row) =>
        row.medicine.name.toLowerCase().includes(term) ||
        row.medicine.medicine_code.toLowerCase().includes(term) ||
        row.batch.batch_number.toLowerCase().includes(term) ||
        row.location.name.toLowerCase().includes(term),
    );
  }, [stock.data, query]);

  const statusOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.stock.allStatus") },
      { value: "in_stock", label: t("inventory.medicines.inStock") },
      { value: "low", label: t("inventory.medicines.lowStock") },
      { value: "out_of_stock", label: t("inventory.medicines.outOfStock") },
    ],
    [t],
  );

  const columns: TableColumn<StockLevel>[] = [
    {
      header: t("inventory.medicines.modal.name"),
      cell: (row) => (
        <div className="min-w-0">
          <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
            {row.medicine.name}
          </p>
          <p className="mt-0.5 text-[11px] text-faint">
            {row.medicine.medicine_code}
          </p>
        </div>
      ),
    },
    {
      header: t("inventory.stock.batch"),
      cell: (row) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {row.batch.batch_number}
        </span>
      ),
    },
    {
      header: t("inventory.stock.location"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {row.location.name}
        </span>
      ),
    },
    {
      header: t("inventory.stock.onHand"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] text-body tabular-nums">
          {formatQuantity(row.quantity_on_hand, locale)}
        </span>
      ),
    },
    {
      header: t("inventory.stock.reserved"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] text-subtle tabular-nums">
          {formatQuantity(row.quantity_reserved, locale)}
        </span>
      ),
    },
    {
      header: t("inventory.stock.available"),
      align: "right",
      cell: (row) => {
        const current = getStatus(row);
        return (
          <span
            className={cn(
              "text-[13px] font-semibold tabular-nums",
              current === "Out Of-Stock" ? "text-negative" : "text-strong",
            )}
          >
            {formatQuantity(row.quantity_available, locale)}
          </span>
        );
      },
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (row) =>
        getStatus(row) === "In Stock" ? (
          <StatusBadge tone="positive">
            {t("inventory.medicines.inStock")}
          </StatusBadge>
        ) : (
          <StatusBadge tone="negative">
            {t("inventory.medicines.outOfStock")}
          </StatusBadge>
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.stock.title")}
        description={t("inventory.stock.subtitle")}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            {t("inventory.medicines.export")}
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("inventory.stock.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("inventory.stock.allStatus")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="md:w-[150px]"
        />
      </Toolbar>

      <ResourceState
        loading={stock.loading && filtered.length === 0}
        error={stock.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.stock.empty")}
        onRetry={stock.reload}
      >
        <DataTable
          columns={columns}
          rows={filtered}
          getRowKey={(row) => row.id}
          minWidth="min-w-[980px]"
          emptyMessage={t("inventory.stock.empty")}
        />
      </ResourceState>
    </div>
  );
}
