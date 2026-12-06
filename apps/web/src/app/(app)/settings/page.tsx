"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BadgeCheck,
  CheckCircle2,
  Copy,
  KeyRound,
  Languages,
  LockKeyhole,
  LogOut,
  MailCheck,
  MonitorSmartphone,
  Moon,
  ShieldCheck,
  Smartphone,
  Sun,
  UserRound,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { QueryError } from "@/components/feedback";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataRow,
  Field,
  Input,
  PageHeader,
  Select,
  Skeleton,
  Switch,
  Tabs,
} from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { useAuthStore, useCurrentUser } from "@/lib/store";
import type { User } from "@/lib/types";
import { formatDateTime, titleCase } from "@/lib/utils";
import { useTheme } from "@/providers/theme-provider";
import { useToast } from "@/providers/toast-provider";

interface Session {
  id: string;
  user_agent: string;
  ip_address: string | null;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  revoked_at: string | null;
  is_current: boolean;
}

type TabKey = "profile" | "security" | "sessions" | "preferences";

export default function SettingsPage() {
  const user = useCurrentUser();
  const [tab, setTab] = useState<TabKey>("profile");

  if (!user) return null;

  return (
    <div>
      <PageHeader
        eyebrow="Your account"
        title="Settings"
        description="Manage your profile, sign-in security, active sessions and display preferences."
        actions={
          <div className="flex flex-wrap gap-2">
            <Badge tone={user.is_email_verified ? "green" : "amber"}>
              <MailCheck className="h-3.5 w-3.5" /> {user.is_email_verified ? "Email verified" : "Email unverified"}
            </Badge>
            <Badge tone={user.mfa_enabled ? "green" : "slate"}>
              <ShieldCheck className="h-3.5 w-3.5" /> MFA {user.mfa_enabled ? "on" : "off"}
            </Badge>
          </div>
        }
      />

      <Tabs
        className="mb-5"
        value={tab}
        onChange={(value) => setTab(value as TabKey)}
        tabs={[
          { value: "profile", label: "Profile" },
          { value: "security", label: "Security" },
          { value: "sessions", label: "Sessions" },
          { value: "preferences", label: "Preferences" },
        ]}
      />

      {tab === "profile" ? <ProfileTab user={user} /> : null}
      {tab === "security" ? <SecurityTab user={user} /> : null}
      {tab === "sessions" ? <SessionsTab /> : null}
      {tab === "preferences" ? <PreferencesTab user={user} /> : null}
    </div>
  );
}

function ProfileTab({ user }: { user: User }) {
  const { toast } = useToast();
  const setUser = useAuthStore((state) => state.setUser);
  const [form, setForm] = useState({
    full_name: user.full_name,
    phone: user.phone,
    preferred_language: user.preferred_language,
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const save = useMutation({
    mutationFn: () => api.patch<User>("/auth/me/", form),
    onSuccess: (data) => {
      setUser(data);
      toast({ title: "Profile updated", description: "Your account details were saved.", variant: "success" });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  const resend = useMutation({
    mutationFn: () => api.post<{ message: string; dev_verification_token?: string }>("/auth/resend-verification/"),
    onSuccess: (data) => {
      const hint = data.dev_verification_token
        ? ` Dev token: ${data.dev_verification_token}`
        : " Check your inbox.";
      toast({ title: "Verification email sent", description: `${data.message}${hint}`, variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not send email", description: (caught as ApiError).message, variant: "error" }),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><UserRound className="h-4 w-4 text-[#DC2626]" /> Account details</CardTitle>
          <p className="text-xs text-muted-foreground">Use your real name so facility staff can identify you during coordination.</p>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError("");
              setErrors({});
              save.mutate();
            }}
          >
            {error ? <Alert tone="red">{error}</Alert> : null}
            <Field label="Full name" htmlFor="settings_name" error={errors.full_name}>
              <Input id="settings_name" value={form.full_name} onChange={(event) => setForm((current) => ({ ...current, full_name: event.target.value }))} maxLength={150} />
            </Field>
            <Field label="Email" htmlFor="settings_email" hint="Contact support to change the email address on your account.">
              <Input id="settings_email" value={user.email} readOnly className="bg-muted/40" />
            </Field>
            <Field label="Phone" htmlFor="settings_phone" error={errors.phone} hint="Changing your phone number requires re-verification.">
              <Input id="settings_phone" value={form.phone} onChange={(event) => setForm((current) => ({ ...current, phone: event.target.value }))} placeholder="+91…" />
            </Field>
            <Field label="Preferred language" htmlFor="settings_language" error={errors.preferred_language}>
              <Select
                id="settings_language"
                value={form.preferred_language}
                onChange={(event) => setForm((current) => ({ ...current, preferred_language: event.target.value as User["preferred_language"] }))}
              >
                <option value="en">English</option>
                <option value="ta">தமிழ் (Tamil)</option>
                <option value="hi">हिन्दी (Hindi)</option>
              </Select>
            </Field>
            <Button type="submit" loading={save.isPending}>
              <CheckCircle2 className="h-4 w-4" /> Save profile
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Identity verification</CardTitle>
          </CardHeader>
          <CardContent className="divide-y">
            <DataRow label="Email">
              <span className="inline-flex items-center gap-1.5">
                {user.is_email_verified ? <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" /> : null}
                {user.is_email_verified ? "Verified" : "Not verified"}
              </span>
            </DataRow>
            <DataRow label="Phone">
              <span className="inline-flex items-center gap-1.5">
                {user.is_phone_verified ? <CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" /> : null}
                {user.is_phone_verified ? "Verified" : "Not verified"}
              </span>
            </DataRow>
            <DataRow label="Primary role">{titleCase(user.primary_role)}</DataRow>
            <DataRow label="Roles">{user.roles.map(titleCase).join(", ")}</DataRow>
            <DataRow label="Joined">{formatDateTime(user.date_joined)}</DataRow>
          </CardContent>
          {!user.is_email_verified ? (
            <CardContent className="border-t pt-4">
              <Button variant="outline" size="sm" loading={resend.isPending} onClick={() => resend.mutate()}>
                <MailCheck className="h-4 w-4" /> Resend verification email
              </Button>
            </CardContent>
          ) : null}
        </Card>

        <PhoneVerification user={user} />

        <Alert tone="blue" title="Email still needed for some actions">
          Request creation and contact invitations require a verified email. Verification prevents someone else from
          operating your account.
        </Alert>
      </div>
    </div>
  );
}

function PhoneVerification({ user }: { user: User }) {
  const { toast } = useToast();
  const setUser = useAuthStore((state) => state.setUser);
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState("");

  const request = useMutation({
    mutationFn: () => api.post<{ message: string; dev_otp?: string }>("/auth/phone/request-otp/"),
    onSuccess: (data) => {
      setDevCode(data.dev_otp ?? "");
      toast({
        title: "Verification code sent",
        description: data.dev_otp ? `Development code: ${data.dev_otp}` : "Check your phone for the 6-digit code.",
        variant: "success",
      });
    },
    onError: (caught) => toast({ title: "Could not send code", description: (caught as ApiError).message, variant: "error" }),
  });

  const verify = useMutation({
    mutationFn: () => api.post<{ message: string; user: User }>("/auth/phone/verify/", { code }),
    onSuccess: (data) => {
      setUser(data.user);
      setCode("");
      setDevCode("");
      toast({ title: "Phone verified", description: data.message, variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not verify phone", description: (caught as ApiError).message, variant: "error" }),
  });

  if (user.is_phone_verified) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm"><Smartphone className="h-4 w-4 text-[#16A34A]" /> Phone verified</CardTitle>
        </CardHeader>
        <CardContent className="text-xs text-muted-foreground">
          Your phone is verified. Facilities may use it only under your contact-sharing consent.
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-sm"><Smartphone className="h-4 w-4 text-[#DC2626]" /> Verify your phone</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-xs text-muted-foreground">Request a 6-digit code, then enter it to verify {user.phone || "your number"}.</p>
        {devCode ? <p className="rounded-lg bg-amber-50 p-2 font-mono text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-100">Development OTP: {devCode}</p> : null}
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" loading={request.isPending} onClick={() => request.mutate()}>
            Send code
          </Button>
        </div>
        <div className="flex items-end gap-2">
          <Field label="6-digit code" htmlFor="phone_code" className="flex-1">
            <Input id="phone_code" inputMode="numeric" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))} />
          </Field>
          <Button loading={verify.isPending} disabled={code.length !== 6} onClick={() => verify.mutate()}>
            Verify
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function SecurityTab({ user }: { user: User }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <PasswordCard />
      <MFACard user={user} />
    </div>
  );
}

function PasswordCard() {
  const router = useRouter();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const clear = useAuthStore((state) => state.clear);
  const [form, setForm] = useState({ current_password: "", new_password: "", confirm: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const change = useMutation({
    mutationFn: () => api.post<{ message: string }>("/auth/change-password/", {
      current_password: form.current_password,
      new_password: form.new_password,
    }),
    onSuccess: () => {
      toast({ title: "Password changed", description: "Every session was signed out. Please sign in again.", variant: "success" });
      clear();
      queryClient.clear();
      router.replace("/login");
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><KeyRound className="h-4 w-4 text-[#DC2626]" /> Change password</CardTitle>
        <p className="text-xs text-muted-foreground">At least 10 characters. Changing your password signs out every device, including this one.</p>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError("");
            setErrors({});
            if (form.new_password !== form.confirm) {
              setErrors({ confirm: "Passwords do not match." });
              return;
            }
            change.mutate();
          }}
        >
          {error ? <Alert tone="red">{error}</Alert> : null}
          <Field label="Current password" htmlFor="current_password" error={errors.current_password}>
            <Input id="current_password" type="password" autoComplete="current-password" value={form.current_password} onChange={(event) => setForm((current) => ({ ...current, current_password: event.target.value }))} />
          </Field>
          <Field label="New password" htmlFor="new_password" error={errors.new_password}>
            <Input id="new_password" type="password" autoComplete="new-password" value={form.new_password} onChange={(event) => setForm((current) => ({ ...current, new_password: event.target.value }))} />
          </Field>
          <Field label="Confirm new password" htmlFor="confirm_password" error={errors.confirm}>
            <Input id="confirm_password" type="password" autoComplete="new-password" value={form.confirm} onChange={(event) => setForm((current) => ({ ...current, confirm: event.target.value }))} />
          </Field>
          <Button type="submit" loading={change.isPending}>
            <LockKeyhole className="h-4 w-4" /> Change password
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function MFACard({ user }: { user: User }) {
  const { toast } = useToast();
  const setUser = useAuthStore((state) => state.setUser);
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const start = useMutation({
    mutationFn: () => api.post<{ secret: string; otpauth_uri: string; message: string }>("/auth/mfa/setup/"),
    onSuccess: (data) => {
      setSetup({ secret: data.secret, otpauth_uri: data.otpauth_uri });
      setError("");
      toast({ title: "MFA setup started", description: "Add the secret to your authenticator, then confirm with a code.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const confirm = useMutation({
    mutationFn: () => api.post("/auth/mfa/confirm/", { code }),
    onSuccess: () => {
      setUser({ ...user, mfa_enabled: true });
      setSetup(null);
      setCode("");
      toast({ title: "Two-factor authentication enabled", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const disable = useMutation({
    mutationFn: () => api.post("/auth/mfa/disable/", { password }),
    onSuccess: () => {
      setUser({ ...user, mfa_enabled: false });
      setPassword("");
      toast({ title: "Two-factor authentication disabled", description: "Consider re-enabling it for account security.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#DC2626]" /> Two-factor authentication</CardTitle>
        <p className="text-xs text-muted-foreground">Time-based one-time codes from an authenticator app. Recommended for every staff and administrator account.</p>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <Alert tone="red">{error}</Alert> : null}

        {user.mfa_enabled ? (
          <>
            <Alert tone="green" title="MFA is enabled">You will be asked for an authenticator code at sign-in.</Alert>
            <Field label="Password to disable MFA" htmlFor="mfa_password">
              <Input id="mfa_password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
            </Field>
            <Button variant="destructive" disabled={!password} loading={disable.isPending} onClick={() => disable.mutate()}>
              Disable MFA
            </Button>
          </>
        ) : setup ? (
          <>
            <p className="text-sm">Add this secret to your authenticator app:</p>
            <div className="flex items-center gap-2 rounded-lg border bg-muted/30 p-3">
              <code className="flex-1 break-all font-mono text-xs">{setup.secret}</code>
              <Button
                size="icon"
                variant="ghost"
                aria-label="Copy MFA secret"
                onClick={() => {
                  void navigator.clipboard?.writeText(setup.secret);
                  toast({ title: "Secret copied", variant: "success" });
                }}
              >
                <Copy className="h-4 w-4" />
              </Button>
            </div>
            <details className="rounded-lg border p-3 text-xs text-muted-foreground">
              <summary className="cursor-pointer font-medium text-foreground">Show provisioning URI</summary>
              <code className="mt-2 block break-all font-mono text-[10px]">{setup.otpauth_uri}</code>
            </details>
            <Field label="Authenticator code" htmlFor="mfa_code" hint="Enter the current 6-digit code to finish setup.">
              <Input id="mfa_code" inputMode="numeric" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))} />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button loading={confirm.isPending} disabled={code.length !== 6} onClick={() => confirm.mutate()}>
                Confirm and enable
              </Button>
              <Button variant="outline" onClick={() => { setSetup(null); setCode(""); }}>Cancel</Button>
            </div>
          </>
        ) : (
          <>
            <Alert tone="amber" title="MFA is off">
              Enable MFA to protect emergency and facility staff accounts from credential theft.
            </Alert>
            <Button loading={start.isPending} onClick={() => start.mutate()}>
              <ShieldCheck className="h-4 w-4" /> Set up authenticator
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  );
}

function SessionsTab() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [error, setError] = useState("");

  const sessions = useQuery({
    queryKey: ["auth", "sessions"],
    queryFn: () => api.get<Session[]>("/auth/sessions/"),
  });

  const revokeOne = useMutation({
    mutationFn: (id: string) => api.delete(`/auth/sessions/${id}/`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["auth", "sessions"] });
      toast({ title: "Session revoked", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const revokeOthers = useMutation({
    mutationFn: () => api.delete<{ message: string; revoked: number }>("/auth/sessions/"),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["auth", "sessions"] });
      toast({ title: "Other sessions revoked", description: data.message, variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  if (sessions.isLoading) return <Skeleton className="h-64 w-full" />;
  if (sessions.isError) return <QueryError error={sessions.error} retry={() => sessions.refetch()} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">Active sessions on your account. Revoke anything you do not recognise.</p>
        <Button variant="outline" loading={revokeOthers.isPending} onClick={() => revokeOthers.mutate()}>
          <LogOut className="h-4 w-4" /> Sign out other sessions
        </Button>
      </div>
      {error ? <Alert tone="red">{error}</Alert> : null}

      <Card>
        <CardContent className="divide-y p-0">
          {(sessions.data ?? []).map((session) => (
            <div key={session.id} className="flex flex-wrap items-start gap-3 px-5 py-4 text-sm">
              <span className={`mt-0.5 rounded-xl p-2 ${session.is_current ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300" : "bg-muted text-muted-foreground"}`}>
                <MonitorSmartphone className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-medium">{session.user_agent || "Unknown device"}</p>
                  {session.is_current ? <Badge tone="green">This device</Badge> : null}
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  IP {session.ip_address || "unknown"} · started {formatDateTime(session.created_at)} · last seen {formatDateTime(session.last_seen_at)}
                </p>
              </div>
              {session.is_current ? (
                <span className="text-xs text-muted-foreground">Current session</span>
              ) : (
                <Button size="sm" variant="ghost" className="text-red-600" loading={revokeOne.isPending} onClick={() => revokeOne.mutate(session.id)}>
                  Revoke
                </Button>
              )}
            </div>
          ))}
          {!sessions.data?.length ? <p className="p-5 text-sm text-muted-foreground">No active sessions were returned.</p> : null}
        </CardContent>
      </Card>
    </div>
  );
}

function PreferencesTab({ user }: { user: User }) {
  const { theme, setTheme } = useTheme();
  const { toast } = useToast();
  const setUser = useAuthStore((state) => state.setUser);

  const language = useMutation({
    mutationFn: (value: string) => api.patch<User>("/auth/me/", { preferred_language: value }),
    onSuccess: (data) => {
      setUser(data);
      toast({ title: "Language updated", description: "The assistant and emails will use this language.", variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not update language", description: (caught as ApiError).message, variant: "error" }),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Languages className="h-4 w-4 text-[#DC2626]" /> Language</CardTitle>
          <p className="text-xs text-muted-foreground">Used by the assistant, notifications and email templates that support translation.</p>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Preferred language" htmlFor="pref_language">
            <Select
              id="pref_language"
              value={user.preferred_language}
              onChange={(event) => language.mutate(event.target.value)}
              disabled={language.isPending}
            >
              <option value="en">English</option>
              <option value="ta">தமிழ் (Tamil)</option>
              <option value="hi">हिन्दी (Hindi)</option>
            </Select>
          </Field>
          <p className="text-xs text-muted-foreground">Some clinical and legal notices remain English-only until reviewed translations exist.</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {theme === "dark" ? <Moon className="h-4 w-4 text-[#DC2626]" /> : <Sun className="h-4 w-4 text-[#DC2626]" />} Appearance
          </CardTitle>
          <p className="text-xs text-muted-foreground">Theme is stored on this device. Your system preference is used until you change it.</p>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-xl border p-4">
            <div>
              <p className="text-sm font-medium">Dark mode</p>
              <p className="text-xs text-muted-foreground">Easier on the eyes during night shifts.</p>
            </div>
            <Switch checked={theme === "dark"} onCheckedChange={(checked) => setTheme(checked ? "dark" : "light")} label="Toggle dark mode" />
          </div>
          <div className="rounded-xl border bg-muted/20 p-4 text-xs text-muted-foreground">
            <p className="flex items-center gap-2 text-sm font-medium text-foreground"><BadgeCheck className="h-4 w-4 text-[#16A34A]" /> Accessibility</p>
            <p className="mt-1">Both themes keep text contrast, focus outlines and reduced-motion behaviour intact.</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
