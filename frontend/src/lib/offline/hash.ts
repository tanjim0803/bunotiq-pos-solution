/**
 * The canonical payload hash.
 *
 * The client and the server must agree **exactly** on this hash, or every
 * push would be a conflict. The server's rule (see
 * `backend/app/services/sync_service.py::canonical_payload_hash`) is:
 *
 * ```python
 * json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
 * ```
 *
 * and the SHA-256 of those UTF-8 bytes, prefixed with `sha256:`.
 *
 * `JSON.stringify` with a sorted-key replacer produces the same bytes for
 * the same content — with one caveat: `JSON.stringify` escapes a few
 * characters that Python's `json.dumps` does not (`"` and `\` are escaped
 * by both, but Python leaves non-ASCII alone with `ensure_ascii=False`,
 * which `JSON.stringify` also does). The one real difference is the
 * **line separator** `U+2028` and `U+2029`, which `JSON.stringify` emits
 * raw and Python emits raw too — so they agree.
 *
 * The server recomputes the hash from the payload it received and refuses
 * the operation if it differs. That is what catches an altered retry.
 */

/** The canonical JSON text for a payload — sorted keys, no whitespace. */
export function canonicalJson(value: unknown): string {
  return JSON.stringify(sortKeys(value));
}

/** A deep copy of `value` with every object's keys in sorted order. */
function sortKeys(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(sortKeys);
  }

  if (value !== null && typeof value === "object") {
    const source = value as Record<string, unknown>;
    const sorted: Record<string, unknown> = {};
    for (const key of Object.keys(source).sort()) {
      sorted[key] = sortKeys(source[key]);
    }
    return sorted;
  }

  return value;
}

/**
 * The SHA-256 of the canonical payload, as `sha256:<hex>`.
 *
 * The Web Crypto API is asynchronous, so this returns a promise. It is
 * available in every browser the app targets, and **not** in Node during
 * SSR — which is fine, because the hash is only ever computed in the
 * browser, before the first network attempt.
 */
export async function canonicalPayloadHash(
  payload: Record<string, unknown>,
): Promise<string> {
  const text = canonicalJson(payload);
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
  return `sha256:${hex}`;
}

/**
 * The SHA-256 of a string, as `sha256:<hex>`.
 *
 * Used for the local reference on a provisional receipt.
 */
export async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
