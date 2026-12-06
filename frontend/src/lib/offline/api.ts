/**
 * The API client.
 *
 * Every request carries the session cookie. A **sync** request also
 * carries the device credential — `X-Device-Key` — because the server
 * answers a push only for a registered, approved, offline-enabled device.
 */

import { getDeviceKey } from "@/lib/db/meta";

export const API_BASE = "/api/v1";

/**
 * The name of the CSRF cookie the server sets.
 *
 * This **must** match `CSRF_COOKIE_NAME` in the backend's config
 * (`bunotiq_csrf`). Reading the wrong name is not a subtle failure:
 * every authenticated write is refused with `403 auth.csrf_failed`, and
 * the symptom reads like a permissions problem rather than a typo.
 */
export const CSRF_COOKIE_NAME = "bunotiq_csrf";

/** An error the server returned, in the shape api-contracts §1.7 fixes. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly params: Record<string, unknown>;
  readonly details: unknown[];

  constructor(
    status: number,
    code: string,
    message: string,
    params: Record<string, unknown> = {},
    details: unknown[] = [],
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.params = params;
    this.details = details;
  }

  /** Whether the device has been revoked and must purge its cache. */
  get isRevoked(): boolean {
    return this.code === "device.revoked";
  }

  /** Whether the request failed because the network is down. */
  get isOffline(): boolean {
    return this.code === "network.unreachable";
  }
}

/** The error raised when the request never reached the server. */
export const OFFLINE_ERROR_CODE = "network.unreachable";

/** The headers every request carries. */
async function baseHeaders(extra?: HeadersInit): Promise<Headers> {
  const headers = new Headers(extra);

  // The session cookie. `credentials: "include"` on the request carries it.
  const csrf = readCookie(CSRF_COOKIE_NAME);
  if (csrf) headers.set("X-CSRF-Token", csrf);

  const deviceKey = await getDeviceKey();
  if (deviceKey) headers.set("X-Device-Key", deviceKey);

  return headers;
}

/** A cookie value, or null. */
export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;

  const prefix = `${name}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

/**
 * The URL and query string of one request.
 *
 * The query is built here so that every caller — JSON or text — builds
 * it the same way.
 */
function buildUrl(
  path: string,
  query?: Record<string, string | number | boolean | undefined>,
): string {
  let url = `${API_BASE}${path}`;
  if (query) {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) params.set(key, String(value));
    }
    const qs = params.toString();
    if (qs) url += `?${qs}`;
  }
  return url;
}

/**
 * One request, answered with the raw `Response`.
 *
 * The body is **not** read here: some endpoints answer with something
 * other than JSON — a CSV download, for one — and a helper that always
 * parsed JSON would destroy them. The error body *is* parsed, because
 * an error is always JSON.
 */
async function fetchResponse(
  path: string,
  init: RequestInit & {
    query?: Record<string, string | number | boolean | undefined>;
  } = {},
): Promise<Response> {
  const { query, ...rest } = init;
  const url = buildUrl(path, query);

  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers: await baseHeaders(rest.headers),
      credentials: "include",
    });
  } catch {
    // The request never reached the server. The caller treats this as
    // "offline" and keeps the operation in the outbox.
    throw new ApiError(
      0,
      OFFLINE_ERROR_CODE,
      "The server could not be reached.",
    );
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const error = (body as { error?: Record<string, unknown> } | null)?.error;
    throw new ApiError(
      response.status,
      (error?.code as string) ?? "unknown",
      (error?.message as string) ?? "The request failed.",
      (error?.params as Record<string, unknown>) ?? {},
      (error?.details as unknown[]) ?? [],
    );
  }

  return response;
}

/** One request. */
export async function request<T>(
  path: string,
  init: RequestInit & {
    query?: Record<string, string | number | boolean | undefined>;
  } = {},
): Promise<T> {
  const response = await fetchResponse(path, init);

  if (response.status === 204) {
    return undefined as T;
  }

  const body = await response.json().catch(() => null);
  return body as T;
}

/**
 * One request, answered with text.
 *
 * Used by the endpoints that answer with something other than JSON —
 * the report CSV, for one. The text is returned **exactly as the server
 * wrote it**: no reformatting, because a CSV that re-renders
 * `48250.00` as `48250` has lost the two decimals, and a spreadsheet
 * will then read it as a different number.
 */
export async function getText(
  path: string,
  query?: Record<string, string | number | boolean | undefined>,
): Promise<string> {
  const response = await fetchResponse(path, { method: "GET", query });
  return response.text();
}

/** A GET. */
export function get<T>(
  path: string,
  query?: Record<string, string | number | boolean | undefined>,
): Promise<T> {
  return request<T>(path, { method: "GET", query });
}

/** A POST. */
export function post<T>(
  path: string,
  body?: unknown,
  headers?: HeadersInit,
): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(headers ?? {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** A PUT. */
export function put<T>(
  path: string,
  body?: unknown,
  headers?: HeadersInit,
): Promise<T> {
  return request<T>(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...(headers ?? {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/**
 * A PATCH.
 *
 * The body holds **only** the fields that changed. The server treats an
 * omitted field as "leave it alone", so a PATCH never clears a field by
 * accident.
 */
export function patch<T>(
  path: string,
  body?: unknown,
  headers?: HeadersInit,
): Promise<T> {
  return request<T>(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...(headers ?? {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** A DELETE. */
export function del<T>(
  path: string,
  headers?: HeadersInit,
): Promise<T> {
  return request<T>(path, { method: "DELETE", headers });
}

/**
 * A multipart upload.
 *
 * The `Content-Type` is **not** set: the browser must add it, with the
 * multipart boundary. Setting it by hand produces a body the server
 * cannot parse.
 */
export function upload<T>(
  path: string,
  form: FormData,
  headers?: HeadersInit,
): Promise<T> {
  return request<T>(path, { method: "POST", body: form, headers });
}
