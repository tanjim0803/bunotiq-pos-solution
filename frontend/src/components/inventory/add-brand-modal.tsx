"use client";

/**
 * The add-brand dialog.
 *
 * The brand table has a `code`, a `name` and a `country` — and no
 * manufacturer column, because a manufacturer is its own vocabulary.
 * The old dialog asked for a manufacturer, which the server would have
 * refused.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createBrand } from "@/lib/api/catalogue";

type AddBrandModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the brand is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddBrandModal({
  open,
  onClose,
  onSaved,
}: AddBrandModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [country, setCountry] = useState("");

  async function save() {
    const failure = await run(() =>
      createBrand({
        code: code.trim(),
        name: name.trim(),
        country: country.trim() || null,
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
      title={t("inventory.brands.modal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <TextField
          label={t("inventory.brands.modal.code")}
          placeholder={t("inventory.brands.modal.codePlaceholder")}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          maxLength={32}
          data-autofocus
        />

        <div className="mt-4">
          <TextField
            label={t("inventory.brands.modal.name")}
            placeholder={t("inventory.brands.modal.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
          />
        </div>

        <div className="mt-4">
          <TextField
            label={t("inventory.brands.modal.country")}
            placeholder={t("inventory.brands.modal.countryPlaceholder")}
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            maxLength={80}
          />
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
