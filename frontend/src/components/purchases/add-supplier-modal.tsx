"use client";

/**
 * The add-supplier dialog.
 *
 * **The supplier code is never sent.** The server mints `SUP-{NNNN}`
 * from the `supplier` sequence, so the field is not in the form at all.
 *
 * The credit limit is a **money string**, not a number — the wire
 * format for money is a string, and a float is never money.
 */

import { useState } from "react";
import { Modal } from "@/components/inventory/modal";
import { TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { createSupplier } from "@/lib/api/purchasing";

type AddSupplierModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the supplier is created, so the list can reload. */
  onSaved?: () => void;
};

export function AddSupplierModal({
  open,
  onClose,
  onSaved,
}: AddSupplierModalProps) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();
  const { key } = useFormReset(open);

  const [name, setName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [contactPerson, setContactPerson] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [paymentTerms, setPaymentTerms] = useState("0");
  const [creditLimit, setCreditLimit] = useState("0");

  async function save() {
    const failure = await run(() =>
      createSupplier({
        name: name.trim(),
        legal_name: legalName.trim() || null,
        contact_person: contactPerson.trim() || null,
        phone: phone.trim() || null,
        email: email.trim() || null,
        license_number: licenseNumber.trim() || null,
        payment_terms_days: Number(paymentTerms) || 0,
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
      title={t("suppliers.modal.title")}
      size="md"
      onSubmit={() => void save()}
      submitLabel={t("suppliers.modal.save")}
    >
      <div key={key}>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("suppliers.name")}
            placeholder={t("suppliers.name")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            data-autofocus
          />
          <TextField
            label={t("suppliers.legalName")}
            placeholder={t("suppliers.legalName")}
            value={legalName}
            onChange={(event) => setLegalName(event.target.value)}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("suppliers.contactPerson")}
            placeholder={t("suppliers.contactPerson")}
            value={contactPerson}
            onChange={(event) => setContactPerson(event.target.value)}
          />
          <TextField
            label={t("common.phone")}
            placeholder={t("common.phone")}
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("common.email")}
            type="email"
            placeholder={t("common.email")}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <TextField
            label={t("suppliers.licenseNumber")}
            placeholder={t("suppliers.licenseNumber")}
            value={licenseNumber}
            onChange={(event) => setLicenseNumber(event.target.value)}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("suppliers.paymentTerms")}
            type="text"
            inputMode="numeric"
            placeholder="0"
            value={paymentTerms}
            onChange={(event) => setPaymentTerms(event.target.value)}
          />
          <TextField
            label={t("suppliers.creditLimit")}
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
