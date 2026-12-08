"use client";

/**
 * The stock counts page.
 *
 * **A count is opened, then posted.** Opening a count moves nothing —
 * the operator walks the shelves. *Posting* is what snapshots the
 * system's quantity and writes the movements, and it is refused until
 * every line has a number, because a count that leaves a shelf's stock
 * alone by accident is indistinguishable from one that leaves it alone
 * on purpose.
 *
 * **The variance is the whole point of the screen.** A count with no
 * variance is a count that confirmed what the system already believed.
 * The variance is signed, and the page shows the sign — a count that
 * came up short is not the same as one that came up rich.
 *
 * **The system's quantity is snapshotted at posting.** The variance is
 * therefore against what the shelf was believed to hold *at that
 * moment*, and it cannot be recomputed later against a quantity that
 * has since moved.
 */

import { useMemo, useState } from "react";
import { ClipboardCheck, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge } from "@/components/inventory/status-badge";
import { ResourceState } from "@/components/ui/resource-state";
import { NewCountModal } from "@/components/inventory/new-count-modal";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import {
  listStockCounts,
  postStockCount,
  type StockCountSummary,
} from "@/lib/api/stock";
import { formatCurrency, formatDate, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

/** The statuses a count can be in. */
const COUNT_STATUSES = ["draft", "counting", "posted", "cancelled"] as const;

export default function StockCountsPage() {
  const { t, locale } = useMessages();
  const { busy, error, run } = useAction();

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);

  const counts = useResource<StockCountSummary[]>(
    () =>
      listStockCounts({
        status: status === "all" ? undefined : status,
        page_size: 100,
      }),
    [status],
  );

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = counts.data ?? [];
    if (!term) return all;

    return all.filter(
      (row) =>
        row.count_number.toLowerCase().includes(term) ||
        row.location_name?.toLowerCase().includes(term),
    );
  }, [counts.data, query]);

  const statusOptions = useMemo(
    () => [
      { value: "all", label: t("inventory.stock.allStatus") },
      ...COUNT_STATUSES.map((value) => ({
        value,
        label: t(`inventory.stockDocuments.status.${value}`),
      })),
    ],
    [t],
  );

  async function post(id: string) {
    await run(() => postStockCount(id));
    counts.reload();
  }

  const columns: TableColumn<StockCountSummary>[] = [
    {
      header: t("inventory.counts.countNo"),
      cell: (row) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {row.count_number}
        </span>
      ),
    },
    {
      header: t("inventory.stock.location"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {row.location_name ?? "—"}
        </span>
      ),
    },
    {
      header: t("inventory.counts.varianceQuantity"),
      align: "right",
      cell: (row) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            varianceTone(row.total_variance_quantity),
          )}
        >
          {formatQuantity(row.total_variance_quantity, locale)}
        </span>
      ),
    },
    {
      header: t("inventory.counts.varianceValue"),
      align: "right",
      cell: (row) => (
        <span
          className={cn(
            "text-[13px] whitespace-nowrap tabular-nums",
            varianceTone(row.total_variance_value),
          )}
        >
          {formatCurrency(row.total_variance_value, locale)}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {formatDate(row.count_date, locale)}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (row) => (
        <StatusBadge tone={countStatusTone(row.status)}>
          {t(`inventory.stockDocuments.status.${row.status}`)}
        </StatusBadge>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (row) => (
        <div className="flex justify-end">
          {row.status === "draft" || row.status === "counting" ? (
            <ActionButton
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => void post(row.id)}
            >
              <ClipboardCheck className="size-3.5" strokeWidth={2} />
              {t("inventory.stockDocuments.post")}
            </ActionButton>
          ) : null}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.counts.title")}
        description={t("inventory.counts.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setModalOpen(true)}>
            <Plus className="size-4" strokeWidth={2} />
            {t("inventory.counts.new")}
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3 md:flex-row md:items-center">
        <SearchField
          className="flex-1"
          placeholder={t("inventory.counts.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
        <Select
          ariaLabel={t("common.status")}
          options={statusOptions}
          value={status}
          onChange={setStatus}
          className="md:w-[160px]"
        />
      </Toolbar>

      {error ? (
        <p className="text-[12px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      <ResourceState
        loading={counts.loading && filtered.length === 0}
        error={counts.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.counts.empty")}
        onRetry={counts.reload}
      >
        <DataTable
          columns={columns}
          rows={filtered}
          getRowKey={(row) => row.id}
          minWidth="min-w-[1040px]"
          emptyMessage={t("inventory.counts.empty")}
        />
      </ResourceState>

      <NewCountModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={counts.reload}
      />
    </div>
  );
}

/** The badge tone for a count's status. */
function countStatusTone(status: string) {
  switch (status) {
    case "posted":
      return "positive" as const;
    case "cancelled":
      return "negative" as const;
    case "draft":
      return "neutral" as const;
    default:
      return "warning" as const;
  }
}

/** The colour for a variance: short is red, over is green, none is plain. */
function varianceTone(value: string) {
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount === 0) return "text-body";
  return amount < 0 ? "text-negative" : "text-positive";
}
