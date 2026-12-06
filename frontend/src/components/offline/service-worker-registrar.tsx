"use client";

import { useEffect } from "react";
import { registerServiceWorker } from "@/lib/offline/service-worker";

/**
 * Registers the service worker.
 *
 * Registration happens **after** the page has loaded, so it never
 * competes with the first paint, and a browser that refuses it still
 * gets a working app.
 */
export function ServiceWorkerRegistrar() {
  useEffect(() => {
    void registerServiceWorker();
  }, []);

  return null;
}
