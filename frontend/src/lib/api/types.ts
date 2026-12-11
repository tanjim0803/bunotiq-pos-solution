/**
 * The shared shapes the API returns.
 *
 * **Money and quantities are strings.** A JSON number is a float, and a
 * float is never money: `12.50` is twelve taka fifty poisha, and a
 * double cannot hold that exactly. The server sends the column's own
 * value — `NUMERIC(14,2)` for money, a whole `INTEGER` count for a
 * quantity — and the frontend formats it without ever parsing it into a
 * float.
 *
 * The types here are the **response** shapes. The request bodies are
 * declared next to the call that sends them, so a request that drifts
 * from its endpoint is visible at the call site.
 */

/** A `NUMERIC(14,2)` money value, as a string. */
export type Money = string;

/** A whole-unit quantity, as an integer string: `"10"`. */
export type Quantity = string;

/** A `NUMERIC(7,4)` rate or percentage value, as a string. */
export type Rate = string;

/** A calendar date, `YYYY-MM-DD`. */
export type IsoDate = string;

/** An instant, ISO-8601 with an offset. */
export type IsoDateTime = string;

/** The envelope a single resource arrives in. */
export type DataResponse<T> = {
  data: T;
};

/** A reference to another row — the shape every `*_ref` column takes. */
export type ReferenceRef = {
  id: string;
  code: string;
  name: string;
};

/** A page of results. The list endpoints return a bare list, so the page
 * metadata is carried in the response headers, not the body. */
export type PageQuery = {
  page?: number;
  page_size?: number;
};
