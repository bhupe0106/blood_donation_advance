"use client";

import { AlertTriangle, Inbox, ShieldAlert } from "lucide-react";

import { Alert, Button, Card, CardContent, Skeleton } from "@/components/ui/primitives";
import { ApiError } from "@/lib/api";

export function PageLoading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-4">
      <Skeleton className="h-24 w-full" />
      <div className="grid gap-4 md:grid-cols-3">
        {Array.from({ length: rows }).map((_, index) => (
          <Skeleton key={index} className="h-28 w-full" />
        ))}
      </div>
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

export function QueryError({ error, retry }: { error: unknown; retry?: () => void }) {
  const apiError = error as ApiError;
  const message = apiError?.message ?? "Could not load this data.";
  const code = apiError?.code;
  const status = apiError?.status;

  if (status === 403 || code === "no_facility" || code === "facility_required") {
    return (
      <Alert tone="amber" title="Access or facility scope required">
        <p>{message}</p>
        <p className="mt-1 text-xs">
          Some views require a verified facility membership. Ask a facility manager or platform administrator to add
          you to the correct facility.
        </p>
      </Alert>
    );
  }

  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
        <span className="rounded-full bg-red-50 p-3 text-red-600 dark:bg-red-950/40 dark:text-red-300">
          <AlertTriangle className="h-5 w-5" />
        </span>
        <div>
          <p className="font-semibold">Something went wrong</p>
          <p className="mt-1 max-w-md text-sm text-muted-foreground">{message}</p>
        </div>
        {retry ? (
          <Button variant="outline" size="sm" onClick={retry}>
            Try again
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function EmptyPanel({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
        <span className="rounded-full bg-muted p-3 text-muted-foreground">{icon ?? <Inbox className="h-5 w-5" />}</span>
        <div>
          <p className="font-semibold">{title}</p>
          {description ? <p className="mt-1 max-w-md text-sm text-muted-foreground">{description}</p> : null}
        </div>
        {action}
      </CardContent>
    </Card>
  );
}

export function ClinicalBoundary({ className }: { className?: string }) {
  return (
    <div className={`flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100 ${className ?? ""}`}>
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
      <p>
        LifeLink AI supports coordination only. It does not determine clinical eligibility, interpret test results,
        guarantee stock, or replace qualified healthcare professionals. For an emergency, contact local emergency
        services.
      </p>
    </div>
  );
}
