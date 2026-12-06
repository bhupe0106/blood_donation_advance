import { CloudOff, RefreshCw } from "lucide-react";
import Link from "next/link";

export const metadata = {
  title: "Offline · LifeLink AI",
};

export default function OfflinePage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-6 py-12">
      <div className="w-full max-w-md space-y-5 rounded-2xl border bg-card p-8 text-center shadow-premium">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#DC2626]/10 text-[#DC2626]">
          <CloudOff className="h-7 w-7" />
        </span>
        <div className="space-y-2">
          <h1 className="text-2xl font-bold tracking-tight">You are offline</h1>
          <p className="text-sm text-muted-foreground">
            LifeLink AI could not reach the network. Cached pages remain readable, but live requests, inventory and
            messages need a connection.
          </p>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-left text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
          <p className="font-semibold">Medical emergencies</p>
          <p className="mt-1">
            Do not wait for this app to reconnect. Call your local emergency number or the treating hospital directly.
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:justify-center">
          <Link
            href="/dashboard"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#DC2626] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#B91C1C]"
          >
            <RefreshCw className="h-4 w-4" /> Try the dashboard
          </Link>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-xl border px-4 py-2.5 text-sm font-semibold transition hover:bg-muted"
          >
            Go to home page
          </Link>
        </div>

        <p className="text-[11px] leading-relaxed text-muted-foreground">
          Any action you started while offline was not submitted. Re-check the request state after reconnecting.
        </p>
      </div>
    </main>
  );
}
