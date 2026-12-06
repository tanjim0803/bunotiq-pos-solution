/**
 * The customers API.
 *
 * **The customer code is never sent.** The server mints `CUS-{NNNN}`
 * from the `customer` sequence, so a client that sends one is sending
 * something the server will ignore.
 *
 * **`current_balance` and `total_purchases` are derived.** They arrive
 * with every customer, computed from the ledger at read time. The
 * frontend never adds them up and never stores them.
 */

import { get, patch, post } from "@/lib/offline/api";
import type {
  DataResponse,
  IsoDate,
  IsoDateTime,
  Money,
} from "@/lib/api/types";

/** One customer group. */
export type CustomerGroup = {
  id: string;
  code: string;
  name: string;
  discount_percent: string;
  max_discount_percent: string;
  credit_limit: Money;
  is_default: boolean;
  is_active: boolean;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One customer. */
export type Customer = {
  id: string;
  customer_code: string;
  name: string;
  customer_type: string;
  customer_group_id: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  credit_limit: Money;
  is_active: boolean;
  /** Derived from the ledger at read time. */
  current_balance: Money;
  /** Derived from the ledger at read time. */
  total_purchases: Money;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
};

/** One customer, in full. */
export type CustomerDetail = Customer & {
  gender: string | null;
  notes: string | null;
  deleted_at: IsoDateTime | null;
};

/** One row of the customer ledger. */
export type CustomerTransaction = {
  id: string;
  transaction_number: string;
  customer_id: string;
  transaction_type: string;
  debit_amount: Money;
  credit_amount: Money;
  balance_after: Money;
  reference_type: string;
  reference_id: string | null;
  reference_number: string | null;
  business_date: IsoDate;
  occurred_at: IsoDateTime;
  notes: string | null;
  created_by: string | null;
};

/** The body of a customer create. */
export type CustomerCreate = {
  name: string;
  customer_type?: string;
  customer_group_id?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  gender?: string | null;
  credit_limit?: string;
  notes?: string | null;
  is_active?: boolean;
};

/** The body of a customer patch. Every field is optional. */
export type CustomerUpdate = Partial<CustomerCreate>;

/** The body of a customer-group create. */
export type CustomerGroupCreate = {
  code: string;
  name: string;
  discount_percent?: string;
  max_discount_percent?: string;
  credit_limit?: string;
  is_default?: boolean;
  is_active?: boolean;
};

/** The body of a customer-group patch. Every field is optional. */
export type CustomerGroupUpdate = Partial<Omit<CustomerGroupCreate, "code">>;

/** The customers, newest first. */
export function listCustomers(query?: {
  search?: string;
  customer_group_id?: string;
  is_active?: boolean;
  page?: number;
  page_size?: number;
}): Promise<Customer[]> {
  return get<Customer[]>("/customers", query);
}

/** One customer. */
export function getCustomer(id: string): Promise<DataResponse<CustomerDetail>> {
  return get<DataResponse<CustomerDetail>>(`/customers/${id}`);
}

/** Create a customer. The code is minted by the server. */
export function createCustomer(
  body: CustomerCreate,
): Promise<DataResponse<CustomerDetail>> {
  return post<DataResponse<CustomerDetail>>("/customers", body);
}

/** Change a customer. */
export function updateCustomer(
  id: string,
  body: CustomerUpdate,
): Promise<DataResponse<CustomerDetail>> {
  return patch<DataResponse<CustomerDetail>>(`/customers/${id}`, body);
}

/** One customer's ledger, newest first. */
export function listCustomerTransactions(
  id: string,
  query?: { page?: number; page_size?: number },
): Promise<CustomerTransaction[]> {
  return get<CustomerTransaction[]>(`/customers/${id}/transactions`, query);
}

/** The customer groups. */
export function listCustomerGroups(query?: {
  include_inactive?: boolean;
}): Promise<CustomerGroup[]> {
  return get<CustomerGroup[]>("/customer-groups", query);
}

/** Create a customer group. */
export function createCustomerGroup(
  body: CustomerGroupCreate,
): Promise<DataResponse<CustomerGroup>> {
  return post<DataResponse<CustomerGroup>>("/customer-groups", body);
}

/** Change a customer group. */
export function updateCustomerGroup(
  id: string,
  body: CustomerGroupUpdate,
): Promise<DataResponse<CustomerGroup>> {
  return patch<DataResponse<CustomerGroup>>(`/customer-groups/${id}`, body);
}

/** The customer ledger, across every customer. */
export function listCustomerTransactionsGlobal(query?: {
  customer_id?: string;
  transaction_type?: string;
  page?: number;
  page_size?: number;
}): Promise<CustomerTransaction[]> {
  return get<CustomerTransaction[]>("/customer-transactions", query);
}
