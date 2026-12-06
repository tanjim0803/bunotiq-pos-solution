"use client";

/**
 * The printed prescription, as the server rendered it.
 *
 * **The server decides what the print contains.** The print endpoint
 * checks the reader's permission *at render time*: a receipt for
 * dispensing excludes the clinical notes, and a clinical print includes
 * them. So the modal shows exactly the fields the server sent — it
 * never decides for itself what may be seen.
 *
 * The PHI fields are **absent** from the payload when the reader may
 * not see them, and **null** when they may. The test is the key's
 * presence, the same as on the details page.
 */

import { Modal } from "@/components/inventory/modal";
import { useMessages } from "@/components/offline/message-provider";
import type { PrescriptionPrintPayload } from "@/lib/api/prescriptions";
import { formatDate, formatQuantity } from "@/lib/format";

type PrintPreviewModalProps = {
  open: boolean;
  onClose: () => void;
  /** The payload the server rendered. */
  payload: PrescriptionPrintPayload | null;
};

export function PrintPreviewModal({
  open,
  onClose,
  payload,
}: PrintPreviewModalProps) {
  const { t } = useMessages();

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("prescriptions.print")}
      size="lg"
      showSubmit={false}
    >
      {payload ? (
        <div className="space-y-5">
          <header className="border-b border-line-soft pb-3">
            <p className="text-[15px] font-semibold text-strong">
              {payload.prescription_number}
            </p>
            <p className="mt-1 text-[13px] text-body">
              {payload.patient_name}
            </p>
          </header>

          <dl className="grid grid-cols-2 gap-x-5 gap-y-3 sm:grid-cols-3">
            {/* The age and the gender are absent when the reader may
                not see them. An absent field renders nothing at all —
                not a dash, which would say "there is nothing here". */}
            {"patient_age" in payload ? (
              <div>
                <dt className="text-[11px] tracking-[0.01em] text-faint">
                  {t("prescriptions.patientAge")}
                </dt>
                <dd className="mt-0.5 text-[13px] text-strong">
                  {payload.patient_age ?? "—"}
                </dd>
              </div>
            ) : null}

            {"patient_gender" in payload ? (
              <div>
                <dt className="text-[11px] tracking-[0.01em] text-faint">
                  {t("prescriptions.patientGender")}
                </dt>
                <dd className="mt-0.5 text-[13px] text-strong">
                  {payload.patient_gender ?? "—"}
                </dd>
              </div>
            ) : null}

            {payload.doctor_name ? (
              <div>
                <dt className="text-[11px] tracking-[0.01em] text-faint">
                  {t("prescriptions.doctor")}
                </dt>
                <dd className="mt-0.5 text-[13px] text-strong">
                  {payload.doctor_name}
                  {payload.doctor_registration_no
                    ? ` (${payload.doctor_registration_no})`
                    : ""}
                </dd>
              </div>
            ) : null}

            {payload.hospital_or_clinic ? (
              <div>
                <dt className="text-[11px] tracking-[0.01em] text-faint">
                  {t("prescriptions.modal.hospital")}
                </dt>
                <dd className="mt-0.5 text-[13px] text-strong">
                  {payload.hospital_or_clinic}
                </dd>
              </div>
            ) : null}

            <div>
              <dt className="text-[11px] tracking-[0.01em] text-faint">
                {t("prescriptions.issueDate")}
              </dt>
              <dd className="mt-0.5 text-[13px] text-strong">
                {formatDate(payload.issue_date)}
              </dd>
            </div>

            <div>
              <dt className="text-[11px] tracking-[0.01em] text-faint">
                {t("prescriptions.validUntil")}
              </dt>
              <dd className="mt-0.5 text-[13px] text-strong">
                {formatDate(payload.valid_until)}
              </dd>
            </div>

            <div>
              <dt className="text-[11px] tracking-[0.01em] text-faint">
                {t("prescriptions.modal.priority")}
              </dt>
              <dd className="mt-0.5 text-[13px] text-strong">
                {t(`prescriptions.priority.${payload.priority}`) ||
                  payload.priority}
              </dd>
            </div>
          </dl>

          <ul className="divide-y divide-line-soft">
            {payload.items.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-start justify-between gap-3 py-2.5"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-medium text-strong">
                    {item.medicine_name}
                  </p>
                  <p className="mt-0.5 text-[12px] text-faint">
                    {[item.dosage, item.frequency, item.duration]
                      .filter(Boolean)
                      .join(" · ") || "—"}
                  </p>
                  {item.instructions ? (
                    <p className="mt-0.5 text-[12px] text-muted-foreground">
                      {item.instructions}
                    </p>
                  ) : null}
                </div>
                <p className="shrink-0 text-[13px] text-strong tabular-nums">
                  {formatQuantity(item.quantity)}
                </p>
              </li>
            ))}
          </ul>

          {/* The notes appear only when the server put them in the
              payload. */}
          {"clinical_notes" in payload && payload.clinical_notes ? (
            <div>
              <p className="text-[11px] tracking-[0.01em] text-faint">
                {t("prescriptions.clinicalNotes")}
              </p>
              <p className="mt-1 text-[13px] leading-relaxed whitespace-pre-wrap text-body">
                {payload.clinical_notes}
              </p>
            </div>
          ) : null}

          {"diagnosed_condition" in payload && payload.diagnosed_condition ? (
            <div>
              <p className="text-[11px] tracking-[0.01em] text-faint">
                {t("prescriptions.diagnosedCondition")}
              </p>
              <p className="mt-1 text-[13px] leading-relaxed whitespace-pre-wrap text-body">
                {payload.diagnosed_condition}
              </p>
            </div>
          ) : null}
        </div>
      ) : (
        <p className="text-[13px] text-muted-foreground">
          {t("common.loading")}
        </p>
      )}
    </Modal>
  );
}
