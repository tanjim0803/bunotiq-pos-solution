"use client";

/**
 * The dispense dialog.
 *
 * **The price is never sent.** The server prices the dispense from the
 * batch's selling price and the customer's group discount, exactly as
 * it prices a till sale — and it writes the sale, the sale items, the
 * stock movements, the customer ledger row and the dispensing rows in
 * one transaction. A client price would be ignored, and a client that
 * computed one would be wrong whenever the server's rule differed.
 *
 * **A partial dispense is first-class.** A line shows what is still
 * owed, and the quantity may be less than that — only what left the
 * shelf is deducted, and `dispensed_quantity` accumulates.
 *
 * The payment is **optional**: a prescription on account is
 * legitimate, and the sale is then posted unpaid.
 */

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react";
import { Pill } from "lucide-react";
import { Modal } from "@/components/inventory/modal";
import { SelectField, TextField } from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useAction } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import {
  createDispensing,
  type PrescriptionDetail,
} from "@/lib/api/prescriptions";
import { listPaymentMethods, type PaymentMethod } from "@/lib/api/sales";
import { formatQuantity } from "@/lib/format";

type DispensePrescriptionModalProps = {
  open: boolean;
  onClose: () => void;
  /** The prescription being dispensed. */
  prescription: PrescriptionDetail;
  /** Called after the dispensing is written. */
  onDispensed?: () => void;
};

/** What the dialog's primary action can ask the editor to do. */
type DispenseEditorHandle = {
  /** Dispense the prescription. */
  dispense: () => Promise<void>;
};

export function DispensePrescriptionModal({
  open,
  onClose,
  prescription,
  onDispensed,
}: DispensePrescriptionModalProps) {
  const { t } = useMessages();
  const { key } = useFormReset(open);

  const editor = useRef<DispenseEditorHandle>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("prescriptions.dispenseModal.title")}
      titleIcon={<Pill className="size-4" strokeWidth={2} />}
      size="md"
      submitLabel={t("prescriptions.dispenseModal.dispense")}
      submitIcon={<Pill className="size-3.5" strokeWidth={2} />}
      onSubmit={() => {
        void editor.current?.dispense();
        return false;
      }}
    >
      <DispenseForm
        key={key}
        ref={editor}
        prescription={prescription}
        onDispensed={onDispensed}
        onClose={onClose}
      />
    </Modal>
  );
}

/**
 * The dispense editor.
 *
 * A **separate component** so the dialog can remount it: the `key` on
 * it changes when the dialog opens, and a fresh mount starts from the
 * initial state — no amount typed, no tender chosen, no on-account
 * toggle left over from last time.
 */
const DispenseForm = forwardRef<
  DispenseEditorHandle,
  {
    prescription: PrescriptionDetail;
    onDispensed?: () => void;
    onClose: () => void;
  }
>(function DispenseForm({ prescription, onDispensed, onClose }, ref) {
  const { t } = useMessages();
  const { busy, error, run } = useAction();

  const [methods, setMethods] = useState<PaymentMethod[]>([]);
  const [paymentMethodId, setPaymentMethodId] = useState("");
  const [amount, setAmount] = useState("");
  const [onAccount, setOnAccount] = useState(false);
  /** The quantity to dispense, per prescription line. */
  const [quantities, setQuantities] = useState<Record<string, string>>({});

  // The tender methods are the shop's own configuration, so they are
  // fetched once the dialog opens. This is a subscription to an
  // external system — the fetch is the point.
  useEffect(() => {
    let cancelled = false;

    void listPaymentMethods()
      .then((list) => {
        if (cancelled) return;
        setMethods(list);
        const cash = list.find((method) => method.is_cash);
        if (cash) setPaymentMethodId(cash.id);
      })
      .catch(() => {
        if (!cancelled) setMethods([]);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  /** The lines that still have something to dispense. */
  const lines = useMemo(
    () =>
      prescription.items.filter(
        (item) => item.status !== "dispensed" && item.status !== "cancelled",
      ),
    [prescription.items],
  );

  function quantityFor(itemId: string, remaining: string): string {
    const chosen = quantities[itemId];
    if (chosen === undefined) return remaining;
    return chosen;
  }

  async function dispense() {
    const items = lines
      .map((item) => ({
        prescription_item_id: item.id,
        quantity: quantityFor(item.id, item.quantity),
      }))
      .filter((item) => item.quantity);

    if (items.length === 0) return;

    const failure = await run(() =>
      createDispensing(prescription.id, {
        customer_id: prescription.customer_id,
        payment_method_id: onAccount ? null : paymentMethodId || null,
        amount: onAccount ? null : amount.trim() || null,
        items,
      }),
    );

    if (failure) return;

    onDispensed?.();
    onClose();
  }

  useImperativeHandle(ref, () => ({ dispense: () => dispense() }));

  const paymentOptions = methods.map((method) => ({
    value: method.id,
    label: method.name,
  }));

  return (
    <>
      <p className="text-[13px] leading-relaxed text-body">
        {t("prescriptions.dispenseModal.subtitle")}{" "}
        <span className="font-semibold text-strong">
          {prescription.prescription_number}
        </span>
      </p>

      <div className="rounded-lg border border-line bg-surface-soft p-4">
        <p className="text-[11px] font-medium tracking-[0.01em] text-faint">
          {t("prescriptions.dispenseModal.quantity")}
        </p>

        {lines.length === 0 ? (
          <p className="mt-2 text-[13px] text-subtle">
            {t("prescriptions.dispenseModal.remaining")} — 0
          </p>
        ) : (
          <ul className="mt-2.5 space-y-3">
            {lines.map((item) => {
              const ordered = Number(item.quantity);
              const dispensed = Number(item.dispensed_quantity);
              const remaining = Math.max(0, ordered - dispensed);

              return (
                <li
                  key={item.id}
                  className="flex flex-wrap items-end justify-between gap-3"
                >
                  <div className="min-w-0 flex-1">
                    <span className="text-[13px] font-medium text-strong">
                      {item.medicine_name}
                    </span>
                    <span className="mt-0.5 block text-[12px] text-faint tabular-nums">
                      {t("prescriptions.dispenseModal.remaining")}:{" "}
                      {formatQuantity(String(remaining))}
                    </span>
                  </div>
                  <div className="w-[112px]">
                    <TextField
                      label={t("prescriptions.dispenseModal.quantity")}
                      type="number"
                      step="1"
                      min="0"
                      value={quantities[item.id] ?? String(remaining)}
                      onChange={(event) =>
                        setQuantities((current) => ({
                          ...current,
                          [item.id]: event.target.value,
                        }))
                      }
                    />
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("prescriptions.dispenseModal.paymentMethod")}
          placeholder={t("prescriptions.dispenseModal.onAccount")}
          value={onAccount ? "" : paymentMethodId}
          onChange={(event) => setPaymentMethodId(event.target.value)}
          options={paymentOptions}
        />
        <TextField
          label={t("prescriptions.dispenseModal.amount")}
          type="text"
          inputMode="decimal"
          placeholder="0.00"
          disabled={onAccount}
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
      </div>

      <label className="flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-body">
        <input
          type="checkbox"
          checked={onAccount}
          onChange={(event) => setOnAccount(event.target.checked)}
          className="size-4 cursor-pointer rounded-sm border-line-strong bg-panel accent-brand-strong"
        />
        {t("prescriptions.dispenseModal.onAccount")}
      </label>

      {error ? (
        <p className="text-[12px] text-negative" role="alert">
          {error.message}
        </p>
      ) : null}

      {busy ? (
        <p className="text-[12px] text-muted-foreground">
          {t("common.loading")}
        </p>
      ) : null}
    </>
  );
});
