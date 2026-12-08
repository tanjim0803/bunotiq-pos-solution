"use client";

/**
 * The add-unit dialog.
 *
 * The unit table has a `code`, a `name`, and two flags: `base_unit`
 * (the unit the stock is counted in) and `is_packaging` (a unit that
 * wraps another, like a box of 10 strips). The old dialog asked for a
 * description, which the unit table does not have.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createUnit } from "@/lib/api/catalogue";

type AddUnitModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the unit is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddUnitModal({
  open,
  onClose,
  onSaved,
}: AddUnitModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [baseUnit, setBaseUnit] = useState(false);
  const [packaging, setPackaging] = useState(false);

  async function save() {
    const failure = await run(() =>
      createUnit({
        code: code.trim(),
        name: name.trim(),
        base_unit: baseUnit,
        is_packaging: packaging,
      }),
    );

    if (failure) return;

    onSaved?.();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("inventory.units.modal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <TextField
          label={t("inventory.units.modal.code")}
          placeholder={t("inventory.units.modal.codePlaceholder")}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          maxLength={32}
          data-autofocus
        />

        <div className="mt-4">
          <TextField
            label={t("inventory.units.modal.name")}
            placeholder={t("inventory.units.modal.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
          />
        </div>

        <div className="mt-4 space-y-2.5">
          <label className="flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-body">
            <input
              type="checkbox"
              checked={baseUnit}
              onChange={(event) => setBaseUnit(event.target.checked)}
              className="size-4 cursor-pointer rounded-sm border border-line-strong bg-panel accent-brand-strong"
            />
            {t("inventory.units.baseUnit")}
          </label>

          <label className="flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-body">
            <input
              type="checkbox"
              checked={packaging}
              onChange={(event) => setPackaging(event.target.checked)}
              className="size-4 cursor-pointer rounded-sm border border-line-strong bg-panel accent-brand-strong"
            />
            {t("inventory.units.packaging")}
          </label>
        </div>

        {error ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {error.message}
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
