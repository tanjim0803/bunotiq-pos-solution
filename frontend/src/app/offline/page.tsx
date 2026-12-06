import { OfflineScreen } from "@/components/offline/offline-screen";

/**
 * The offline fallback.
 *
 * The service worker answers a navigation it cannot reach the network
 * for with this page. It says plainly that there is no connection, and
 * offers the way back.
 */
export default function OfflinePage() {
  return <OfflineScreen />;
}
