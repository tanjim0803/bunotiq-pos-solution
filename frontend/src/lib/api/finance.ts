/**
 * The Finance API — cash registers, register sessions, cash movements,
 * expenses, other income and the financial ledger.
 *
 * **The close is computed, never accepted.** `closeRegisterSession` sends
 * only what the cashier **counted**; the server computes what the drawer
 * should have held from the session's own cash movements and reports the
 * variance. A client that could send the variance would be a client that
 * could lie about it.
 *
 * **The financial ledger is a register over the source records**, not a
 * replacement for them. Its rows are written by the system, never by the
 * client — so there is no `createTransaction` below, and there is not
 * supposed to be one.
 *
 * **Money crosses the wire as a string.** A JSON number is a double, and
 * a double cannot hold `0.01 + 0.02`. The figures below are the
 * server's own strings, at the column's scale.
 *
 * **The list endpoints answer with a `ListResponse` envelope** — `{ data,
 * meta }` — not a bare list. The `meta` block carries the page and the
 * total, so a page can say "showing 1 to 10 of 47" without counting
 * anything itself.
 */

import { get, patch, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDate,
  IsoDateTime,
  Money,
  Quantity,
} from "@/lib/api/types";
import { newIdempotencyKey } from "@/lib/api/purchasing";

/** The envelope a paginated list arrives in. */
export type ListResponse<T> = {
  data: T[];
  meta: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
};

// --- cash registers ------------------------------------------------------------

/** One cash register — a physical drawer. */
export type CashRegister = {
  id: string;
  name: string;
  location_id: string | null;
  is_active: boolean;
  /** The register's open session, when it has one. */
  current_session_id: string | null;
  /** `open`, `closed` or `reviewed`. */
  current_session_status: string | null;
  created_at: IsoDateTime;
};

/** The body of a cash-register create. The code is minted by the server. */
export type CashRegisterCreate = {
  name: string;
  location_id?: string | null;
  is_active?: boolean;
};

/** The cash registers. */
export function listCashRegisters(query?: {
  is_active?: boolean;
}): Promise<ListResponse<CashRegister>> {
  return get<ListResponse<CashRegister>>("/cash-registers", query);
}

/** Create a cash register. */
export function createCashRegister(
  body: CashRegisterCreate,
): Promise<DataResponse<CashRegister>> {
  return post<DataResponse<CashRegister>>("/cash-registers", body);
}

// --- register sessions ---------------------------------------------------------

/**
 * A register session — one open drawer, from the opening count to the
 * closing count.
 *
 * `status` is `open`, `closed` or `reviewed`. A `reviewed` session is one
 * whose variance a supervisor has looked at and accepted.
 */
export type RegisterSession = {
  id: string;
  cash_register_id: string;
  register_name: string | null;
  status: string;
  opened_by: string;
  opened_at: IsoDateTime;
  closed_by: string | null;
  closed_at: IsoDateTime | null;
  reviewed_by: string | null;
  reviewed_at: IsoDateTime | null;
  opening_float: Money;
  closing_counted: Money | null;
  /** The server's computation — the cash the drawer should have held. */
  expected_cash: Money;
  /** `counted - expected`. Negative is a short, positive is a surplus. */
  variance_amount: Money;
  variance_note: string | null;
  /** The session's own sales, as the session saw them. */
  total_sales_amount: Money;
  total_cash_in: Money;
  total_cash_out: Money;
};

/** The body of a register-session create. */
export type RegisterSessionCreate = {
  cash_register_id: string;
  opening_float: string;
  note?: string | null;
};

/**
 * The body of a close.
 *
 * Only what the cashier **counted** is sent. `expected_cash` and
 * `variance_amount` are absent by design: the server computes them.
 */
export type RegisterSessionClose = {
  closing_counted: string;
  variance_note?: string | null;
};

/** The register sessions, newest first. */
export function listRegisterSessions(query?: {
  cash_register_id?: string;
  status?: string;
  date_from?: IsoDate;
  date_to?: IsoDate;
  page?: number;
  page_size?: number;
}): Promise<ListResponse<RegisterSession>> {
  return get<ListResponse<RegisterSession>>("/cash-register-sessions", query);
}

/** One register session. */
export function getRegisterSession(
  id: string,
): Promise<DataResponse<RegisterSession>> {
  return get<DataResponse<RegisterSession>>(`/cash-register-sessions/${id}`);
}

/** Open a drawer. One open session per register (DEC-15). */
export function openRegisterSession(
  body: RegisterSessionCreate,
): Promise<DataResponse<RegisterSession>> {
  return post<DataResponse<RegisterSession>>("/cash-register-sessions", body);
}

/**
 * Close a drawer.
 *
 * The server computes the expected cash from the session's own movements
 * and the variance from the count. The client sends the count and
 * nothing else.
 */
export function closeRegisterSession(
  id: string,
  body: RegisterSessionClose,
): Promise<DataResponse<RegisterSession>> {
  return post<DataResponse<RegisterSession>>(
    `/cash-register-sessions/${id}/close`,
    body,
  );
}

/** Mark a closed session's variance as reviewed. */
export function reviewRegisterSession(
  id: string,
): Promise<DataResponse<RegisterSession>> {
  return post<DataResponse<RegisterSession>>(
    `/cash-register-sessions/${id}/review`,
    {},
  );
}

// --- cash movements ------------------------------------------------------------

/**
 * One movement of money through a drawer.
 *
 * `amount` is **signed** and `direction` says which way it went, so the
 * two never have to be reconciled against each other.
 */
export type CashMovement = {
  id: string;
  cash_register_session_id: string | null;
  /** `sale`, `sale_refund`, `expense`, `withdrawal`, `deposit`,
   *  `opening_float` or `closing_adjustment`. */
  movement_type: string;
  amount: Money;
  /** `in` or `out`. */
  direction: string;
  balance_after: Money;
  description: string | null;
  reference_type: string | null;
  reference_id: string | null;
  occurred_at: IsoDateTime;
  created_by: string | null;
};

/** The cash movements. */
export function listCashMovements(query?: {
  cash_register_session_id?: string;
  movement_type?: string;
  direction?: string;
  date_from?: IsoDate;
  date_to?: IsoDate;
  page?: number;
  page_size?: number;
}): Promise<ListResponse<CashMovement>> {
  return get<ListResponse<CashMovement>>("/cash-movements", query);
}

// --- expenses ------------------------------------------------------------------

/**
 * The expense categories — a **closed** vocabulary.
 *
 * `rent`, `utilities`, `salary`, `transport`, `maintenance`, `supplies` or
 * `other`. The server refuses anything else, and the client must not
 * offer it either: a category the server does not know is a category the
 * report cannot group by.
 */
export type ExpenseCategory =
  | "rent"
  | "utilities"
  | "salary"
  | "transport"
  | "maintenance"
  | "supplies"
  | "other";

/** One expense — the money the shop spent. */
export type Expense = {
  id: string;
  expense_number: string;
  expense_date: IsoDate;
  category: ExpenseCategory;
  description: string;
  payment_method_id: string;
  /** The tender's API code — `cash`, `card`, `mobile_banking` and so on. */
  payment_method_code: string | null;
  amount: Money;
  tax_amount: Money;
  vendor_name: string | null;
  receipt_number: string | null;
  /** Set when the expense was paid out of a drawer. */
  cash_register_session_id: string | null;
  /** `posted` or `cancelled`. */
  status: string;
  notes: string | null;
  created_by: string;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** The body of an expense create. */
export type ExpenseCreate = {
  expense_date: IsoDate;
  category: ExpenseCategory;
  description: string;
  amount: string;
  payment_method_id: string;
  tax_amount?: string;
  vendor_name?: string | null;
  receipt_number?: string | null;
  cash_register_session_id?: string | null;
  notes?: string | null;
};

/**
 * The body of an expense patch.
 *
 * **The amount is absent.** Money that has been recorded is not
 * rewritten: a mistake is a cancellation, and a cancellation keeps the
 * row and writes a reversing ledger entry. The server refuses an amount
 * change on a posted expense.
 */
export type ExpenseUpdate = {
  description?: string;
  category?: ExpenseCategory;
  tax_amount?: string;
  vendor_name?: string | null;
  receipt_number?: string | null;
  notes?: string | null;
};

/** The body of an expense cancellation. */
export type ExpenseCancel = {
  reason: string;
};

/** The expenses, newest first. */
export function listExpenses(query?: {
  category?: ExpenseCategory;
  status?: string;
  date_from?: IsoDate;
  date_to?: IsoDate;
  search?: string;
  page?: number;
  page_size?: number;
}): Promise<ListResponse<Expense>> {
  return get<ListResponse<Expense>>("/expenses", query);
}

/** One expense. */
export function getExpense(id: string): Promise<DataResponse<Expense>> {
  return get<DataResponse<Expense>>(`/expenses/${id}`);
}

/**
 * Record an expense.
 *
 * A **cash** expense needs an open drawer: `cash_register_session_id`
 * says which one the money left. A cash expense with no drawer is
 * refused — money that left the shop and was never recorded against a
 * drawer is cash the owner cannot reconcile.
 */
export function createExpense(
  body: ExpenseCreate,
  idempotencyKey?: string,
): Promise<DataResponse<Expense>> {
  return post<DataResponse<Expense>>("/expenses", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** Change an expense's details — never its amount. */
export function updateExpense(
  id: string,
  body: ExpenseUpdate,
): Promise<DataResponse<Expense>> {
  return patch<DataResponse<Expense>>(`/expenses/${id}`, body);
}

/**
 * Cancel a posted expense.
 *
 * The row is **kept** — its status becomes `cancelled` — and a reversing
 * cash movement and a reversing ledger row are written. A cancellation is
 * a new fact, not a deletion.
 */
export function cancelExpense(
  id: string,
  body: ExpenseCancel,
): Promise<DataResponse<Expense>> {
  return post<DataResponse<Expense>>(`/expenses/${id}/cancel`, body);
}

// --- other income --------------------------------------------------------------

/**
 * The income sources — a **closed** vocabulary.
 *
 * `sales`, `services`, `refunds` or `other`.
 */
export type IncomeSource = "sales" | "services" | "refunds" | "other";

/** One income entry — the money the shop received outside the till. */
export type IncomeEntry = {
  id: string;
  income_number: string;
  income_date: IsoDate;
  source: IncomeSource;
  description: string;
  amount: Money;
  payment_method_id: string | null;
  /** The tender's API code — `cash`, `card`, `mobile_banking` and so on. */
  payment_method_code: string | null;
  reference_type: string | null;
  reference_id: string | null;
  cash_register_session_id: string | null;
  status: string;
  notes: string | null;
  created_by: string;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** The body of an income create. */
export type IncomeCreate = {
  income_date: IsoDate;
  source: IncomeSource;
  description: string;
  amount: string;
  payment_method_id?: string | null;
  reference_type?: string | null;
  reference_id?: string | null;
  cash_register_session_id?: string | null;
  notes?: string | null;
};

/** The body of an income cancellation. */
export type IncomeCancel = {
  reason: string;
};

/** The income entries, newest first. */
export function listIncome(query?: {
  source?: IncomeSource;
  status?: string;
  date_from?: IsoDate;
  date_to?: IsoDate;
  search?: string;
  page?: number;
  page_size?: number;
}): Promise<ListResponse<IncomeEntry>> {
  return get<ListResponse<IncomeEntry>>("/income", query);
}

/** One income entry. */
export function getIncome(id: string): Promise<DataResponse<IncomeEntry>> {
  return get<DataResponse<IncomeEntry>>(`/income/${id}`);
}

/**
 * Record other income.
 *
 * A **cash** income entry writes a `deposit` cash movement in the same
 * transaction: the money arrived, and the drawer must show it.
 */
export function createIncome(
  body: IncomeCreate,
  idempotencyKey?: string,
): Promise<DataResponse<IncomeEntry>> {
  return post<DataResponse<IncomeEntry>>("/income", body, {
    "Idempotency-Key": idempotencyKey ?? newIdempotencyKey(),
  });
}

/** Cancel a posted income entry, keeping the row. */
export function cancelIncome(
  id: string,
  body: IncomeCancel,
): Promise<DataResponse<IncomeEntry>> {
  return post<DataResponse<IncomeEntry>>(`/income/${id}/cancel`, body);
}

// --- the financial ledger ------------------------------------------------------

/**
 * One row of the financial ledger.
 *
 * The ledger is a **register over** the source records — every row
 * points back at the document that carries the money. Its code is
 * `TXN-`; the customer ledger's `CTX-` is a different series and a
 * different set of facts.
 */
export type FinancialTransaction = {
  id: string;
  transaction_code: string;
  transaction_type: string;
  /** `in` or `out`. */
  direction: string;
  transaction_date: IsoDate;
  amount: Money;
  currency_code: string;
  /** `sale`, `expense`, `income`, `purchase`, `customer` or `manual`. */
  source_type: string;
  source_id: string;
  source_number: string | null;
  party_type: string | null;
  party_id: string | null;
  payment_method_id: string | null;
  cash_register_session_id: string | null;
  description: string | null;
  created_at: IsoDateTime;
};

/** The financial ledger. */
export function listTransactions(query?: {
  transaction_type?: string;
  direction?: string;
  source_type?: string;
  date_from?: IsoDate;
  date_to?: IsoDate;
  page?: number;
  page_size?: number;
}): Promise<ListResponse<FinancialTransaction>> {
  return get<ListResponse<FinancialTransaction>>("/transactions", query);
}

// --- shared vocabularies -------------------------------------------------------

/** The expense categories, in the order the table lists them. */
export const EXPENSE_CATEGORIES: ExpenseCategory[] = [
  "rent",
  "utilities",
  "salary",
  "transport",
  "maintenance",
  "supplies",
  "other",
];

/** The income sources, in the order the table lists them. */
export const INCOME_SOURCES: IncomeSource[] = [
  "sales",
  "services",
  "refunds",
  "other",
];

/**
 * The cash movement types.
 *
 * `expense` and `withdrawal` are **different acts** (F-66): an expense
 * is money the shop spent on the business, and a withdrawal is the owner
 * taking money out. The drawer tells them apart.
 */
export const CASH_MOVEMENT_TYPES = [
  "sale",
  "sale_refund",
  "expense",
  "withdrawal",
  "deposit",
  "opening_float",
  "closing_adjustment",
] as const;

/** A whole-unit quantity, as an integer string. */
export type { Quantity };
