"use client";

/**
 * The confirmation a destructive action asks for.
 *
 * **A delete is never one click.** The row menu's "Delete" opens this
 * dialog, the dialog names the thing being deleted, and only the
 * explicit confirmation sends the request.
 *
 * The dialog **stays open when the request fails**, and the server's
 * reason is shown in it. A delete that is refused — because something
 * still refers to the row — must not look like a delete that worked.
 */

import { TriangleAlert } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";

type ConfirmDialogProps = {
  open: boolean;
  onClose: () => void;
  /** The thing being deleted — shown by name. */
  name: string;
  /** What the deletion does. */
  onConfirm: () => Promise<void>;
  /** The label on the confirming button. */
  confirmLabel?: string;
  /** The title of the dialog. */
  title?: string;
};

export function ConfirmDialog({
  open,
  onClose,
  name,
  onConfirm,
  confirmLabel,
  title,
}: ConfirmDialogProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  async function confirm() {
    const failure = await run(onConfirm);
    // A failure leaves the dialog open with the reason in it.
    if (failure) return;

    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title ?? t("inventory.delete")}
      size="sm"
      onSubmit={() => void confirm()}
      submitLabel={confirmLabel ?? t("inventory.delete")}
    >
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-negative/10 text-negative">
          <TriangleAlert className="size-[18px]" strokeWidth={1.9} aria-hidden="true" />
        </span>

        <div className="min-w-0">
          <p className="text-[13.5px] font-medium text-strong">
            {t("inventory.confirmDelete", { name })}
          </p>
          <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">
            {t("inventory.confirmDelete.body")}
          </p>
        </div>
      </div>

      {error ? (
        <p className="mt-4 rounded-md border border-negative/25 bg-negative/[0.05] px-3 py-2 text-[12.5px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      {busy ? (
        <p className="mt-3 text-[12px] text-muted-foreground">
          {t("common.loading")}
        </p>
      ) : null}
    </Modal>
  );
}
