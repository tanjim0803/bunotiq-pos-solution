"use client";

/**
 * The "add expense" dialog.
 *
 * **The category vocabulary is closed.** The server accepts `rent`,
 * `utilities`, `salary`, `transport`, `maintenance`, `supplies` and
 * `other` — nothing else. The old dialog offered `salaries`,
 * `insurance` and `marketing`, which the server refuses with a `422`;
 * the staff member typed a description, pressed save, and got an error
 * that named a field they had never seen.
 *
 * **A cash expense needs a drawer.** The server refuses a cash expense
 * with no open session — money that left the shop and was never
 * recorded against a drawer is cash the owner cannot reconcile. So the
 * drawer is picked here, from the open sessions, and only offered when
 * the chosen method is cash.
 *
 * **The amount is a string.** It crosses the wire at the column's scale
 * and is never parsed into a float.
 */

import { useMemo, useState } from "react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  createExpense,
  EXPENSE_CATEGORIES,
  listRegisterSessions,
  type ExpenseCategory,
} from "@/lib/api/finance";
import { listPaymentMethods } from "@/lib/api/sales";

type AddExpenseModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the expense is recorded. */
  onSaved?: () => void;
};

export function AddExpenseModal({
  open,
  onClose,
  onSaved,
}: AddExpenseModalProps) {
  const { t } = useMessages();

  const [category, setCategory] = useState<ExpenseCategory>("rent");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [expenseDate, setExpenseDate] = useState("");
  const [paymentMethodId, setPaymentMethodId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [vendorName, setVendorName] = useState("");
  const [receiptNumber, setReceiptNumber] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // The tenders and the open drawers are fetched when the dialog opens,
  // not when the page loads: a dialog that has never been opened should
  // not spend a request.
  const tenders = useTenders(open);
  const sessions = useOpenSessions(open);

  const selectedTender = tenders.find(
    (tender) => tender.id === paymentMethodId,
  );
  const isCash = selectedTender?.is_cash ?? false;

  const categoryOptions = useMemo(
    () =>
      EXPENSE_CATEGORIES.map((value) => ({
        value,
        label: t(`finance.expenses.category.${value}`),
      })),
    [t],
  );

  const methodOptions = tenders.map((tender) => ({
    value: tender.id,
    label: tender.name,
  }));

  const sessionOptions = sessions.map((session) => ({
    value: session.id,
    label: `${session.cash_register_id.slice(0, 8)} · ${session.opening_float}`,
  }));


  function handleSubmit(): boolean {
    if (!description.trim()) {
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
    if (!expenseDate) {
      setError(t("common.requiredField"));
      return false;
    }

    setBusy(true);
    setError(null);

    void createExpense({
      expense_date: expenseDate,
      category,
      description: description.trim(),
      amount,
      payment_method_id: paymentMethodId,
      vendor_name: vendorName.trim() || null,
      receipt_number: receiptNumber.trim() || null,
      cash_register_session_id: isCash ? sessionId || null : null,
      notes: notes.trim() || null,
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
      title={t("finance.expenses.add")}
      size="lg"
      submitLabel={busy ? t("common.loading") : t("common.save")}
      onSubmit={handleSubmit}
    >
      {error ? (
        <p className="rounded-md border border-negative/25 bg-negative/[0.04] px-3 py-2 text-[12.5px] text-negative">
          {error}
        </p>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("finance.expenses.category")}
          value={category}
          onChange={(event) =>
            setCategory(event.target.value as ExpenseCategory)
          }
          options={categoryOptions}
        />
        <TextField
          label={t("finance.expenses.amount")}
          type="number"
          min="0"
          step="0.01"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
          placeholder="0.00"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label={t("common.method")}
          value={paymentMethodId}
          onChange={(event) => setPaymentMethodId(event.target.value)}
          options={methodOptions}
          placeholder={t("common.all")}
        />
        <TextField
          label={t("common.date")}
          type="date"
          value={expenseDate}
          onChange={(event) => setExpenseDate(event.target.value)}
        />
      </div>

      {isCash ? (
        <SelectField
          label={t("finance.cashRegister.selectRegister")}
          value={sessionId}
          onChange={(event) => setSessionId(event.target.value)}
          options={sessionOptions}
          placeholder={t("finance.cashRegister.selectRegister")}
        />
      ) : null}

      <TextAreaField
        label={t("finance.expenses.description")}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        placeholder={t("finance.expenses.description")}
        rows={3}
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t("finance.expenses.vendor")}
          value={vendorName}
          onChange={(event) => setVendorName(event.target.value)}
        />
        <TextField
          label={t("finance.expenses.receiptNumber")}
          value={receiptNumber}
          onChange={(event) => setReceiptNumber(event.target.value)}
        />
      </div>

      <TextAreaField
        label={t("common.notes")}
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
        rows={2}
      />
    </Modal>
  );
}

/**
 * The tenders the till accepts.
 *
 * Fetched when the dialog opens, not when the page loads: a dialog that
 * has never been opened should not spend a request. The `open` flag is
 * the dependency, so the list is fetched once per opening.
 */
function useTenders(open: boolean) {
  const tenders = useResource(
    () =>
      listPaymentMethods().then((rows) =>
        rows.map((row) => ({
          id: row.id,
          name: row.name,
          is_cash: row.is_cash,
        })),
      ),
    [open],
  );

  return tenders.data ?? [];
}

/** The open drawers, for a cash expense. */
function useOpenSessions(open: boolean) {
  const sessions = useResource(
    () =>
      listRegisterSessions({ status: "open", page_size: 100 }).then((page) =>
        page.data.map((row) => ({
          id: row.id,
          cash_register_id: row.cash_register_id,
          opening_float: row.opening_float,
        })),
      ),
    [open],
  );

  return sessions.data ?? [];
}
