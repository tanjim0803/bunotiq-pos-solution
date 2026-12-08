"use client";

/**
 * The units page.
 *
 * The list comes from `GET /units`, which returns **every** row. The
 * old page carried eight hardcoded units with invented medicine
 * counts; the dropdowns elsewhere offered five of the eight (defect
 * #20).
 *
 * The unit table has no description column and no medicine counter, so
 * the card shows what the server sent — the code and the two flags —
 * and nothing it did not.
 */

import { useMemo, useState } from "react";
import { Boxes, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { IconTile } from "@/components/inventory/icon-tile";
import { StatusBadge } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddUnitModal } from "@/components/inventory/add-unit-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { deleteUnit, listUnits, type Unit } from "@/lib/api/catalogue";

export default function UnitsPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Unit | null>(null);

  const units = useResource<Unit[]>(() => listUnits(), []);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = units.data ?? [];
    if (!term) return all;

    return all.filter(
      (unit) =>
        unit.name.toLowerCase().includes(term) ||
        unit.code.toLowerCase().includes(term),
    );
  }, [units.data, query]);

  async function remove(unit: Unit) {
    await deleteUnit(unit.id);
    units.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.units.title")}
        description={t("inventory.units.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("inventory.units.add")}
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("inventory.units.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={units.loading}
        error={units.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.units.empty")}
        onRetry={units.reload}
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((unit) => (
            <article
              key={unit.id}
              className="group rounded-lg border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised"
            >
              <div className="flex items-start gap-3">
                <IconTile icon={Boxes} tone="brand" size="md" />
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[15px] font-semibold tracking-tight text-strong">
                    {unit.name}
                  </h2>
                  <p className="mt-0.5 text-[11px] text-faint">{unit.code}</p>
                </div>
                <RowMenu
                  label={unit.name}
                  actions={[
                    {
                      label: t("inventory.delete"),
                      destructive: true,
                      onSelect: () => setPendingDelete(unit),
                    },
                  ]}
                />
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2">
                {unit.base_unit ? (
                  <StatusBadge tone="brand">
                    {t("inventory.units.baseUnit")}
                  </StatusBadge>
                ) : null}
                {unit.is_packaging ? (
                  <StatusBadge tone="info">
                    {t("inventory.units.packaging")}
                  </StatusBadge>
                ) : null}
                {!unit.is_active ? (
                  <StatusBadge tone="neutral">
                    {t("common.inactive")}
                  </StatusBadge>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      </ResourceState>

      <AddUnitModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={units.reload}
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
