"use client";

/**
 * The expiry page.
 *
 * **Two reads, because the server has two.** `GET /stock/expiring`
 * returns the batches that are *about* to expire — and only the ones
 * still marked `active`, because an expired batch has already been
 * written off. The batches that are **already expired** and still
 * holding stock come from `GET /stock?batch_status=expired`.
 *
 * The old page showed eight hardcoded rows, every one of them marked
 * "Expired" whatever its date, with a bucket column that was a literal
 * in a fixture. Now the buckets are computed from the server's
 * `days_remaining` and the expiry date itself.
 *
 * **Expiry is computed from the date, never stored.** The server says
 * so in the model, so the badge follows the date rather than a status
 * column that may disagree with it.
 */

import { useMemo, useState } from "react";
import { Ban, CircleAlert, Clock, Download, TriangleAlert } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import {
  SummaryCard,
  type SummaryTone,
} from "@/components/inventory/summary-card";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { listExpiringBatches, listStock, type ExpiringBatch } from "@/lib/api/stock";
import { formatDate, formatQuantity } from "@/lib/format";

type FilterKey = "all" | "expired" | "7" | "30" | "90";

/** One row of the expiry report, whichever read it came from. */
type ExpiryItem = {
  id: string;
  medicine: string;
  medicineCode: string;
  batch: string;
  expiry: string;
  quantity: string;
  /** Negative once the date has passed. */
  daysRemaining: number;
};

export default function ExpiryManagementPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterKey>("all");

  // The batches about to expire. The server counts the days against the
  // business date in Dhaka, and only the batches still marked active
  // are included.
  const expiring = useResource<ExpiringBatch[]>(
    () => listExpiringBatches({ within_days: 90, page_size: 100 }),
    [],
  );

  // The batches already expired that still hold stock. These are the
  // ones the expiring read leaves out.
  const expired = useResource(
    () =>
      listStock({
        batch_status: "expired",
        expiry_before: new Date().toISOString().slice(0, 10),
        page_size: 100,
      }),
    [],
  );

  const items = useMemo<ExpiryItem[]>(() => {
    const upcoming: ExpiryItem[] = (expiring.data ?? []).map((batch) => ({
      id: batch.id,
      medicine: batch.medicine.name,
      medicineCode: batch.medicine.medicine_code,
      batch: batch.batch_number,
      expiry: batch.expiry_date,
      quantity: batch.quantity_available,
      daysRemaining: batch.days_remaining,
    }));

    const written: ExpiryItem[] = (expired.data ?? []).map((row) => ({
      id: row.id,
      medicine: row.medicine.name,
      medicineCode: row.medicine.medicine_code,
      batch: row.batch.batch_number,
      expiry: row.batch.expiry_date,
      quantity: row.quantity_available,
      // The date has already passed, so the days are negative.
      daysRemaining: -daysUntil(row.batch.expiry_date),
    }));

    return [...written, ...upcoming];
  }, [expiring.data, expired.data]);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return items.filter((item) => {
      const matchesQuery =
        term.length === 0 ||
        item.medicine.toLowerCase().includes(term) ||
        item.batch.toLowerCase().includes(term);

      if (!matchesQuery) return false;

      if (filter === "all") return true;
      if (filter === "expired") return item.daysRemaining < 0;

      const window = Number(filter);
      return item.daysRemaining >= 0 && item.daysRemaining <= window;
    });
  }, [items, query, filter]);

  const counts = useMemo(() => {
    const within = (days: number) =>
      items.filter(
        (item) => item.daysRemaining >= 0 && item.daysRemaining <= days,
      ).length;

    return {
      all: items.length,
      expired: items.filter((item) => item.daysRemaining < 0).length,
      seven: within(7),
      thirty: within(30),
      ninety: within(90),
    };
  }, [items]);

  const summary: {
    key: FilterKey;
    label: string;
    icon: LucideIcon;
    tone: SummaryTone;
    value: number;
  }[] = [
    { key: "all", label: t("inventory.expiry.all"), icon: Clock, tone: "brand", value: counts.all },
    { key: "expired", label: t("inventory.expiry.expired"), icon: Ban, tone: "negative", value: counts.expired },
    { key: "7", label: t("inventory.expiry.within7"), icon: TriangleAlert, tone: "negative", value: counts.seven },
    { key: "30", label: t("inventory.expiry.within30"), icon: TriangleAlert, tone: "warning", value: counts.thirty },
    { key: "90", label: t("inventory.expiry.within90"), icon: CircleAlert, tone: "info", value: counts.ninety },
  ];

  const columns: TableColumn<ExpiryItem>[] = [
    {
      header: t("inventory.medicines.modal.name"),
      cell: (item) => (
        <div className="min-w-0">
          <p className="truncate text-[13px] font-medium whitespace-nowrap text-strong">
            {item.medicine}
          </p>
          <p className="mt-0.5 text-[11px] text-faint">{item.medicineCode}</p>
        </div>
      ),
    },
    {
      header: t("inventory.stock.batch"),
      cell: (item) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {item.batch}
        </span>
      ),
    },
    {
      header: t("inventory.expiry.expiryDate"),
      cell: (item) => (
        <span className="text-[12.5px] font-medium whitespace-nowrap text-negative">
          {formatDate(item.expiry, locale)}
        </span>
      ),
    },
    {
      header: t("common.quantity"),
      align: "right",
      cell: (item) => (
        <span className="text-[13px] font-semibold text-strong tabular-nums">
          {formatQuantity(item.quantity, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (item) =>
        item.daysRemaining < 0 ? (
          <StatusBadge tone="negative">
            {t("inventory.expiry.expired")}
          </StatusBadge>
        ) : (
          <StatusBadge tone="warning">
            {t("inventory.expiry.daysRemaining", { count: item.daysRemaining })}
          </StatusBadge>
        ),
    },
  ];

  const loading = expiring.loading || expired.loading;
  const failure = expiring.error ?? expired.error;

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.expiry.title")}
        description={t("inventory.expiry.subtitle")}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            {t("inventory.expiry.exportReport")}
          </ActionButton>
        }
      />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        {summary.map((item) => (
          <SummaryCard
            key={item.key}
            label={item.label}
            value={item.value}
            icon={item.icon}
            tone={item.tone}
            active={filter === item.key}
            onClick={() => setFilter(item.key)}
          />
        ))}
      </div>

      <Toolbar>
        <SearchField
          placeholder={t("inventory.expiry.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={loading && items.length === 0}
        error={failure}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.expiry.empty")}
        onRetry={() => {
          expiring.reload();
          expired.reload();
        }}
      >
        <DataTable
          columns={columns}
          rows={filtered}
          getRowKey={(item) => item.id}
          minWidth="min-w-[1000px]"
          emptyMessage={t("inventory.expiry.empty")}
        />
      </ResourceState>
    </div>
  );
}

/**
 * The whole days between today and a date.
 *
 * The business date is Dhaka's, so the comparison is made against the
 * same calendar day the server used.
 */
function daysUntil(date: string): number {
  const target = new Date(`${date}T00:00:00Z`);
  if (Number.isNaN(target.getTime())) return 0;

  const today = new Date();
  const start = Date.UTC(
    today.getUTCFullYear(),
    today.getUTCMonth(),
    today.getUTCDate(),
  );

  return Math.round((target.getTime() - start) / 86_400_000);
}
