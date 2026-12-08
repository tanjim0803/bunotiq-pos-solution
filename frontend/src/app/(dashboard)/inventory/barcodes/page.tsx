"use client";

/**
 * The barcode management page.
 *
 * The list comes from `GET /barcodes`, which is guarded by its own
 * permission (`inventory.barcode_management`) — the management list is
 * not the same right as the right to read a medicine.
 *
 * **A barcode is unique server-wide**, so a duplicate is refused with
 * `409 barcode.duplicate`. The old page's "Duplicate barcode" button
 * invented a code by arithmetic on the row count, which is how two
 * shelves end up with the same label. There is no duplicate button
 * now; the copy action copies the *number* to the clipboard, which is
 * what a person setting up labels actually wants.
 *
 * The barcode is drawn as a **real** Code 128 / EAN-13 symbol, so a
 * label printed from this page scans at the till (defect #18).
 */

import { useMemo, useState } from "react";
import { Check, Copy, Download, Plus, Printer } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { Barcode } from "@/components/inventory/barcode";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddBarcodeModal } from "@/components/inventory/add-barcode-modal";
import { ResourceState } from "@/components/ui/resource-state";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import { deleteBarcode, listBarcodes, type Barcode as BarcodeRow } from "@/lib/api/catalogue";

export default function BarcodeManagementPage() {
  const { t } = useMessages();

  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<BarcodeRow | null>(null);

  const barcodes = useResource<BarcodeRow[]>(() => listBarcodes(), []);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = barcodes.data ?? [];
    if (!term) return all;

    return all.filter(
      (item) =>
        item.medicine_name.toLowerCase().includes(term) ||
        item.medicine_code.toLowerCase().includes(term) ||
        item.barcode.includes(term),
    );
  }, [barcodes.data, query]);

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(code);
      window.setTimeout(() => {
        setCopied((current) => (current === code ? null : current));
      }, 1600);
    } catch {
      setCopied(null);
    }
  }

  async function remove(barcode: BarcodeRow) {
    await deleteBarcode(barcode.id);
    barcodes.reload();
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("inventory.barcodes.title")}
        description={t("inventory.barcodes.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("inventory.barcodes.exportAll")}
            </ActionButton>
            <ActionButton
              variant="outline"
              onClick={() => window.print()}
            >
              <Printer className="size-4" strokeWidth={1.9} />
              {t("inventory.barcodes.printSelected")}
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              {t("inventory.barcodes.generate")}
            </ActionButton>
          </>
        }
      />

      <Toolbar>
        <SearchField
          placeholder={t("inventory.barcodes.searchPlaceholder")}
          value={query}
          onChange={setQuery}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={barcodes.loading && filtered.length === 0}
        error={barcodes.error}
        empty={filtered.length === 0}
        hasRows={filtered.length > 0}
        emptyMessage={t("inventory.barcodes.empty")}
        onRetry={barcodes.reload}
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item) => (
            <article
              key={item.id}
              className="rounded-lg border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="truncate text-[14px] font-semibold tracking-tight text-strong">
                    {item.medicine_name}
                  </h2>
                  <p className="mt-0.5 truncate text-[11px] text-faint">
                    {item.medicine_code}
                  </p>
                </div>
                <RowMenu
                  label={item.medicine_name}
                  actions={[
                    {
                      label: t("inventory.barcodes.copyBarcode"),
                      onSelect: () => void copyCode(item.barcode),
                    },
                    {
                      label: t("inventory.delete"),
                      destructive: true,
                      onSelect: () => setPendingDelete(item),
                    },
                  ]}
                />
              </div>

              <Barcode value={item.barcode} className="mt-4" />

              <div className="mt-4 flex items-center justify-between gap-2">
                <span className="text-[11.5px] text-subtle">
                  {item.barcode_type}
                </span>
                <button
                  type="button"
                  onClick={() => void copyCode(item.barcode)}
                  aria-label={
                    copied === item.barcode
                      ? t("inventory.barcodes.copied")
                      : t("inventory.barcodes.copyBarcode")
                  }
                  title={
                    copied === item.barcode
                      ? t("inventory.barcodes.copied")
                      : t("inventory.barcodes.copyBarcode")
                  }
                  className="grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                >
                  {copied === item.barcode ? (
                    <Check className="size-[15px]" strokeWidth={1.8} />
                  ) : (
                    <Copy className="size-[15px]" strokeWidth={1.8} />
                  )}
                </button>
              </div>
            </article>
          ))}
        </div>
      </ResourceState>

      <AddBarcodeModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={barcodes.reload}
      />

      <ConfirmDialog
        open={pendingDelete !== null}
        onClose={() => setPendingDelete(null)}
        name={pendingDelete?.barcode ?? ""}
        onConfirm={async () => {
          if (!pendingDelete) return;
          await remove(pendingDelete);
        }}
      />
    </div>
  );
}
