"use client";

/**
 * The brands page.
 *
 * The list comes from `GET /brands`, which returns **every** row. The
 * old page carried six hardcoded brands with invented medicine counts;
 * the dropdowns elsewhere offered five of the six (defect #20).
 *
 * There is no "medicines" column in the response — a brand does not
 * carry a counter, and the server does not compute one — so the table
 * does not show a number the server never sent.
 */

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { iconTones, type IconTone } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddBrandModal } from "@/components/inventory/add-brand-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { deleteBrand, listBrands, type Brand } from "@/lib/api/catalogue";
import { cn } from "@/lib/utils";

/** The initials shown in the brand's tile. */
function initialsOf(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "?";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[1][0]}`.toUpperCase();
}

/**
 * The tone a brand's tile wears.
 *
 * Derived from the brand's own id, so the same brand always wears the
 * same colour and two brands never collide by accident.
 */
function toneFor(id: string): IconTone {
  const tones: IconTone[] = ["blue", "green", "rose", "cyan", "orange", "violet"];
  let sum = 0;
  for (const character of id) sum += character.charCodeAt(0);
  return tones[sum % tones.length];
}

export default function BrandsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Brand | null>(null);

  const brands = useResource<Brand[]>(() => listBrands(), []);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = brands.data ?? [];
    if (!term) return all;

    return all.filter(
      (brand) =>
        brand.name.toLowerCase().includes(term) ||
        brand.code.toLowerCase().includes(term) ||
        (brand.country ?? "").toLowerCase().includes(term),
    );
  }, [brands.data, query]);

  const columns: TableColumn<Brand>[] = [
    {
      header: t("inventory.brands.modal.name"),
      cell: (brand) => (
        <div className="flex items-center gap-3">
          <span
            className={cn(
              "grid size-9 shrink-0 place-items-center rounded-sm text-[10.5px] font-semibold tracking-wide",
              iconTones[toneFor(brand.id)],
            )}
          >
            {initialsOf(brand.name)}
          </span>
          <span className="text-[13px] font-medium whitespace-nowrap text-strong">
            {brand.name}
          </span>
        </div>
      ),
    },
    {
      header: t("common.code"),
      cell: (brand) => (
        <span className="font-mono text-[11.5px] whitespace-nowrap text-body">
          {brand.code}
        </span>
      ),
    },
    {
      header: t("inventory.brands.country"),
      cell: (brand) => (
        <span className="text-[12.5px] whitespace-nowrap text-body">
          {brand.country ?? "—"}
        </span>
      ),
    },
    {
      header: t("common.status"),
      align: "center",
      cell: (brand) => (
        <StatusBadge tone={brand.is_active ? "positive" : "neutral"}>
          {brand.is_active ? t("common.active") : t("common.inactive")}
        </StatusBadge>
      ),
    },
    {
      header: t("common.actions"),
      align: "right",
      cell: (brand) => (
        <RowMenu
          label={brand.name}
          actions={[
            {
              label: t("inventory.delete"),
              destructive: true,
              onSelect: () => setPendingDelete(brand),
            },
          ]}
        />
      ),
    },
  ];

  async function remove(brand: Brand) {
    await deleteBrand(brand.id);
    brands.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.brands.title")}
        description={t("inventory.brands.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("inventory.brands.add")}
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("inventory.brands.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={brands.loading}
        error={brands.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.brands.empty")}
        onRetry={brands.reload}
      >
        <DataTable
          columns={columns}
          rows={filtered}
          getRowKey={(brand) => brand.id}
          minWidth="min-w-[780px]"
          emptyMessage={t("inventory.brands.empty")}
        />
      </ResourceState>

      <AddBrandModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={brands.reload}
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
