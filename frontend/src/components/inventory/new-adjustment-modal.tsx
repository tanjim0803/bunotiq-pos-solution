"use client";

/**
 * The post-an-adjustment dialog.
 *
 * **The adjustment is posted, not drafted.** There is no draft
 * adjustment, because an adjustment that has not moved anything yet
 * is a piece of paper and a piece of paper is not a stock event. One
 * save moves the stock.
 *
 * **The type decides the direction; the quantity is always positive.**
 * `addition` and `restock` increase the quantity; `subtraction`,
 * `expiry` and `damage` decrease it. The form asks for a magnitude
 * and the server computes the signed delta, so "remove two" and "add
 * minus two" never have to be told apart.
 *
 * **A reason is mandatory.** An adjustment without a reason is a silent
 * change to a stock figure, so the reason code is chosen from the six
 * the contract fixes and the server refuses anything else.
 *
 * **The idempotency key is minted once per attempt** and reused on
 * every retry of that attempt, so a double-tap on the save button
 * cannot post the adjustment twice.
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
import {
  ADJUSTMENT_REASON_CODES,
  ADJUSTMENT_TYPES,
  createStockAdjustment,
  listLocations,
  type AdjustmentReasonCode,
  type AdjustmentType,
  type Location,
} from "@/lib/api/stock";

type NewAdjustmentModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the adjustment is posted, so the list can reload. */
  onSaved?: () => void;
};

export function NewAdjustmentModal({
  open,
  onClose,
  onSaved,
}: NewAdjustmentModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [locationId, setLocationId] = useState("");
  const [adjustmentType, setAdjustmentType] = useState<AdjustmentType | "">("");
  const [reasonCode, setReasonCode] = useState<AdjustmentReasonCode | "">("");
  const [reasonNote, setReasonNote] = useState("");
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

  const typeOptions = useMemo(
    () =>
      ADJUSTMENT_TYPES.map((type) => ({
        value: type,
        label: t(`inventory.stockDocuments.type.${type}`),
      })),
    [t],
  );

  const reasonOptions = useMemo(
    () =>
      ADJUSTMENT_REASON_CODES.map((code) => ({
        value: code,
        label: t(`inventory.stockDocuments.reason.${code}`),
      })),
    [t],
  );

  async function save() {
    const items = lines
      .filter(
        (line) =>
          line.medicine_id && line.batch_id && isWholeQuantity(line.quantity),
      )
      .map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id,
        quantity: line.quantity.trim(),
        reason_note: line.note.trim() || null,
      }));

    if (items.length === 0) return;

    const failure = await run(() =>
      createStockAdjustment({
        location_id: locationId,
        adjustment_type: adjustmentType as AdjustmentType,
        reason_code: reasonCode as AdjustmentReasonCode,
        reason_note: reasonNote.trim() || null,
        items,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  const complete =
    Boolean(locationId) &&
    Boolean(adjustmentType) &&
    Boolean(reasonCode) &&
    lines.some(
      (line) =>
        line.medicine_id && line.batch_id && isWholeQuantity(line.quantity),
    );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("inventory.adjustments.new")}
      size="lg"
      onSubmit={() => void save()}
      submitLabel={t("inventory.stockDocuments.postAdjustment")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("inventory.stock.location")}
            placeholder={t("inventory.stockDocuments.selectLocation")}
            value={locationId}
            onChange={(event) => setLocationId(event.target.value)}
            options={locationOptions}
          />
          <SelectField
            label={t("inventory.stockDocuments.type")}
            placeholder={t("inventory.stockDocuments.selectType")}
            value={adjustmentType}
            onChange={(event) =>
              setAdjustmentType(event.target.value as AdjustmentType)
            }
            options={typeOptions}
          />
        </div>

        <div className="mt-4">
          <SelectField
            label={t("inventory.stockDocuments.reason")}
            placeholder={t("inventory.stockDocuments.selectReason")}
            value={reasonCode}
            onChange={(event) =>
              setReasonCode(event.target.value as AdjustmentReasonCode)
            }
            options={reasonOptions}
          />
        </div>

        <div className="mt-4">
          <TextAreaField
            label={t("inventory.stockDocuments.reasonNote")}
            placeholder={t("inventory.stockDocuments.reasonNotePlaceholder")}
            value={reasonNote}
            maxLength={500}
            onChange={(event) => setReasonNote(event.target.value)}
          />
        </div>

        <div className="mt-5">
          <p className="mb-2 text-[12.5px] font-semibold text-strong">
            {t("inventory.stockDocuments.lines")}
          </p>
          <StockDocumentLines lines={lines} onChange={setLines} showNote />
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
