"use client";

/**
 * The batches page.
 *
 * **A batch belongs to a medicine.** The server serves the batches of
 * one medicine at a time — `GET /medicines/{id}/batches` — and there
 * is no "all batches" endpoint. So the page asks which medicine first,
 * and the medicine list comes from the API.
 *
 * The old page showed ten fake batches with invented suppliers,
 * quantities and prices, and its expiry column printed "Expired" under
 * **every** row whatever the date.
 *
 * The batch carries three money-and-quantity fields and they are
 * **strings** from the server: `quantity_available`, `unit_cost` and
 * `mrp`. The page formats them and never recomputes them.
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
import { listMedicines, listMedicineBatches, type Batch, type Medicine } from "@/lib/api/catalogue";
import { formatCurrency, formatDate, formatQuantity } from "@/lib/format";

export default function BatchesPage() {
  const { t, locale } = useMessages();

  const [medicineId, setMedicineId] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");

  const medicines = useResource<Medicine[]>(
    () => listMedicines({ page_size: 100, sort: "name" }),
    [],
  );

  // The batches of the chosen medicine. The server answers with the
  // batches **expiry ascending**, so the soonest is first.
  const batches = useResource<Batch[]>(
    () =>
      medicineId ? listMedicineBatches(medicineId) : Promise.resolve([]),
    [medicineId],
  );

  const medicineOptions = useMemo(
    () => [
      { value: "", label: t("inventory.batches.selectMedicine") },
      ...(medicines.data ?? []).map((medicine) => ({
        value: medicine.id,
        label: `${medicine.name} (${medicine.medicine_code})`,
      })),
    ],
    [medicines.data, t],
  );

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = batches.data ?? [];
    if (!term) return all;

    return all.filter((batch) =>
      batch.batch_number.toLowerCase().includes(term),
    );
  }, [batches.data, query]);

  const statusOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.stock.allStatus") },
      { value: "active", label: t("common.active") },
      { value: "expired", label: t("inventory.expiry.expired") },
    ],
    [t],
  );

  const shown = useMemo(
    () =>
      status === "all"
        ? filtered
        : filtered.filter((batch) => batch.status === status),
    [filtered, status],
  );

  const columns: TableColumn<Batch>[] = [
    {
      header: t("inventory.batches.batchNo"),
      cell: (batch) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {batch.batch_number}
        </span>
      ),
    },
    {
      header: t("inventory.batches.expiry"),
      cell: (batch) => (
        <div className="whitespace-nowrap">
          <p className="text-[12.5px] text-body">
            {formatDate(batch.expiry_date, locale)}
          </p>
          {batch.is_expired ? (
            <p className="mt-0.5 text-[10.5px] text-negative">
              {t("inventory.expiry.expired")}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      header: t("inventory.batches.remaining"),
      align: "right",
      cell: (batch) => (
        <span className="text-[13px] whitespace-nowrap tabular-nums text-strong">
          {formatQuantity(batch.quantity_available, locale)}
        </span>
      ),
    },
    {
      header: t("common.price"),
      align: "right",
      cell: (batch) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(batch.mrp, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (batch) =>
        batch.is_expired ? (
          <StatusBadge tone="negative">
            {t("inventory.expiry.expired")}
          </StatusBadge>
        ) : batch.is_sellable ? (
          <StatusBadge tone="positive">{t("common.active")}</StatusBadge>
        ) : (
          <StatusBadge tone="warning">{batch.status}</StatusBadge>
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.batches.title")}
        description={t("inventory.batches.subtitle")}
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
          placeholder={t("inventory.batches.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("inventory.stock.allStatus")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="md:w-[140px]"
        />
      </Toolbar>

      <ResourceState
        loading={medicines.loading}
        error={medicines.error}
        empty={false}
        hasRows
        onRetry={medicines.reload}
      >
        <div className="rounded-lg border border-line bg-panel p-3">
          <Select
            ariaLabel={t("inventory.batches.selectMedicine")}
            options={medicineOptions}
            value={medicineId}
            onChange={setMedicineId}
          />
        </div>

        <div className="mt-4">
          <ResourceState
            loading={batches.loading && filtered.length === 0}
            error={batches.error}
            empty={shown.length === 0}
            hasRows={shown.length > 0}
            emptyMessage={
              medicineId
                ? t("inventory.batches.empty")
                : t("inventory.batches.selectMedicine")
            }
            onRetry={batches.reload}
          >
            <DataTable
              columns={columns}
              rows={shown}
              getRowKey={(batch) => batch.id}
              minWidth="min-w-[860px]"
              emptyMessage={t("inventory.batches.empty")}
            />
          </ResourceState>
        </div>
      </ResourceState>
    </div>
  );
}
