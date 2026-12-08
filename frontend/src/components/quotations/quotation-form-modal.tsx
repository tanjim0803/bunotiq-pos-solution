"use client";

/**
 * The raise-a-quotation dialog.
 *
 * **The server prices the quotation.** The form carries no price and no
 * total — only the medicine, the quantity, the unit and the discount
 * (ACC-16). What the customer is quoted is what the server computes.
 *
 * **The idempotency key is minted once per attempt** and reused on
 * every retry of that attempt, so a double-tap on the save button cannot
 * raise two quotations.
 *
 * **The customer is optional.** A walk-in quote needs no customer
 * record; a quote for a named customer names one.
 *
 * **The validity date is optional too.** A quotation with no
 * `valid_until` does not expire — the server enforces the date on the
 * conversion path, so a lapsed quote cannot become a sale even before
 * the nightly job has marked it.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";
import {
  QuotationLines,
  lineIsComplete,
  newQuotationLine,
  type QuotationLine,
} from "@/components/quotations/quotation-lines";
import { useMessages } from "@/components/offline/message-provider";
import { useAction, useResource } from "@/hooks/use-resource";
import { useFormReset } from "@/hooks/use-form-reset";
import { listCustomers, type Customer } from "@/lib/api/customers";
import {
  createQuotation,
  newIdempotencyKey,
  type Quotation,
  type QuotationItemInput,
} from "@/lib/api/quotations";

type QuotationFormModalProps = {
  open: boolean;
  onClose: () => void;
  /** Called after the quotation is raised, so the list can reload. */
  onSaved?: (quotation: Quotation) => void;
};

export function QuotationFormModal({
  open,
  onClose,
  onSaved,
}: QuotationFormModalProps) {
  const { t } = useMessages();
  const { busy, error, runForResult } = useAction();
  const { key } = useFormReset(open);

  /**
   * The body's save, as a handle the dialog's submit button can reach.
   *
   * The dialog's submit button lives in the **parent** — it is the
   * `Modal`'s own footer — but the state it saves lives in the
   * **remounted** body. The ref is the bridge: the body publishes its
   * `save` here, and the parent's `onSubmit` calls it.
   */
  const saveRef = useRef<(() => Promise<boolean>) | null>(null);

  const customers = useResource<Customer[]>(
    () => listCustomers({ page_size: 100 }),
    [],
  );

  const customerOptions = useMemo(
    () =>
      (customers.data ?? []).map((customer) => ({
        value: customer.id,
        label: `${customer.name} (${customer.customer_code})`,
      })),
    [customers.data],
  );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("quotations.new")}
      size="lg"
      onSubmit={async () => (await saveRef.current?.()) ?? false}
      submitLabel={t("quotations.raise")}
    >
      <QuotationFormBody
        key={key}
        customerOptions={customerOptions}
        busy={busy}
        error={error}
        runForResult={runForResult}
        onSaved={onSaved}
        onClose={onClose}
        saveRef={saveRef}
      />
    </Modal>
  );
}

type QuotationFormBodyProps = {
  customerOptions: { value: string; label: string }[];
  busy: boolean;
  error: { message: string } | null;
  runForResult: <T>(
    action: () => Promise<T>,
  ) => Promise<T | null>;
  onSaved?: (quotation: Quotation) => void;
  onClose: () => void;
  /** Where the body publishes its `save`, for the dialog's submit button. */
  saveRef: RefObject<(() => Promise<boolean>) | null>;
};

/**
 * The form's fields.
 *
 * **The form is remounted when the dialog opens** — the `key` on this
 * component discards the last attempt's fields. The idempotency key
 * lives **here**, inside that remounted subtree, and that is the whole
 * point: a new attempt mints a new key, and a **retry** of the same
 * attempt keeps the one it already had.
 *
 * Were the key held by the parent, it would outlive the dialog. The
 * pharmacist would raise a quotation, close the dialog, raise a second
 * one — and the second save would carry the first attempt's key, so the
 * server would recognise it as the first quotation and answer with it.
 * Two quotations, one of them never raised.
 */
function QuotationFormBody({
  customerOptions,
  busy,
  error,
  runForResult,
  onSaved,
  onClose,
  saveRef,
}: QuotationFormBodyProps) {
  const { t } = useMessages();

  const [customerId, setCustomerId] = useState("");
  const [validUntil, setValidUntil] = useState("");
  const [notes, setNotes] = useState("");
  const [terms, setTerms] = useState("");
  const [lines, setLines] = useState<QuotationLine[]>([newQuotationLine()]);
  /**
   * The key for **this** attempt.
   *
   * It is minted when the form mounts and **kept** across a failed
   * save, so a retry of the same attempt carries the same key and the
   * server recognises it as the same operation rather than a second
   * one.
   */
  const [idempotencyKey] = useState(newIdempotencyKey);

  async function save() {
    const items: QuotationItemInput[] = lines
      .filter(lineIsComplete)
      .map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id || null,
        quantity: line.quantity.trim(),
        unit_id: line.unit_id,
        discount_percent: line.discount_percent.trim() || "0.0000",
        notes: line.note.trim() || null,
      }));

    if (items.length === 0) return false;

    const response = await runForResult(() =>
      createQuotation(
        {
          customer_id: customerId || null,
          valid_until: validUntil || null,
          notes: notes.trim() || null,
          terms: terms.trim() || null,
          items,
        },
        idempotencyKey,
      ),
    );

    if (!response) return false;

    onSaved?.(response.data);
    onClose();
    return true;
  }

  /**
   * Publish the save for the dialog's submit button.
   *
   * The ref is assigned in an **effect**, so the ref always holds the
   * latest `save` — the one that closes over the latest `lines`. An
   * effect runs after the form is committed, so by the time the dialog's
   * button can be clicked, the ref is populated.
   */
  useEffect(() => {
    saveRef.current = save;
  });

  const complete = lines.some(lineIsComplete);

  return (
    <>
      <div>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("quotations.customer")}
            placeholder={t("quotations.selectCustomer")}
            value={customerId}
            onChange={(event) => setCustomerId(event.target.value)}
            options={customerOptions}
          />
          <TextField
            label={t("quotations.validUntil")}
            type="date"
            value={validUntil}
            onChange={(event) => setValidUntil(event.target.value)}
          />
        </div>

        <div className="mt-4">
          <TextAreaField
            label={t("common.notes")}
            placeholder={t("quotations.notesPlaceholder")}
            value={notes}
            maxLength={2000}
            onChange={(event) => setNotes(event.target.value)}
          />
        </div>

        <div className="mt-4">
          <TextAreaField
            label={t("quotations.terms")}
            placeholder={t("quotations.termsPlaceholder")}
            value={terms}
            maxLength={2000}
            onChange={(event) => setTerms(event.target.value)}
          />
        </div>

        <div className="mt-5">
          <p className="mb-2 text-[12.5px] font-semibold text-strong">
            {t("quotations.lines")}
          </p>
          <QuotationLines lines={lines} onChange={setLines} />
        </div>

        {error ? (
          <p className="mt-3 text-[12px] text-negative" role="alert">
            {error.message}
          </p>
        ) : null}

        {!complete ? (
          <p className="mt-3 text-[12px] text-muted-foreground">
            {t("quotations.fillAllFields")}
          </p>
        ) : null}

        {busy ? (
          <p className="mt-3 text-[12px] text-muted-foreground">
            {t("common.loading")}
          </p>
        ) : null}
      </div>
    </>
  );
}
