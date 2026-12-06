"use client";

import { CheckCircle2, MailWarning } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Alert, Button, Spinner } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";

function VerifyEmailInner() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [status, setStatus] = useState<"idle" | "loading" | "success" | "error">("idle");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    async function verify() {
      setStatus("loading");
      try {
        await api.post("/auth/verify-email/", { token });
        if (!cancelled) {
          setStatus("success");
          setMessage("Your email is verified. You can now create requests and receive invitations.");
        }
      } catch (caught) {
        if (!cancelled) {
          setStatus("error");
          setMessage((caught as ApiError).message);
        }
      }
    }
    void verify();
    return () => {
      cancelled = true;
    };
  }, [token]);

  if (!token) {
    return (
      <div>
        <Alert tone="amber" title="Verification token missing">
          Open the verification link from your email, or sign in and request a new message from account settings.
        </Alert>
        <Link href="/login">
          <Button className="mt-4 w-full">Go to sign in</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="text-center">
      {status === "loading" || status === "idle" ? (
        <>
          <Spinner className="mx-auto h-8 w-8" />
          <h1 className="mt-4 text-2xl font-bold">Verifying your email…</h1>
        </>
      ) : null}
      {status === "success" ? (
        <>
          <span className="mx-auto inline-flex rounded-full bg-emerald-100 p-4 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
            <CheckCircle2 className="h-8 w-8" />
          </span>
          <h1 className="mt-4 text-2xl font-bold">Email verified</h1>
          <p className="mt-2 text-sm text-muted-foreground">{message}</p>
          <Link href="/login">
            <Button className="mt-5 w-full">Continue to sign in</Button>
          </Link>
        </>
      ) : null}
      {status === "error" ? (
        <>
          <span className="mx-auto inline-flex rounded-full bg-red-100 p-4 text-red-700 dark:bg-red-950/50 dark:text-red-300">
            <MailWarning className="h-8 w-8" />
          </span>
          <h1 className="mt-4 text-2xl font-bold">Verification failed</h1>
          <p className="mt-2 text-sm text-muted-foreground">{message}</p>
          <Link href="/login">
            <Button className="mt-5 w-full">Go to sign in</Button>
          </Link>
        </>
      ) : null}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-2xl bg-muted" />}>
      <VerifyEmailInner />
    </Suspense>
  );
}
