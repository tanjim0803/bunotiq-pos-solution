"use client";

/**
 * The add-category dialog.
 *
 * **The code is sent, the image is not.** The category table has a
 * `code` column that the server requires and does not mint, and it has
 * no image column at all — the old dialog offered a file picker that
 * went nowhere, which is worse than not offering one.
 *
 * The form **remounts** when the dialog opens, so a category added a
 * moment ago does not leave its name in the field.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextAreaField, TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createCategory } from "@/lib/api/catalogue";

type AddCategoryModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the category is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddCategoryModal({
  open,
  onClose,
  onSaved,
}: AddCategoryModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  async function save() {
    const failure = await run(() =>
      createCategory({
        code: code.trim(),
        name: name.trim(),
        description: description.trim() || null,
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
      title={t("inventory.categories.modal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("common.save")}
    >
      <div key={key}>
        <TextField
          label={t("inventory.categories.modal.code")}
          placeholder={t("inventory.categories.modal.codePlaceholder")}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          maxLength={32}
          data-autofocus
        />

        <div className="mt-4">
          <TextField
            label={t("inventory.categories.modal.name")}
            placeholder={t("inventory.categories.modal.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
          />
        </div>

        <div className="mt-4">
          <TextAreaField
            label={t("inventory.categories.modal.description")}
            placeholder={t("inventory.categories.modal.descriptionPlaceholder")}
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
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
