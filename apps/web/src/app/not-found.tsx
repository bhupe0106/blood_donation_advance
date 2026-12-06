import { Compass, Home } from "lucide-react";
import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-6 py-12">
      <div className="w-full max-w-md space-y-5 rounded-2xl border bg-card p-8 text-center shadow-premium">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#DC2626]/10 text-[#DC2626]">
          <Compass className="h-7 w-7" />
        </span>
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">404</p>
          <h1 className="text-2xl font-bold tracking-tight">Page not found</h1>
          <p className="text-sm text-muted-foreground">
            The page you followed does not exist, or you no longer have access to it. Records may also have been removed
            under a privacy request.
          </p>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row sm:justify-center">
          <Link
            href="/dashboard"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#DC2626] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#B91C1C]"
          >
            <Home className="h-4 w-4" /> Go to dashboard
          </Link>
          <Link
            href="/support"
            className="inline-flex items-center justify-center rounded-xl border px-4 py-2.5 text-sm font-semibold transition hover:bg-muted"
          >
            Contact support
          </Link>
        </div>
      </div>
    </main>
  );
}
