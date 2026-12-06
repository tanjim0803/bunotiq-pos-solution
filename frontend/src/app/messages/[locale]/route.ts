import { NextResponse } from "next/server";

import { bundleFor, isLocale } from "@/lib/i18n";

/**
 * The message bundles, as a route the service worker can precache.
 *
 * The service worker fetches `/messages/en.json` and `/messages/bn.json`
 * on install, so an offline device renders in the staff member's
 * language (spec §8, skill step 8).
 */
export function GET(
  _request: Request,
  { params }: { params: Promise<{ locale: string }> },
) {
  return handle(params);
}

async function handle(params: Promise<{ locale: string }>) {
  const { locale } = await params;

  if (!isLocale(locale)) {
    return NextResponse.json(
      { error: { code: "validation.failed", message: "Unknown locale." } },
      { status: 404 },
    );
  }

  return NextResponse.json(bundleFor(locale), {
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      // The bundle is versioned by the service worker's cache name, so
      // it is safe to let the browser keep it for a while.
      "Cache-Control": "public, max-age=300",
    },
  });
}
