"use client";

/**
 * The create-a-transfer dialog.
 *
 * **A transfer is created in `draft` and nothing moves yet.** The
 * quantity leaves the source when the transfer is **dispatched** and
 * arrives when it is **received** — two separate acts, because the
 * trolley leaves the shelf before it reaches the other one, and a
 * transfer that had to be done in one act could not describe a van on
 * the road.
 *
 * **The two locations must differ,** and both come from the API. The
 * old dialog carried hardcoded branch names — "Main Pharmacy",
 * "Downtown Branch", "Airport Branch" — three of which do not exist.
 *
 * **The quantity travels in a named unit,** because the receiving
 * side has to know whether "40" means 40 tablets or 40 boxes.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
} from "@/components/inventory/modal-fields";
import {
  StockDocumentLines,
  newLine,
  type DocumentLine,
} from "@/components/inventory/stock-document-lines";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { isWholeQuantity } from "@/lib/validators";
import { createStockTransfer, listLocations, type Location } from "@/lib/api/stock";

type NewTransferModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the transfer is created, so the list can reload. */
  onSaved?: () => void;
};

export function NewTransferModal({
  open,
  onClose,
  onSaved,
}: NewTransferModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [fromLocationId, setFromLocationId] = useState("");
  const [toLocationId, setToLocationId] = useState("");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<DocumentLine[]>([newLine()]);

  const locations = useResource<Location[]>(() => listLocations(), []);

  const locationOptions = useMemo(
    () =>
      (locations.data ?? []).map((location) => ({
        value: location.id,
        label: location.name,
      })),
    [locations.data],
  );

  async function save() {
    const items = lines
      .filter(
        (line) =>
          line.medicine_id &&
          line.batch_id &&
          line.unit_id &&
          isWholeQuantity(line.quantity),
      )
      .map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id,
        unit_id: line.unit_id,
        quantity: line.quantity.trim(),
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createStockTransfer({
        from_location_id: fromLocationId,
        to_location_id: toLocationId,
        items,
        notes: notes.trim() || null,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  const sameLocation =
    Boolean(fromLocationId) && fromLocationId === toLocationId;

  const complete =
    Boolean(fromLocationId) &&
    Boolean(toLocationId) &&
    !sameLocation &&
    lines.some(
      (line) =>
        line.medicine_id &&
        line.batch_id &&
        line.unit_id &&
        isWholeQuantity(line.quantity),
    );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("inventory.transfers.new")}
      size="lg"
      onSubmit={() => void save()}
      submitLabel={t("inventory.stockDocuments.createTransfer")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("inventory.stockDocuments.fromLocation")}
            placeholder={t("inventory.stockDocuments.selectLocation")}
            value={fromLocationId}
            onChange={(event) => setFromLocationId(event.target.value)}
            options={locationOptions}
          />
          <SelectField
            label={t("inventory.stockDocuments.toLocation")}
            placeholder={t("inventory.stockDocuments.selectLocation")}
            value={toLocationId}
            onChange={(event) => setToLocationId(event.target.value)}
            options={locationOptions}
          />
        </div>

        {sameLocation ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {t("inventory.stockDocuments.sameLocation")}
          </p>
        ) : null}

        <div className="mt-4">
          <TextAreaField
            label={t("common.notes")}
            placeholder={t("inventory.stockDocuments.notesPlaceholder")}
            value={notes}
            maxLength={500}
            onChange={(event) => setNotes(event.target.value)}
          />
        </div>

        <div className="mt-5">
          <p className="mb-2 text-[12.5px] font-semibold text-strong">
            {t("inventory.stockDocuments.lines")}
          </p>
          <StockDocumentLines
            lines={lines}
            onChange={setLines}
            showUnit
          />
        </div>

        {error ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {error.message}
          </p>
        ) : null}

        {!complete ? (
          <p className="mt-3 text-[12px] text-muted-foreground">
            {t("inventory.stockDocuments.fillAllFields")}
          </p>
        ) : null}

        {busy ? (
          <p className="mt-3 text-[12px] text-muted-foreground">
            {t("common.loading")}
          </p>
        ) : null}
      </div>
    </Modal>
  );
}
