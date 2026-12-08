"use client";

/**
 * The categories page.
 *
 * The list comes from `GET /categories`, which returns **every** row —
 * no pagination, no truncation. The old page carried ten hardcoded
 * categories with made-up medicine counts, and the dropdowns elsewhere
 * offered six of the ten (defect #20). A reference list that silently
 * omits half its vocabulary is a dropdown that sells the wrong thing.
 *
 * The card's "N medicines" figure is **not** in the response — the
 * category table has no counter column, and the server does not
 * compute one. So the card does not invent one either; it shows what
 * the server knows.
 */

import { useMemo, useState } from "react";
import { FolderTree, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { IconTile } from "@/components/inventory/icon-tile";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddCategoryModal } from "@/components/inventory/add-category-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  deleteCategory,
  listCategories,
  type Category,
} from "@/lib/api/catalogue";

export default function CategoriesPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Category | null>(null);

  const categories = useResource<Category[]>(() => listCategories(), []);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = categories.data ?? [];
    if (!term) return all;

    return all.filter(
      (category) =>
        category.name.toLowerCase().includes(term) ||
        category.code.toLowerCase().includes(term) ||
        (category.description ?? "").toLowerCase().includes(term),
    );
  }, [categories.data, query]);

  async function remove(category: Category) {
    await deleteCategory(category.id);
    categories.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.categories.title")}
        description={t("inventory.categories.subtitle")}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            {t("inventory.categories.add")}
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("inventory.categories.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={categories.loading}
        error={categories.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.categories.empty")}
        onRetry={categories.reload}
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((category) => (
            <article
              key={category.id}
              className="group rounded-lg border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised"
            >
              <div className="flex items-start gap-3">
                <IconTile icon={FolderTree} tone="brand" size="lg" />
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[15px] font-semibold tracking-tight text-strong">
                    {category.name}
                  </h2>
                  <p className="mt-0.5 text-[11px] text-faint">{category.code}</p>
                </div>
                <RowMenu
                  label={category.name}
                  actions={[
                    {
                      label: t("inventory.delete"),
                      destructive: true,
                      onSelect: () => setPendingDelete(category),
                    },
                  ]}
                />
              </div>

              <p className="mt-4 text-[12.5px] leading-relaxed text-muted-foreground">
                {category.description ?? "—"}
              </p>
            </article>
          ))}
        </div>
      </ResourceState>

      <AddCategoryModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={categories.reload}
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
