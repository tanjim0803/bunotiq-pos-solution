/**
 * What this installation is running.
 *
 * The application version and the schema version are **two different
 * numbers**, and the operator needs both: the first to know which
 * release they are on, the second to know whether the database matches
 * it.
 *
 * The endpoint needs `settings.general_settings`, so it is not on the
 * public health check — a version number tells an attacker which
 * advisories apply to this installation, and the health check needs no
 * session.
 */

import { get } from "@/lib/offline/api";

/** The versions, and whether they agree. */
export type SystemVersion = {
  /** The application's version, as semantic versioning. */
  app_version: string;

  /** The revision the live database is stamped with. */
  schema_version: string;

  /** The revision this build of the application expects. */
  expected_schema_version: string;

  /** Whether the two agree. */
  schema_matches: boolean;

  /** A sentence saying which way round they are wrong, when they are. */
  detail: string;
};

type Envelope<T> = { data: T };

/** Read the versions. */
export async function fetchSystemVersion(): Promise<SystemVersion> {
  const body = await get<Envelope<SystemVersion>>("/system/version");
  return body.data;
}
