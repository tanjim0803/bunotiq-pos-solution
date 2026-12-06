import { AppShell } from "@/components/layout/app-shell";
import { SyncProvider } from "@/components/offline/sync-provider";

export default function DashboardLayout({
  children,
}: LayoutProps<"/">) {
  return (
    <SyncProvider>
      <AppShell>{children}</AppShell>
    </SyncProvider>
  );
}
