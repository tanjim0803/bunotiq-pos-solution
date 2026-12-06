"use client";

/**
 * The "record payment" dialog.
 *
 * **A payment settles a sale.** There is no free-standing payment
 * document: the contract puts the endpoint at `POST /sales/{id}/payments`
 * (api-contracts §5.4), because a payment is money received *against
 * something*. The old dialog asked for a customer name and an invoice
 * number as free text, which the server could not accept — a payment
 * needs a sale it can be attached to.
 *
 * **The tender settles the balance and may not exceed it.** The server
 * refuses the excess rather than absorbing it, so the amount is
 * pre-filled with the balance.
 *
 * **The amount is a string.** It crosses the wire at the column's scale
 * and is never parsed into a float.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextField,
} from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  createSalePayment,
  listPaymentMethods,
  listSales,
} from "@/lib/api/sales";
import { formatCurrency } from "@/lib/format";

type RecordPaymentModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the payment is recorded. */
  onSaved?: () => void;
};

export function RecordPaymentModal({
  open,
  onClose,
  onSaved,
}: RecordPaymentModalProps) {
  const { t } = useMessages();

  const [saleId, setSaleId] = useState("");
  const [amount, setAmount] = useState("");
  const [paymentMethodId, setPaymentMethodId] = useState("");
  const [referenceNumber, setReferenceNumber] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Only the sales that still owe something can take a payment.
  const sales = useResource(
    () => listSales({ payment_status: "unpaid", page_size: 100 }),
    [open],
  );

  const tenders = useResource(() => listPaymentMethods(), [open]);

  const saleOptions = useMemo(
    () =>
      (sales.data ?? []).map((sale) => ({
        value: sale.id,
        label: `${sale.sale_number} · ${formatCurrency(sale.balance_due)}`,
      })),
    [sales.data],
  );

  const methodOptions = (tenders.data ?? []).map((tender) => ({
    value: tender.id,
    label: tender.name,
  }));

  const selected = (sales.data ?? []).find((sale) => sale.id === saleId);

  function handleSubmit(): boolean {
    if (!saleId) {
      setError(t("common.requiredField"));
      return false;
    }
    if (!amount || Number(amount) <= 0) {
      setError(t("common.requiredField"));
      return false;
    }
    if (!paymentMethodId) {
      setError(t("common.requiredField"));
      return false;
    }

    setBusy(true);
    setError(null);

    void createSalePayment(saleId, {
      payment_method_id: paymentMethodId,
      amount,
      reference_number: referenceNumber.trim() || null,
    })
      .then(() => {
        onSaved?.();
        onClose();
      })
      .catch((caught: unknown) => {
        setError(
          caught instanceof Error ? caught.message : t("common.loadingError"),
        );
      })
      .finally(() => {
        setBusy(false);
      });

    // The dialog stays open while the request is in flight, so a
    // failure leaves the typed values — and the error — on screen.
    return false;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("finance.payments.record")}
      size="md"
      submitLabel={busy ? t("common.loading") : t("common.save")}
      onSubmit={handleSubmit}
    >
      {error ? (
        <p className="rounded-md border border-negative/25 bg-negative/[0.04] px-3 py-2 text-[12.5px] text-negative">
          {error}
        </p>
      ) : null}

      <SelectField
        label={t("finance.payments.invoice")}
        value={saleId}
        onChange={(event) => setSaleId(event.target.value)}
        options={saleOptions}
        placeholder={t("finance.payments.invoice")}
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("finance.payments.amount")}
          type="number"
          min="0"
          step="0.01"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
          placeholder={selected ? formatCurrency(selected.balance_due) : "0.00"}
        />
        <SelectField
          label={t("common.method")}
          value={paymentMethodId}
          onChange={(event) => setPaymentMethodId(event.target.value)}
          options={methodOptions}
          placeholder={t("common.all")}
        />
      </div>

      <TextField
        label={t("common.reference")}
        value={referenceNumber}
        onChange={(event) => setReferenceNumber(event.target.value)}
      />
    </Modal>
  );
}
