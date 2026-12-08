/**
 * The notifications API.
 *
 * **The inbox is per person, and the server enforces that.** The list is
 * read from `notification_recipients` — the server's table of *who each
 * notification was addressed to* — and the query is bounded by the
 * caller's own id. So this client sends no member id and no filter that
 * could widen the inbox: there is no way to ask for somebody else's
 * notifications, because the server will not answer the question.
 *
 * **The content is a catalogue key, not a display string.** The server
 * sends `title` and `message_key` — names of entries in the frontend's
 * message catalogue — and `message_params` carrying their parameters. It
 * never sends an English sentence for the screen to print (api-contracts
 * §1.3). So this module types them as **keys**, and the screen renders
 * them through `t()`. A key the catalogue does not hold is rendered as
 * the key itself rather than as a blank space or a invented sentence —
 * the frontend never invents a title for a notification whose key it
 * does not hold (F-111).
 *
 * **Reading is not the same as acting.** `read_at` and `dismissed_at`
 * live on the recipient row and are set by the member who owns it. A
 * dismissed notification leaves the inbox but is not deleted — it is
 * still there when `include_dismissed` asks for it.
 *
 * **The preferences are the server's.** They are the
 * `staff_members.notification_preferences` JSONB column, and the
 * endpoints take no member id: the row written is the caller's own.
 */

import { get, patch, post } from "@/lib/offline/api";
import type { DataResponse, IsoDateTime } from "@/lib/api/types";

/**
 * The kinds of notification the server raises.
 *
 * These are the **server's** types, not the frontend's — the vocabulary
 * belongs to the contract, and a screen that invented a sixth would
 * offer a filter the server has no answer for.
 */
export const NOTIFICATION_TYPES = [
  "low_stock",
  "expiry",
  "sale",
  "purchase",
  "system",
] as const;

export type NotificationType = (typeof NOTIFICATION_TYPES)[number];

/**
 * The severities.
 *
 * `info` is a note, `warning` wants attention, and `critical` is the
 * thing that must not be missed.
 */
export const NOTIFICATION_SEVERITIES = ["info", "warning", "critical"] as const;

export type NotificationSeverity = (typeof NOTIFICATION_SEVERITIES)[number];

/**
 * One notification, as the caller's inbox shows it.
 *
 * **`title` and `message_key` are catalogue keys.** They are not
 * sentences, and the frontend does not print them as they stand — it
 * renders them through the message catalogue.
 */
export type NotificationItem = {
  id: string;
  notification_type: NotificationType;
  severity: NotificationSeverity;
  /** A catalogue key, not a display string. */
  title: string;
  /** A catalogue key, not a display string. */
  message_key: string;
  /** The parameters for the message key. */
  message_params: Record<string, unknown>;
  /** What the notification is about. */
  reference_type: string | null;
  /** The row it is about. */
  reference_id: string | null;
  /** The entity it names. */
  entity_type: string | null;
  /** The named entity. */
  entity_id: string | null;
  /** Whether the member may dismiss this notification. */
  is_dismissible: boolean;
  /** When the notification stops applying. */
  expires_at: IsoDateTime | null;
  /** When it was raised. */
  created_at: IsoDateTime;
  /** When it was delivered. */
  delivered_at: IsoDateTime;
  /** When it was read. Null means unread. */
  read_at: IsoDateTime | null;
  /** When it was dismissed. */
  dismissed_at: IsoDateTime | null;
  is_read: boolean;
  is_dismissed: boolean;
};

/**
 * The caller's own preferences.
 *
 * **Every key in the closed set is present**, whatever the column
 * happens to hold — so the screen's toggles always have a value to
 * show, and a member who has never visited the settings screen sees the
 * same shape as one who has turned everything off.
 */
export type NotificationPreferences = Record<string, boolean>;

/** The answer to a read or a dismiss. */
export type NotificationActionResult = {
  status: "read" | "dismissed";
};

/**
 * The caller's own notifications, newest first.
 *
 * The filters are the **server's** filters, so a page that says there
 * are more behind it is telling the truth.
 */
export function listNotifications(query?: {
  unread_only?: boolean;
  type?: NotificationType;
  severity?: NotificationSeverity;
  include_dismissed?: boolean;
  page?: number;
  page_size?: number;
}): Promise<DataResponse<NotificationItem[]>> {
  return get<DataResponse<NotificationItem[]>>("/notifications", query);
}

/** How many notifications the caller has not read. */
export function getUnreadCount(): Promise<{ unread_count: number }> {
  return get<{ unread_count: number }>("/notifications/unread-count");
}

/**
 * Mark one of the caller's notifications as read.
 *
 * **Reading it twice is not an error.** The second call leaves the first
 * reading's timestamp alone.
 */
export function markNotificationRead(
  id: string,
): Promise<NotificationActionResult> {
  return post<NotificationActionResult>(`/notifications/${id}/read`);
}

/**
 * Dismiss one of the caller's notifications.
 *
 * **Dismissing also reads it**, and it leaves the inbox — but it is not
 * deleted, and `include_dismissed` still shows it.
 */
export function dismissNotification(
  id: string,
): Promise<NotificationActionResult> {
  return post<NotificationActionResult>(`/notifications/${id}/dismiss`);
}

/**
 * The answer to a preferences read or write.
 *
 * **It is not a `DataResponse`.** The endpoint answers with the
 * `preferences` object itself, so the shape here is the shape on the
 * wire — `{ "preferences": { … } }`.
 */
export type NotificationPreferencesResponse = {
  preferences: NotificationPreferences;
};

/** The caller's own notification preferences. */
export function getNotificationPreferences(): Promise<NotificationPreferencesResponse> {
  return get<NotificationPreferencesResponse>("/notifications/preferences");
}

/**
 * Change the caller's own notification preferences.
 *
 * **The body is a merge, not a replacement.** The keys it omits keep
 * their stored value, so a client that sends one toggle does not
 * silently clear the rest. An unknown key is refused by the server with
 * `422 validation.failed` — a setting that is stored and never read is a
 * setting that does nothing.
 */
export function updateNotificationPreferences(
  preferences: NotificationPreferences,
): Promise<NotificationPreferencesResponse> {
  return patch<NotificationPreferencesResponse>(
    "/notifications/preferences",
    { preferences },
  );
}
