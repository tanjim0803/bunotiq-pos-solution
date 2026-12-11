"use client";

/**
 * The open-a-count dialog.
 *
 * **A count is opened, not posted.** The operator walks the shelves and
 * the count is posted when they are done — and posting is what
 * snapshots the system's quantity and writes the movements. Opening a
 * count moves nothing.
 *
 * **A line may be left blank, and blank means "not counted".** That is
 * not the same as counted as zero. The null is preserved and the
 * posting is refused until every line has a number, because a count
 * that leaves a shelf's stock alone by accident is indistinguishable
 * from one that leaves it alone on purpose.
 *
 * **The count is taken against a location**, because "count the
 * shelves" means one shop's shelves.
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
import { createStockCount, listLocations, type Location } from "@/lib/api/stock";

type NewCountModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the count is opened, so the list can reload. */
  onSaved?: () => void;
};

export function NewCountModal({
  open,
  onClose,
  onSaved,
}: NewCountModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [locationId, setLocationId] = useState("");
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
      .filter((line) => line.medicine_id && line.batch_id)
      .map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id,
        // An empty field means **not counted**. The server keeps the
        // null and will refuse to post until every line has a number.
        counted_quantity:
          line.quantity.trim() === "" ? null : line.quantity.trim(),
        note: line.note.trim() || null,
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createStockCount({
        location_id: locationId,
        items,
        notes: notes.trim() || null,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  const complete =
    Boolean(locationId) &&
    lines.some((line) => line.medicine_id && line.batch_id) &&
    // A quantity that is there must be whole units — a fractional count
    // is not a count the server accepts, so the line reads as unfilled
    // until it is fixed.
    lines.every(
      (line) => !line.quantity.trim() || isWholeQuantity(line.quantity),
    );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("inventory.counts.new")}
      size="lg"
      onSubmit={() => void save()}
      submitLabel={t("inventory.stockDocuments.openCount")}
    >
      <div key={key}>
        <SelectField
          label={t("inventory.stock.location")}
          placeholder={t("inventory.stockDocuments.selectLocation")}
          value={locationId}
          onChange={(event) => setLocationId(event.target.value)}
          options={locationOptions}
        />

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
          <p className="mb-2 text-[11.5px] text-muted-foreground">
            {t("inventory.stockDocuments.notCountedHint")}
          </p>
          <StockDocumentLines
            lines={lines}
            onChange={setLines}
            allowEmptyQuantity
            showNote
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
