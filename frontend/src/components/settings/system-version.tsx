"use client";

/**
 * What this installation is running.
 *
 * **The warning is the point.** When the database and the code do not
 * agree about the shape of the data, the till is going to fail in
 * ways that look like bugs. Showing the operator the two versions —
 * and saying *which way round* they are wrong — turns a mystery into
 * a decision they can act on.
 *
 * The banner is deliberately loud when the schema does not match. A
 * shop that cannot sell is an emergency, and an emergency that is
 * visible on the screen is handled faster than one that is not.
 */

import { useEffect, useState } from "react";
import { CircleCheck, TriangleAlert } from "lucide-react";
import { fetchSystemVersion, type SystemVersion } from "@/lib/api/system";

export function SystemVersion() {
  const [version, setVersion] = useState<SystemVersion | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      try {
        const result = await fetchSystemVersion();
        if (!cancelled) setVersion(result);
      } catch {
        // The endpoint needs a permission the caller may not hold. That
        // is not an error worth a banner — the versions are simply not
        // shown to this user.
        if (!cancelled) setFailed(true);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  if (failed) return null;

  if (!version) {
    return (
      <p className="text-[12px] text-faint">Reading the version…</p>
    );
  }

  if (!version.schema_matches) {
    return (
      <div className="rounded-md border border-negative/30 bg-negative/10 p-3">
        <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-negative">
          <TriangleAlert className="size-3.5 shrink-0" strokeWidth={2.2} />
          The database and this application do not match
        </p>
        <p className="mt-1.5 text-[12px] leading-relaxed text-subtle">
          {version.detail}
        </p>
        <dl className="mt-2 grid gap-x-4 gap-y-1 text-[11.5px] sm:grid-cols-3">
          <div>
            <dt className="text-faint">Application</dt>
            <dd className="font-medium text-strong tabular-nums">
              {version.app_version}
            </dd>
          </div>
          <div>
            <dt className="text-faint">Database schema</dt>
            <dd className="font-medium text-strong tabular-nums">
              {version.schema_version || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-faint">Expected schema</dt>
            <dd className="font-medium text-strong tabular-nums">
              {version.expected_schema_version}
            </dd>
          </div>
        </dl>
      </div>
    );
  }

  return (
    <div className="rounded-md border border-line-soft bg-surface-soft p-3">
      <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-strong">
        <CircleCheck className="size-3.5 shrink-0 text-positive" strokeWidth={2.2} />
        This installation is up to date
      </p>
      <dl className="mt-2 grid gap-x-4 gap-y-1 text-[11.5px] sm:grid-cols-3">
        <div>
          <dt className="text-faint">Application</dt>
          <dd className="font-medium text-strong tabular-nums">
            {version.app_version}
          </dd>
        </div>
        <div>
          <dt className="text-faint">Database schema</dt>
          <dd className="font-medium text-strong tabular-nums">
            {version.schema_version}
          </dd>
        </div>
        <div>
          <dt className="text-faint">Status</dt>
          <dd className="font-medium text-positive">The versions match</dd>
        </div>
      </dl>
    </div>
  );
}
