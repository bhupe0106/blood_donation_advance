"use client";

import { CheckCircle2, UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Field, Input, Select } from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { useToast } from "@/providers/toast-provider";

interface RegisteredResponse {
  message: string;
  user: { id: string; email: string; full_name: string };
  dev_verification_token?: string;
}

export default function RegisterPage() {
  const router = useRouter();
  const { toast } = useToast();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    confirm: "",
    role: "donor",
    language: "en",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<RegisteredResponse | null>(null);
  const [verifying, setVerifying] = useState(false);

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setErrors({});
    if (form.password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setLoading(true);
    try {
      const response = await api.post<RegisteredResponse>("/auth/register/", {
        full_name: form.full_name,
        email: form.email,
        phone: form.phone,
        password: form.password,
        role: form.role,
        language: form.language,
      });
      setResult(response);
      toast({ title: "Account created", description: "Verify your email to unlock requests and invitations.", variant: "success" });
    } catch (caught) {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    } finally {
      setLoading(false);
    }
  }

  async function verifyNow() {
    if (!result?.dev_verification_token) return;
    setVerifying(true);
    try {
      await api.post("/auth/verify-email/", { token: result.dev_verification_token });
      toast({ title: "Email verified", description: "You can now sign in.", variant: "success" });
      router.push("/login");
    } catch (caught) {
      setError((caught as ApiError).message);
    } finally {
      setVerifying(false);
    }
  }

  if (result) {
    return (
      <div className="text-center">
        <span className="mx-auto inline-flex rounded-full bg-emerald-100 p-4 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
          <CheckCircle2 className="h-8 w-8" />
        </span>
        <h1 className="mt-5 text-3xl font-bold tracking-tight">Check your inbox</h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          We created your account for <span className="font-semibold text-foreground">{result.user.email}</span>.
          Verify your email to create requests, appear in matching, or receive invitations.
        </p>
        {result.dev_verification_token ? (
          <Alert tone="amber" className="mt-6 text-left">
            <p className="font-semibold">Development token exposed</p>
            <p className="mt-1">
              This deployment has <code>DEV_EXPOSE_VERIFICATION_TOKENS</code> enabled. In production, verification
              arrives by email only.
            </p>
          </Alert>
        ) : null}
        <div className="mt-6 flex flex-col gap-2">
          {result.dev_verification_token ? (
            <Button size="lg" loading={verifying} onClick={verifyNow}>
              Verify email now
            </Button>
          ) : null}
          <Link href="/login">
            <Button variant="outline" size="lg" className="w-full">
              Continue to sign in
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-7">
        <p className="eyebrow">Create your account</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">Join the LifeLink network</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Public registration is available for donors, patients and volunteers. Facility staff accounts are provisioned
          by an administrator.
        </p>
      </div>

      <form onSubmit={onSubmit} className="space-y-4">
        {error ? <Alert tone="red">{error}</Alert> : null}
        <Field label="Full name" htmlFor="full_name" error={errors.full_name}>
          <Input
            id="full_name"
            required
            value={form.full_name}
            onChange={(event) => update("full_name", event.target.value)}
            placeholder="Your name"
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email address" htmlFor="email" error={errors.email}>
            <Input
              id="email"
              type="email"
              required
              value={form.email}
              onChange={(event) => update("email", event.target.value)}
              placeholder="you@example.org"
            />
          </Field>
          <Field label="Phone" htmlFor="phone" error={errors.phone} hint="Include country code.">
            <Input
              id="phone"
              value={form.phone}
              onChange={(event) => update("phone", event.target.value)}
              placeholder="+91 98765 43210"
            />
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="I am registering as" htmlFor="role">
            <Select id="role" value={form.role} onChange={(event) => update("role", event.target.value)}>
              <option value="donor">Blood donor</option>
              <option value="patient">Patient / requester</option>
              <option value="volunteer">Volunteer coordinator</option>
            </Select>
          </Field>
          <Field label="Preferred language" htmlFor="language">
            <Select id="language" value={form.language} onChange={(event) => update("language", event.target.value)}>
              <option value="en">English</option>
              <option value="ta">தமிழ் (Tamil)</option>
              <option value="hi">हिन्दी (Hindi)</option>
            </Select>
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Password" htmlFor="password" error={errors.password} hint="At least 10 characters.">
            <Input
              id="password"
              type="password"
              autoComplete="new-password"
              required
              value={form.password}
              onChange={(event) => update("password", event.target.value)}
            />
          </Field>
          <Field label="Confirm password" htmlFor="confirm" error={errors.confirm}>
            <Input
              id="confirm"
              type="password"
              autoComplete="new-password"
              required
              value={form.confirm}
              onChange={(event) => update("confirm", event.target.value)}
            />
          </Field>
        </div>
        <p className="text-xs leading-relaxed text-muted-foreground">
          By creating an account you agree to responsible use. LifeLink AI does not provide medical advice, diagnosis
          or emergency services. Never share patient identifiers in request descriptions.
        </p>
        <Button type="submit" size="lg" className="w-full" loading={loading}>
          <UserPlus className="h-4 w-4" /> Create account
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          Already registered?{" "}
          <Link href="/login" className="font-medium text-[#DC2626] hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </div>
  );
}
