"use client";

import { Eye, EyeOff, LogIn, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Alert, Button, Field, Input } from "@/components/ui/primitives";
import { api, ApiError, setAccessToken } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import type { User } from "@/lib/types";
import { useToast } from "@/providers/toast-provider";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const setAuth = useAuthStore((state) => state.setAuth);
  const { toast } = useToast();
  const next = params.get("next") || "/dashboard";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [needsOtp, setNeedsOtp] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const payload: Record<string, string> = { email, password };
      if (otp) payload.otp = otp;
      const response = await api.post<{ access: string; user: User }>("/auth/login/", payload);
      setAccessToken(response.access);
      setAuth(response.user, response.access);
      toast({ title: "Welcome back", description: `Signed in as ${response.user.full_name}.`, variant: "success" });
      router.replace(next);
    } catch (caught) {
      const apiError = caught as ApiError;
      if (apiError.code === "mfa_required" || /authenticator/i.test(apiError.message)) {
        setNeedsOtp(true);
        setError("Enter the 6-digit code from your authenticator app.");
      } else {
        setError(apiError.message || "Could not sign in.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-8">
        <p className="eyebrow">Welcome back</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">Sign in to LifeLink AI</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Access is role-based. Your facility scope and permissions are enforced by the API.
        </p>
      </div>

      <form onSubmit={onSubmit} className="space-y-4">
        {error ? <Alert tone="red">{error}</Alert> : null}
        <Field label="Email address" htmlFor="email">
          <Input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.org"
          />
        </Field>
        <Field label="Password" htmlFor="password">
          <div className="relative">
            <Input
              id="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="pr-10"
              placeholder="Your password"
            />
            <button
              type="button"
              onClick={() => setShowPassword((current) => !current)}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-muted-foreground hover:text-foreground"
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </Field>
        {needsOtp ? (
          <Field label="Authenticator code" htmlFor="otp" hint="Six-digit code from your authenticator app.">
            <Input
              id="otp"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={otp}
              onChange={(event) => setOtp(event.target.value.replace(/\D/g, ""))}
              placeholder="000000"
            />
          </Field>
        ) : null}
        <div className="flex items-center justify-between text-sm">
          <Link href="/forgot-password" className="text-[#DC2626] hover:underline">
            Forgot password?
          </Link>
          <Link href="/register" className="text-muted-foreground hover:text-foreground">
            Create account
          </Link>
        </div>
        <Button type="submit" className="w-full" size="lg" loading={loading}>
          <LogIn className="h-4 w-4" /> Sign in
        </Button>
      </form>

      <div className="mt-6 flex items-start gap-2 rounded-xl border bg-muted/30 p-3 text-xs text-muted-foreground">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#16A34A]" />
        Refresh tokens are stored in an httpOnly cookie. This browser never stores your access token in localStorage.
      </div>

      <p className="mt-6 text-center text-xs text-muted-foreground">
        LifeLink AI is a coordination platform, not a medical provider or emergency service.
      </p>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-muted" />}>
      <LoginForm />
    </Suspense>
  );
}
