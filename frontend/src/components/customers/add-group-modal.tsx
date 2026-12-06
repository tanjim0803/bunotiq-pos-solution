"use client";

/**
 * The add-customer-group dialog.
 *
 * The **code** is sent, because a group's code is its own business
 * identifier — the customer code is the one the server mints. The
 * discount and the ceiling are **percentage numbers**: `10.0000` is
 * 10%, not 0.1. Sending `0.1` would mean a tenth of a percent.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createCustomerGroup } from "@/lib/api/customers";

type AddGroupModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the group is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddGroupModal({ open, onClose, onSaved }: AddGroupModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [discount, setDiscount] = useState("");
  const [maxDiscount, setMaxDiscount] = useState("");
  const [creditLimit, setCreditLimit] = useState("");

  async function save() {
    const failure = await run(() =>
      createCustomerGroup({
        code: code.trim().toUpperCase(),
        name: name.trim(),
        discount_percent: discount.trim() || "0",
        max_discount_percent: maxDiscount.trim() || "0",
        credit_limit: creditLimit.trim() || "0",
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
      title={t("customerGroups.modal.title")}
      size="sm"
      onSubmit={() => void save()}
      submitLabel={t("customerGroups.modal.save")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("customerGroups.code")}
            placeholder="STAFF"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            data-autofocus
          />
          <TextField
            label={t("customerGroups.name")}
            placeholder={t("customerGroups.name")}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("customerGroups.discount")}
            type="text"
            inputMode="decimal"
            placeholder="0.0000"
            value={discount}
            onChange={(event) => setDiscount(event.target.value)}
          />
          <TextField
            label={t("customerGroups.maxDiscount")}
            type="text"
            inputMode="decimal"
            placeholder="0.0000"
            value={maxDiscount}
            onChange={(event) => setMaxDiscount(event.target.value)}
          />
        </div>

        <p className="mt-2 text-[11.5px] text-muted-foreground">
          {t("customerGroups.modal.maxDiscountHint")}
        </p>

        <div className="mt-4">
          <TextField
            label={t("customerGroups.creditLimit")}
            type="text"
            inputMode="decimal"
            placeholder="0.00"
            value={creditLimit}
            onChange={(event) => setCreditLimit(event.target.value)}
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
