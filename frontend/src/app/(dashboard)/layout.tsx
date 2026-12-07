import { AppShell } from "@/components/layout/app-shell";
import { SyncProvider } from "@/components/offline/sync-provider";
import { SessionProvider } from "@/components/auth/session-provider";
import { BusinessSettingsProvider } from "@/components/settings/business-settings-provider";

export default function DashboardLayout({
  children,
}: LayoutProps<"/">) {
  return (
    <SessionProvider>
      <BusinessSettingsProvider>
        <SyncProvider>
          <AppShell>{children}</AppShell>
        </SyncProvider>
      </BusinessSettingsProvider>
    </SessionProvider>
  );
}
