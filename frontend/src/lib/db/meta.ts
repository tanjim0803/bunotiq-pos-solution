/**
 * The `app_meta` store's helpers.
 *
 * The meta store holds the small facts the offline app needs before it
 * can talk to anybody: which device it is, which locale to render in, and
 * when it last synced.
 */

import { db } from "./index";
import { META_KEYS } from "./schema";
import { DEFAULT_LOCALE, isLocale, type Locale } from "@/lib/i18n";

/** Read one meta value. */
export async function getMeta(key: string): Promise<string | null> {
  const row = await db().app_meta.get(key);
  if (!row) return null;
  return row.value === null ? null : String(row.value);
}

/** Write one meta value. */
export async function setMeta(
  key: string,
  value: string | number | boolean | null,
): Promise<void> {
  await db().app_meta.put({ key, value });
}

/** The device's id, as the server issued it. */
export async function getDeviceId(): Promise<string | null> {
  return getMeta(META_KEYS.deviceId);
}

/** The device's raw key — the credential the sync requests carry. */
export async function getDeviceKey(): Promise<string | null> {
  return getMeta(META_KEYS.deviceKey);
}

/**
 * The active locale.
 *
 * It lives in `app_meta` so an offline device renders in the staff
 * member's language, with no network and no server round-trip.
 */
export async function getLocale(): Promise<Locale> {
  const value = await getMeta(META_KEYS.locale);
  return isLocale(value) ? value : DEFAULT_LOCALE;
}

/** Set the active locale. */
export async function setLocale(locale: Locale): Promise<void> {
  await setMeta(META_KEYS.locale, locale);
}

/** When the last successful sync finished, or null if never. */
export async function getLastSyncAt(): Promise<string | null> {
  return getMeta(META_KEYS.lastSyncAt);
}

/** Record a successful sync. */
export async function setLastSyncAt(at: string): Promise<void> {
  await setMeta(META_KEYS.lastSyncAt, at);
}

/** Whether the device is approved for offline operation. */
export async function isOfflineEnabled(): Promise<boolean> {
  return (await getMeta(META_KEYS.offlineEnabled)) === "true";
}

/** The device's server-side status — `pending`, `active` or `revoked`. */
export async function getDeviceStatus(): Promise<string | null> {
  return getMeta(META_KEYS.deviceStatus);
}
