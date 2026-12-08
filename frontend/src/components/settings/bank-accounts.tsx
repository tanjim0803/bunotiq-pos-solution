"use client";

/**
 * The shop's bank accounts.
 *
 * **Every row here is the server's.** The list comes from
 * `GET /api/v1/settings/bank-accounts`, and the create form and the
 * retire action post to the server and then re-read it. Nothing is held
 * in local state as if it were the shop's banking details.
 *
 * The old page typed in "National Bank", an account number `**** 4507`,
 * and a routing number of **`021000021`** — which is a real **United
 * States** routing number, for a bank that is not this shop's, on a
 * screen belonging to a pharmacy in Dhaka. A bank account number is
 * not something to guess at, so those fields are gone and the shop's
 * own details are asked for instead.
 *
 * **The account number is shown whole.** The owner typed it in and
 * needs to read it back to check it against the bank's own paper. It
 * is redacted from the **server's logs**, not from the owner.
 *
 * **Retiring an account is a soft delete, and the screen says so.** The
 * bank details appear on an invoice, and an invoice is paper that has
 * already been handed to a customer. The row survives on the server so
 * the shop can still answer "which account did we print on that
 * invoice?" — so the button retires the account rather than pretending
 * to erase it.
 */

import { useState } from "react";
import {
  Check,
  Landmark,
  Loader2,
  Pencil,
  Plus,
  Star,
  Trash2,
  TriangleAlert,
  X,
} from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { TextField } from "@/components/settings/form-controls";
import { useMessages } from "@/components/offline/message-provider";
import {
  createBankAccount,
  deleteBankAccount,
  updateBankAccount,
} from "@/lib/api/settings";
import type { BankAccount } from "@/lib/api/settings";

export function BankAccounts({
  accounts,
  onChanged,
}: {
  accounts: BankAccount[];
  /** Re-read the accounts after a change. */
  onChanged: () => void;
}) {
  const { t } = useMessages();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<BankAccount | null>(null);
  const [retiring, setRetiring] = useState<BankAccount | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function makeDefault(account: BankAccount) {
    setBusyId(account.id);
    setError(null);
    try {
      // The server demotes the previous default in the same
      // transaction, so the printed default is never ambiguous.
      await updateBankAccount(account.id, { is_default: true });
      onChanged();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.payment.bank.errors.update"),
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-[13.5px] font-semibold text-strong">
          {t("settings.payment.bank.title")}
        </h2>

        <ActionButton
          variant="primary"
          size="sm"
          onClick={() => setCreating((open) => !open)}
        >
          {creating ? (
            <X className="size-3.5" strokeWidth={2.2} />
          ) : (
            <Plus className="size-3.5" strokeWidth={2.2} />
          )}
          {creating
            ? t("settings.payment.bank.form.cancel")
            : t("settings.payment.bank.form.add")}
        </ActionButton>
      </div>

      {error ? (
        <div className="rounded-md border border-negative/25 bg-negative/10 p-3">
          <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
            <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
            {error}
          </p>
        </div>
      ) : null}

      {creating ? (
        <BankAccountForm
          onSaved={() => {
            setCreating(false);
            onChanged();
          }}
          onCancel={() => setCreating(false)}
        />
      ) : null}

      {editing ? (
        <BankAccountForm
          account={editing}
          onSaved={() => {
            setEditing(null);
            onChanged();
          }}
          onCancel={() => setEditing(null)}
        />
      ) : null}

      {accounts.length === 0 ? (
        <p className="text-[12.5px] leading-relaxed text-muted-foreground">
          {t("settings.payment.bank.empty")}
        </p>
      ) : null}

      <div className="flex flex-col gap-2.5">
        {accounts.map((account) => (
          <BankAccountRow
            key={account.id}
            account={account}
            busy={busyId === account.id}
            onMakeDefault={() => makeDefault(account)}
            onEdit={() => setEditing(account)}
            onRetire={() => setRetiring(account)}
          />
        ))}
      </div>

      <ConfirmDialog
        open={retiring !== null}
        onClose={() => setRetiring(null)}
        name={retiring ? `${retiring.bank_name} — ${retiring.account_name}` : ""}
        title={t("settings.payment.bank.retire.title")}
        confirmLabel={t("settings.payment.bank.retire.confirm")}
        onConfirm={async () => {
          if (!retiring) return;
          await deleteBankAccount(retiring.id);
          onChanged();
        }}
      />
    </div>
  );
}

function BankAccountRow({
  account,
  busy,
  onMakeDefault,
  onEdit,
  onRetire,
}: {
  account: BankAccount;
  busy: boolean;
  onMakeDefault: () => void;
  onEdit: () => void;
  onRetire: () => void;
}) {
  const { t } = useMessages();

  return (
    <div
      className={
        "flex flex-wrap items-center gap-3.5 rounded-lg border border-line bg-panel-raised p-3 " +
        (account.is_active ? "" : "opacity-60")
      }
    >
      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand/10 text-brand-strong">
        <Landmark className="size-[18px]" strokeWidth={1.9} aria-hidden="true" />
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[13.5px] font-medium text-strong">
            {account.bank_name}
          </p>

          {account.is_default ? (
            <span className="rounded-full bg-brand/10 px-2 py-0.5 text-[10.5px] font-semibold text-brand-strong">
              {t("settings.payment.bank.badge.default")}
            </span>
          ) : null}

          {!account.is_active ? (
            <span className="rounded-full bg-surface-hover px-2 py-0.5 text-[10.5px] font-semibold text-faint">
              {t("settings.payment.bank.badge.retired")}
            </span>
          ) : null}
        </div>

        <p className="mt-0.5 text-[12px] text-muted-foreground">
          {account.account_name}
          {" · "}
          <span className="font-mono">{account.account_number}</span>
        </p>

        {account.routing_number || account.branch ? (
          <p className="mt-0.5 text-[11.5px] text-faint">
            {[
              account.routing_number
                ? t("settings.payment.bank.field.routing")
                : null,
              account.branch,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        ) : null}
      </div>

      <div className="flex items-center gap-2">
        {account.is_active && !account.is_default ? (
          <ActionButton
            variant="outline"
            size="sm"
            onClick={onMakeDefault}
            disabled={busy}
          >
            {busy ? (
              <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
            ) : (
              <Star className="size-3.5" strokeWidth={2.2} />
            )}
            {t("settings.payment.bank.action.makeDefault")}
          </ActionButton>
        ) : null}

        <ActionButton
          variant="outline"
          size="sm"
          onClick={onEdit}
          disabled={busy}
          aria-label={t("settings.payment.bank.action.edit")}
        >
          <Pencil className="size-3.5" strokeWidth={2.2} />
        </ActionButton>

        <ActionButton
          variant="outline"
          size="sm"
          onClick={onRetire}
          disabled={busy}
          aria-label={t("settings.payment.bank.action.retire")}
        >
          <Trash2 className="size-3.5" strokeWidth={2.2} />
        </ActionButton>
      </div>
    </div>
  );
}

function BankAccountForm({
  account,
  onSaved,
  onCancel,
}: {
  /** The account being changed. Omitted when adding one. */
  account?: BankAccount;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const { t } = useMessages();

  const [bankName, setBankName] = useState(account?.bank_name ?? "");
  const [accountName, setAccountName] = useState(account?.account_name ?? "");
  const [accountNumber, setAccountNumber] = useState(
    account?.account_number ?? "",
  );
  const [routingNumber, setRoutingNumber] = useState(
    account?.routing_number ?? "",
  );
  const [branch, setBranch] = useState(account?.branch ?? "");
  const [isDefault, setIsDefault] = useState(account?.is_default ?? false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setSaving(true);
    setError(null);
    setSaved(false);

    try {
      if (account) {
        // **Only the fields that are on the screen are sent.** The
        // server treats an omitted field as "leave it alone", and a
        // field the operator emptied is sent as `""` — which the
        // server reads as "clear it", a different instruction from
        // "leave it alone".
        await updateBankAccount(account.id, {
          bank_name: bankName.trim(),
          account_name: accountName.trim(),
          account_number: accountNumber.trim(),
          routing_number: routingNumber.trim(),
          branch: branch.trim(),
          is_default: isDefault,
        });
      } else {
        await createBankAccount({
          bank_name: bankName.trim(),
          account_name: accountName.trim(),
          account_number: accountNumber.trim(),
          routing_number: routingNumber.trim() || null,
          branch: branch.trim() || null,
          is_default: isDefault,
        });
      }
      setSaved(true);
      onSaved();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.payment.bank.errors.save"),
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="rounded-lg border border-line bg-panel p-4">
      <h3 className="text-[13px] font-semibold text-strong">
        {account
          ? t("settings.payment.bank.form.editTitle")
          : t("settings.payment.bank.form.title")}
      </h3>

      <div className="mt-3 grid gap-x-5 gap-y-4 sm:grid-cols-2">
        <TextField
          label={t("settings.payment.bank.field.bankName")}
          value={bankName}
          onChange={(event) => setBankName(event.target.value)}
          placeholder={t("settings.payment.bank.field.bankNamePlaceholder")}
        />

        <TextField
          label={t("settings.payment.bank.field.accountName")}
          value={accountName}
          onChange={(event) => setAccountName(event.target.value)}
          placeholder={t("settings.payment.bank.field.accountNamePlaceholder")}
        />

        <TextField
          label={t("settings.payment.bank.field.accountNumber")}
          value={accountNumber}
          onChange={(event) => setAccountNumber(event.target.value)}
          placeholder={t("settings.payment.bank.field.accountNumberPlaceholder")}
          hint={t("settings.payment.bank.field.accountNumberHint")}
          inputClassName="font-mono"
        />

        <TextField
          label={t("settings.payment.bank.field.routing")}
          value={routingNumber}
          onChange={(event) => setRoutingNumber(event.target.value)}
          placeholder={t("settings.payment.bank.field.routingPlaceholder")}
          hint={t("settings.payment.bank.field.routingHint")}
          inputClassName="font-mono"
        />

        <TextField
          label={t("settings.payment.bank.field.branch")}
          value={branch}
          onChange={(event) => setBranch(event.target.value)}
          placeholder={t("settings.payment.bank.field.branchPlaceholder")}
        />
      </div>

      <label className="mt-4 flex items-center gap-2 text-[12.5px] text-body">
        <input
          type="checkbox"
          checked={isDefault}
          onChange={(event) => setIsDefault(event.target.checked)}
          className="size-3.5 accent-brand"
        />
        {t("settings.payment.bank.form.isDefault")}
      </label>

      {error ? (
        <p className="mt-3 flex items-center gap-1.5 text-[12px] font-medium text-negative">
          <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
          {error}
        </p>
      ) : null}

      {saved ? (
        <p className="mt-3 flex items-center gap-1.5 text-[12px] font-medium text-positive">
          <Check className="size-3.5 shrink-0" strokeWidth={2.4} />
          {t("settings.payment.bank.form.saved")}
        </p>
      ) : null}

      <div className="mt-4 flex items-center justify-end gap-2.5">
        <ActionButton variant="outline" size="sm" onClick={onCancel}>
          {t("settings.payment.bank.form.cancel")}
        </ActionButton>

        <ActionButton
          variant="primary"
          size="sm"
          onClick={submit}
          disabled={
            saving ||
            !bankName.trim() ||
            !accountName.trim() ||
            !accountNumber.trim()
          }
        >
          {saving ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : null}
          {account
            ? t("settings.payment.bank.form.save")
            : t("settings.payment.bank.form.create")}
        </ActionButton>
      </div>
    </div>
  );
}
