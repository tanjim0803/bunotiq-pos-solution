"use client";

/**
 * The cash register page.
 *
 * The page shows **one open drawer**: the session that is open now.
 * The register's cash movements are the session's own movements, so the
 * drawer and its movements are read together.
 *
 * **The close is computed, never accepted.** The close dialog asks only
 * for what the cashier **counted**. The server works out what the drawer
 * should have held from the session's own movements and reports the
 * variance — so a client that could send the variance would be a client
 * that could lie about it. The variance shown here is the server's.
 */

import { useMemo, useState } from "react";
import {
  ArrowDownRight,
  Banknote,
  Clock,
  DollarSign,
  Download,
  Lock,
  ShoppingCart,
  TrendingDown,
  Unlock,
  type LucideIcon,
} from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { ActionButton } from "@/components/ui/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { Pagination } from "@/components/inventory/pagination";
import { Modal } from "@/components/inventory/modal";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/inventory/modal-fields";
import { ResourceState } from "@/components/ui/resource-state";
import { useMessages } from "@/components/offline/message-provider";
import { useResource } from "@/hooks/use-resource";
import {
  closeRegisterSession,
  listCashMovements,
  listCashRegisters,
  listRegisterSessions,
  openRegisterSession,
  type CashMovement,
  type CashRegister,
} from "@/lib/api/finance";
import {
  formatCurrency,
  formatDateTime,
  formatSignedCurrency,
} from "@/lib/format";
import { cn } from "@/lib/utils";

const pageSize = 10;

/** The tone and icon a movement type wears. */
const movementConfig: Record<
  string,
  { icon: LucideIcon; className: string }
> = {
  opening_float: { icon: DollarSign, className: "bg-info/12 text-info" },
  sale: { icon: ShoppingCart, className: "bg-positive/12 text-positive" },
  sale_refund: { icon: ArrowDownRight, className: "bg-negative/12 text-negative" },
  expense: { icon: TrendingDown, className: "bg-negative/12 text-negative" },
  withdrawal: { icon: ArrowDownRight, className: "bg-negative/12 text-negative" },
  deposit: { icon: Banknote, className: "bg-positive/12 text-positive" },
  closing_adjustment: { icon: Lock, className: "bg-info/12 text-info" },
};

export default function CashRegisterPage() {
  const { t, locale } = useMessages();

  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [closeOpen, setCloseOpen] = useState(false);
  const [openOpen, setOpenOpen] = useState(false);

  const registers = useResource(() => listCashRegisters(), []);

  // The **open** session, across every register. There is one open
  // session per register (DEC-15), so a drawer that is open is the one
  // the till is working against.
  const sessions = useResource(
    () => listRegisterSessions({ status: "open", page_size: 100 }),
    [],
  );

  const openSession = sessions.data?.data?.[0] ?? null;

  const movements = useResource(
    () =>
      openSession
        ? listCashMovements({
            cash_register_session_id: openSession.id,
            page,
            page_size: pageSize,
          })
        : Promise.resolve({ data: [], meta: { page: 1, page_size: pageSize, total: 0, total_pages: 1 } }),
    [openSession?.id, page],
  );

  const total = movements.data?.meta.total ?? 0;
  const totalPages = movements.data?.meta.total_pages ?? 1;

  // The search is over the movements on screen: the movements endpoint
  // has no search parameter, and a drawer that filters what it is
  // looking at is the behaviour the cashier expects.
  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    const all = movements.data?.data ?? [];
    if (!term) return all;

    return all.filter((row) =>
      (row.description ?? "").toLowerCase().includes(term),
    );
  }, [movements.data, query]);

  const columns: TableColumn<CashMovement>[] = [
    {
      header: t("finance.movements.type"),
      cell: (row) => {
        const config = movementConfig[row.movement_type] ?? {
          icon: Banknote,
          className: "bg-surface-hover text-subtle",
        };
        const Icon = config.icon;

        return (
          <span className="flex items-center gap-2.5 whitespace-nowrap">
            <span
              className={cn(
                "grid size-7 shrink-0 place-items-center rounded-sm",
                config.className
              )}
            >
              <Icon className="size-3.5" strokeWidth={2} />
            </span>
            <span className="text-[13px] font-medium text-strong">
              {t(`finance.movements.type.${row.movement_type}`)}
            </span>
          </span>
        );
      },
    },
    {
      header: t("finance.expenses.description"),
      cell: (row) => (
        <span className="text-[13px] whitespace-nowrap text-body">
          {row.description ?? "—"}
        </span>
      ),
    },
    {
      header: t("finance.payments.amount"),
      align: "right",
      cell: (row) => (
        <span
          className={cn(
            "text-[13px] font-semibold whitespace-nowrap tabular-nums",
            row.direction === "in" ? "text-positive" : "text-negative"
          )}
        >
          {formatSignedCurrency(row.amount, locale)}
        </span>
      ),
    },
    {
      header: t("finance.movements.balanceAfter"),
      align: "right",
      cell: (row) => (
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong tabular-nums">
          {formatCurrency(row.balance_after, locale)}
        </span>
      ),
    },
    {
      header: t("common.date"),
      cell: (row) => (
        <span className="text-[12.5px] whitespace-nowrap text-faint">
          {formatDateTime(row.occurred_at, locale)}
        </span>
      ),
    },
  ];

  const registerName = useMemo(() => {
    if (!openSession) return null;
    const register = (registers.data?.data ?? []).find(
      (row: CashRegister) => row.id === openSession.cash_register_id,
    );
    return register?.name ?? openSession.register_name;
  }, [openSession, registers.data]);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("finance.cashRegister.title")}
        description={t("finance.cashRegister.subtitle")}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              {t("reports.export")}
            </ActionButton>
            {openSession ? (
              <ActionButton variant="primary" onClick={() => setCloseOpen(true)}>
                <Lock className="size-4" strokeWidth={2.2} />
                {t("finance.cashRegister.closeRegister")}
              </ActionButton>
            ) : (
              <ActionButton variant="primary" onClick={() => setOpenOpen(true)}>
                <Unlock className="size-4" strokeWidth={2.2} />
                {t("finance.cashRegister.openRegister")}
              </ActionButton>
            )}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            {t("finance.cashRegister.openingBalance")}
          </p>
          <p className="mt-2.5 text-[26px] leading-none font-semibold tracking-tight text-foreground tabular-nums">
            {formatCurrency(openSession?.opening_float ?? "0", locale)}
          </p>
        </div>

        <div className="rounded-lg border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            {t("finance.cashRegister.currentBalance")}
          </p>
          <p className="mt-2.5 text-[26px] leading-none font-semibold tracking-tight text-positive tabular-nums">
            {formatCurrency(openSession?.expected_cash ?? "0", locale)}
          </p>
        </div>

        <div className="rounded-lg border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            {t("common.status")}
          </p>
          <p className="mt-3.5 flex items-center gap-2 text-[20px] leading-none font-semibold tracking-tight text-positive">
            <span className="size-2.5 rounded-full bg-positive" />
            {openSession ? t("finance.cashRegister.open") : t("common.none")}
          </p>
        </div>

        <div className="rounded-lg border border-line bg-panel p-4">
          <p className="text-[12.5px] font-medium text-subtle">
            {t("finance.cashRegister.openedBy")}
          </p>
          <p className="mt-2.5 text-[15px] leading-none font-semibold text-strong">
            {registerName ?? "—"}
          </p>
          {openSession ? (
            <p className="mt-2 flex items-center gap-1.5 text-[11.5px] text-faint">
              <Clock className="size-3.5 shrink-0" strokeWidth={1.9} />
              {formatDateTime(openSession.opened_at, locale)}
            </p>
          ) : null}
        </div>
      </div>

      <Toolbar>
        <SearchField
          placeholder={t("common.search")}
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          ariaLabel={t("common.search")}
        />
      </Toolbar>

      <ResourceState
        loading={movements.loading}
        error={movements.error}
        empty={visible.length === 0}
        hasRows={visible.length > 0}
        emptyMessage={t("finance.cashRegister.empty")}
        onRetry={movements.reload}
      >
        <DataTable
          columns={columns}
          rows={visible}
          getRowKey={(row) => row.id}
          minWidth="min-w-[1020px]"
          emptyMessage={t("finance.cashRegister.empty")}
          footer={
            <Pagination
              summary={`${page} / ${totalPages} · ${total}`}
              page={page}
              totalPages={totalPages}
              onPageChange={setPage}
            />
          }
        />
      </ResourceState>

      <CloseRegisterModal
        open={closeOpen}
        sessionId={openSession?.id ?? null}
        onClose={() => setCloseOpen(false)}
        onSaved={() => {
          sessions.reload();
          movements.reload();
        }}
      />

      <OpenRegisterModal
        open={openOpen}
        registers={registers.data?.data ?? []}
        onClose={() => setOpenOpen(false)}
        onSaved={sessions.reload}
      />
    </div>
  );
}

/**
 * The close dialog.
 *
 * **Only what the cashier counted is asked for.** The expected cash and
 * the variance are the server's; the dialog has no field for them.
 */
function CloseRegisterModal({
  open,
  sessionId,
  onClose,
  onSaved,
}: {
  open: boolean;
  sessionId: string | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useMessages();

  const [counted, setCounted] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(): boolean {
    if (!sessionId) return false;
    if (!counted || Number(counted) < 0) {
      setError(t("common.requiredField"));
      return false;
    }

    setBusy(true);
    setError(null);

    void closeRegisterSession(sessionId, {
      closing_counted: counted,
      variance_note: note.trim() || null,
    })
      .then(() => {
        onSaved();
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

    return false;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("finance.cashRegister.closeTitle")}
      size="md"
      submitLabel={busy ? t("common.loading") : t("common.save")}
      onSubmit={handleSubmit}
    >
      {error ? (
        <p className="rounded-md border border-negative/25 bg-negative/[0.04] px-3 py-2 text-[12.5px] text-negative">
          {error}
        </p>
      ) : null}

      <p className="text-[12.5px] text-body">
        {t("finance.cashRegister.closeHelp")}
      </p>

      <TextField
        label={t("finance.cashRegister.countedCash")}
        type="number"
        min="0"
        step="0.01"
        value={counted}
        onChange={(event) => setCounted(event.target.value)}
        placeholder="0.00"
      />

      <TextAreaField
        label={t("finance.cashRegister.varianceNote")}
        value={note}
        onChange={(event) => setNote(event.target.value)}
        rows={3}
      />
    </Modal>
  );
}

/** The open dialog — a new drawer, with its opening float. */
function OpenRegisterModal({
  open,
  registers,
  onClose,
  onSaved,
}: {
  open: boolean;
  registers: CashRegister[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useMessages();

  const [registerId, setRegisterId] = useState("");
  const [openingFloat, setOpeningFloat] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const options = registers
    .filter((register) => register.is_active)
    .map((register) => ({ value: register.id, label: register.name }));

  function handleSubmit(): boolean {
    if (!registerId) {
      setError(t("common.requiredField"));
      return false;
    }

    setBusy(true);
    setError(null);

    void openRegisterSession({
      cash_register_id: registerId,
      opening_float: openingFloat || "0",
    })
      .then(() => {
        onSaved();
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

    return false;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("finance.cashRegister.openTitle")}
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
        label={t("finance.cashRegister.selectRegister")}
        value={registerId}
        onChange={(event) => setRegisterId(event.target.value)}
        options={options}
        placeholder={t("finance.cashRegister.selectRegister")}
      />

      <TextField
        label={t("finance.cashRegister.openingFloat")}
        type="number"
        min="0"
        step="0.01"
        value={openingFloat}
        onChange={(event) => setOpeningFloat(event.target.value)}
        placeholder="0.00"
      />
    </Modal>
  );
}
