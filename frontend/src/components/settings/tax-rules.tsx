"use client";

/**
 * The tax rules screen.
 *
 * **Every row here is the server's.** The list comes from
 * `GET /api/v1/tax-rules`, and the create form and the deactivate
 * action post to the server and then re-read it. Nothing is held in
 * local state as if it were the shop's configuration.
 *
 * The old page held four **invented** rules at 10%, 5%, 0% and 10%,
 * with a "Default Tax Rate (%)" field holding `10` — a rate the server
 * never chose and DEC-7 explicitly leaves provisional until the pilot
 * pharmacy sets it. Its "Add rule" button pushed a row onto local
 * state and its pencil button did nothing at all. A pharmacist reading
 * "Tax Exempt — 0% — Active" would believe the shop's tax position was
 * configured. It was not configured; it was **typed in**.
 *
 * **The rate is shown as a percentage and sent as a ratio.** The
 * operator thinks in percent — "15%" — and the server holds `0.1500`.
 * The conversion happens at the screen's edge and only there, and the
 * server's own ratio is what is sent back, so a rule never drifts
 * because the browser round-tripped it.
 */

import { useMemo, useState } from "react";
import { Check, Loader2, Plus, TriangleAlert, X } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import {
  SelectField,
  TextField,
} from "@/components/settings/form-controls";
import { useMessages } from "@/components/offline/message-provider";
import {
  TAX_TYPES,
  createTaxRule,
  percentToRate,
  rateToPercent,
  updateTaxRule,
} from "@/lib/api/tax-rules";
import type { TaxRule, TaxType } from "@/lib/api/tax-rules";

export function TaxRules({
  rules,
  onChanged,
}: {
  rules: TaxRule[];
  onChanged: () => void;
}) {
  const { t } = useMessages();
  const [creating, setCreating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function deactivate(rule: TaxRule) {
    setBusyId(rule.id);
    setError(null);
    try {
      await updateTaxRule(rule.id, { is_active: false });
      onChanged();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.tax.errors.deactivate"),
      );
    } finally {
      setBusyId(null);
    }
  }

  async function makeDefault(rule: TaxRule) {
    setBusyId(rule.id);
    setError(null);
    try {
      await updateTaxRule(rule.id, { is_default: true });
      onChanged();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.tax.errors.update"),
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {rules.length > 0 ? (
          <h2 className="text-[13.5px] font-semibold text-strong">
            {t("settings.tax.rules.title")}
          </h2>
        ) : (
          <span />
        )}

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
            ? t("settings.tax.form.cancel")
            : t("settings.tax.form.add")}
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
        <CreateRuleForm
          onCreated={() => {
            setCreating(false);
            onChanged();
          }}
          onCancel={() => setCreating(false)}
        />
      ) : null}

      <div className="flex flex-col gap-2.5">
        {rules.length === 0 ? (
          <p className="text-[12.5px] leading-relaxed text-muted-foreground">
            {t("settings.tax.empty")}
          </p>
        ) : null}

        {rules.map((rule) => (
          <TaxRuleRow
            key={rule.id}
            rule={rule}
            busy={busyId === rule.id}
            onDeactivate={() => deactivate(rule)}
            onMakeDefault={() => makeDefault(rule)}
          />
        ))}
      </div>
    </div>
  );
}

function TaxRuleRow({
  rule,
  busy,
  onDeactivate,
  onMakeDefault,
}: {
  rule: TaxRule;
  busy: boolean;
  onDeactivate: () => void;
  onMakeDefault: () => void;
}) {
  const { t } = useMessages();

  return (
    <div
      className={
        "flex flex-wrap items-center gap-3.5 rounded-lg border border-line bg-panel-raised p-3 " +
        (rule.is_active ? "" : "opacity-60")
      }
    >
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[13.5px] font-medium text-strong">{rule.name}</p>

          {rule.is_default ? (
            <span className="rounded-full bg-brand/10 px-2 py-0.5 text-[10.5px] font-semibold text-brand-strong">
              {t("settings.tax.badge.default")}
            </span>
          ) : null}

          {!rule.is_active ? (
            <span className="rounded-full bg-surface-hover px-2 py-0.5 text-[10.5px] font-semibold text-faint">
              {t("settings.tax.badge.retired")}
            </span>
          ) : null}
        </div>

        <p className="mt-0.5 text-[12px] text-muted-foreground">
          <span className="font-mono">{rule.code}</span>
          {" · "}
          {t(`settings.tax.types.${rule.tax_type}`)}
          {" · "}
          <span data-testid="tax-rule-rate">{rateToPercent(rule.rate)}%</span>
        </p>
      </div>

      <div className="flex items-center gap-2">
        {rule.is_active ? (
          <>
            {!rule.is_default ? (
              <ActionButton
                variant="outline"
                size="sm"
                onClick={onMakeDefault}
                disabled={busy}
              >
                {busy ? (
                  <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
                ) : null}
                {t("settings.tax.action.makeDefault")}
              </ActionButton>
            ) : null}

            {!rule.is_default ? (
              <ActionButton
                variant="outline"
                size="sm"
                onClick={onDeactivate}
                disabled={busy}
              >
                {busy ? (
                  <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
                ) : null}
                {t("settings.tax.action.deactivate")}
              </ActionButton>
            ) : null}
          </>
        ) : (
          <span className="text-[11.5px] text-faint">
            {t("settings.tax.retiredNote")}
          </span>
        )}
      </div>
    </div>
  );
}

function CreateRuleForm({
  onCreated,
  onCancel,
}: {
  onCreated: () => void;
  onCancel: () => void;
}) {
  const { t } = useMessages();

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [percent, setPercent] = useState("");
  const [taxType, setTaxType] = useState<TaxType>("sales");
  const [isDefault, setIsDefault] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const taxTypeOptions = useMemo(
    () =>
      TAX_TYPES.map((value) => ({
        value,
        label: t(`settings.tax.types.${value}`),
      })),
    [t],
  );

  async function submit() {
    setSaving(true);
    setError(null);
    setSaved(false);

    try {
      await createTaxRule({
        code: code.trim(),
        name: name.trim(),
        // The percentage the operator typed becomes the ratio the
        // server holds — and only here.
        rate: percentToRate(percent),
        tax_type: taxType,
        is_default: isDefault,
      });
      setSaved(true);
      onCreated();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : t("settings.tax.errors.create"),
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="rounded-lg border border-line bg-panel p-4">
      <h3 className="text-[13px] font-semibold text-strong">
        {t("settings.tax.form.title")}
      </h3>

      <div className="mt-3 grid gap-x-5 gap-y-4 sm:grid-cols-2">
        <TextField
          label={t("settings.tax.form.code")}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          placeholder="VAT-15"
          hint={t("settings.tax.form.codeHint")}
        />

        <TextField
          label={t("settings.tax.form.name")}
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={t("settings.tax.form.namePlaceholder")}
        />

        <TextField
          label={t("settings.tax.form.rate")}
          type="number"
          step="0.01"
          min="0"
          max="100"
          value={percent}
          onChange={(event) => setPercent(event.target.value)}
          hint={t("settings.tax.form.rateHint")}
        />

        <SelectField
          label={t("settings.tax.form.type")}
          value={taxType}
          onChange={(event) => setTaxType(event.target.value as TaxType)}
          options={taxTypeOptions}
        />
      </div>

      <label className="mt-4 flex items-center gap-2 text-[12.5px] text-body">
        <input
          type="checkbox"
          checked={isDefault}
          onChange={(event) => setIsDefault(event.target.checked)}
          className="size-3.5 accent-brand"
        />
        {t("settings.tax.form.isDefault")}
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
          {t("settings.tax.form.saved")}
        </p>
      ) : null}

      <div className="mt-4 flex items-center justify-end gap-2.5">
        <ActionButton variant="outline" size="sm" onClick={onCancel}>
          {t("settings.tax.form.cancel")}
        </ActionButton>

        <ActionButton
          variant="primary"
          size="sm"
          onClick={submit}
          disabled={saving || !code.trim() || !name.trim() || !percent.trim()}
        >
          {saving ? (
            <Loader2 className="size-3.5 animate-spin" strokeWidth={2} />
          ) : null}
          {t("settings.tax.form.create")}
        </ActionButton>
      </div>
    </div>
  );
}
