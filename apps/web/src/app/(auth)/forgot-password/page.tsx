"use client";

import { ArrowLeft, KeyRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Alert, Button, Field, Input } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [devToken, setDevToken] = useState("");
  const [error, setError] = useState("");

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const response = await api.post<{ message: string; dev_reset_token?: string }>("/auth/password-reset/", { email });
      setMessage(response.message ?? "If the account exists, a reset link has been sent.");
      setDevToken(response.dev_reset_token ?? "");
    } catch (caught) {
      setError((caught as ApiError).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <Link href="/login" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to sign in
      </Link>
      <div className="mb-7 mt-6">
        <p className="eyebrow">Account recovery</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">Reset your password</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Enter the email on your account. We will send a single-use reset link.
        </p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4">
        {error ? <Alert tone="red">{error}</Alert> : null}
        {message ? <Alert tone="green">{message}</Alert> : null}
        {devToken ? (
          <Alert tone="amber">
            <p className="font-semibold">Development reset token</p>
            <Link href={`/reset-password?token=${encodeURIComponent(devToken)}`} className="mt-1 inline-block font-medium underline">
              Open the reset form
            </Link>
          </Alert>
        ) : null}
        <Field label="Email address" htmlFor="email">
          <Input
            id="email"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.org"
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>
          <KeyRound className="h-4 w-4" /> Send reset link
        </Button>
      </form>
    </div>
  );
}
