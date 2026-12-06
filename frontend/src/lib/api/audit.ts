/**
 * The audit trail.
 *
 * The backend exposes the trail as a **bare list of untyped dicts** —
 * `list[dict[str, Any]]` — because the audit table is deliberately
 * open: a new action is recorded without a schema migration. The
 * frontend types the fields it actually reads and leaves the rest
 * alone.
 *
 * **The trail is append-only.** A row is written when something
 * happens and is never edited, which is what makes it evidence.
 */

import { get } from "@/lib/offline/api";
import type { IsoDateTime } from "@/lib/api/types";

/** One row of the audit trail. */
export type AuditLog = {
  id: string;
  actor_id: string | null;
  actor_role: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  before_data: Record<string, unknown> | null;
  after_data: Record<string, unknown> | null;
  reason: string | null;
  ip_address: string | null;
  device_id: string | null;
  correlation_id: string | null;
  occurred_at: IsoDateTime;
};

/**
 * The audit trail, newest first.
 *
 * The list is deliberately unpaginated and capped by `limit` — it is a
 * screen somebody reads, not a bulk export.
 */
export function listAuditLogs(query?: {
  entity_type?: string;
  entity_id?: string;
  actor_id?: string;
  action?: string;
  limit?: number;
}): Promise<AuditLog[]> {
  return get<AuditLog[]>("/audit-logs", query);
}
