"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Building2,
  ClipboardList,
  FileClock,
  FileWarning,
  LifeBuoy,
  LockKeyhole,
  ScrollText,
  ShieldAlert,
  ShieldCheck,
  UsersRound,
} from "lucide-react";
import { useState } from "react";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { Dialog } from "@/components/ui/dialog";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Field,
  Input,
  PageHeader,
  Pagination,
  Select,
  Skeleton,
  StatCard,
  Tabs,
  Textarea,
} from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useDebounce } from "@/lib/hooks";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { Facility, SupportTicket } from "@/lib/types";
import { formatDateTime, formatNumber, statusTone, titleCase, uniquify, unwrapList } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  roles: string[];
  primary_role: string;
  is_email_verified: boolean;
  is_active: boolean;
  is_suspended: boolean;
  suspension_reason: string;
  mfa_enabled: boolean;
  date_joined: string;
}

interface RiskSignal {
  id: string;
  subject_user: { id: string; full_name: string; primary_role: string } | null;
  request_code: string;
  signal_type: string;
  severity: string;
  score: number;
  status: string;
  explanation: string;
  reviewed_by: { full_name: string } | null;
  reviewed_at: string | null;
  resolution_notes: string;
  created_at: string;
}

interface AbuseReport {
  id: string;
  reporter: { full_name: string } | null;
  reported_user: { full_name: string } | null;
  request_code: string;
  category: string;
  description: string;
  status: string;
  resolution_notes: string;
  created_at: string;
}

interface DataRequest {
  id: string;
  user_email: string;
  request_type: string;
  reason: string;
  status: string;
  resolution_notes: string;
  created_at: string;
  processed_at: string | null;
}

interface AuditLog {
  id: string;
  actor: { full_name: string; primary_role: string } | null;
  action: string;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

interface LoginAttempt {
  email: string;
  ip_address: string | null;
  created_at: string;
}

interface ModerationQueue {
  open_risk_signals: number;
  high_severity_open: number;
  open_abuse_reports: number;
  suspended_accounts: number;
  recent_failed_logins_24h: number;
  note: string;
}

const PAGE_SIZE = 20;

type TabKey =
  | "overview"
  | "facilities"
  | "users"
  | "tickets"
  | "reports"
  | "risk"
  | "privacy"
  | "audit"
  | "logins";

export default function AdminPage() {
  const user = useCurrentUser();
  const superAdmin = hasRole(user, "super_admin");
  const [tab, setTab] = useState<TabKey>("overview");

  if (!hasRole(user, "regional_admin", "super_admin")) {
    return (
      <div>
        <PageHeader eyebrow="Administration" title="Administration" />
        <EmptyPanel
          icon={<LockKeyhole className="h-5 w-5" />}
          title="Administrator access required"
          description="Facility verification, moderation and account administration are restricted to regional and super administrators."
        />
      </div>
    );
  }

  const tabs = [
    { value: "overview", label: "Overview" },
    { value: "facilities", label: "Facilities" },
    ...(superAdmin ? [{ value: "users", label: "Users" }] : []),
    { value: "tickets", label: "Support" },
    { value: "reports", label: "Abuse reports" },
    { value: "risk", label: "Risk signals" },
    ...(superAdmin ? [{ value: "privacy", label: "Privacy requests" }] : []),
    ...(superAdmin ? [{ value: "audit", label: "Audit logs" }] : []),
    ...(superAdmin ? [{ value: "logins", label: "Failed logins" }] : []),
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Administration"
        title="Platform administration"
        description="Verification, moderation and account operations. Every action here is written to the audit log where the action is sensitive."
        actions={<Badge tone="red"><ShieldCheck className="h-3.5 w-3.5" /> {superAdmin ? "Super admin" : "Regional admin"}</Badge>}
      />

      <div className="overflow-x-auto pb-1">
        <Tabs value={tab} onChange={(value) => setTab(value as TabKey)} tabs={tabs} />
      </div>

      {tab === "overview" ? <OverviewTab /> : null}
      {tab === "facilities" ? <FacilitiesTab /> : null}
      {tab === "users" && superAdmin ? <UsersTab /> : null}
      {tab === "tickets" ? <TicketsTab /> : null}
      {tab === "reports" ? <ReportsTab /> : null}
      {tab === "risk" ? <RiskSignalsTab /> : null}
      {tab === "privacy" && superAdmin ? <PrivacyTab /> : null}
      {tab === "audit" && superAdmin ? <AuditTab /> : null}
      {tab === "logins" && superAdmin ? <LoginAttemptsTab /> : null}
    </div>
  );
}

function OverviewTab() {
  const queue = useQuery({
    queryKey: ["admin", "queue"],
    queryFn: () => api.get<ModerationQueue>("/security/admin/queue/"),
  });

  if (queue.isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 5 }).map((_, index) => (
          <Skeleton key={index} className="h-28 w-full" />
        ))}
      </div>
    );
  }
  if (queue.isError || !queue.data) return <QueryError error={queue.error} retry={() => queue.refetch()} />;

  const data = queue.data;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard label="Open risk signals" value={formatNumber(data.open_risk_signals)} icon={<ShieldAlert className="h-5 w-5" />} tone="amber" hint={`${data.high_severity_open} high severity`} />
        <StatCard label="Open abuse reports" value={formatNumber(data.open_abuse_reports)} icon={<FileWarning className="h-5 w-5" />} tone="red" hint="Awaiting human review" />
        <StatCard label="Suspended accounts" value={formatNumber(data.suspended_accounts)} icon={<LockKeyhole className="h-5 w-5" />} tone="slate" hint="Human decision required" />
        <StatCard label="Failed logins (24h)" value={formatNumber(data.recent_failed_logins_24h)} icon={<Activity className="h-5 w-5" />} tone="violet" hint="Failed authentication attempts" />
      </div>
      <Alert tone="blue" title="Human review required">
        {data.note}
      </Alert>
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><ClipboardList className="h-4 w-4 text-[#DC2626]" /> What administrators can do</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 text-sm text-muted-foreground sm:grid-cols-2">
          <p>Verify or reject facility registrations after checking documents out of band.</p>
          <p>Review abuse reports and risk signals before taking any account action.</p>
          <p>Answer support tickets and record internal notes on the ticket timeline.</p>
          <p>Process data-subject requests against retention obligations.</p>
        </CardContent>
      </Card>
    </div>
  );
}

function FacilitiesTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [status, setStatus] = useState("pending");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<Facility | null>(null);
  const [decision, setDecision] = useState<"verified" | "rejected" | "suspended">("verified");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const debouncedSearch = useDebounce(search, 350);

  const facilities = useQuery({
    queryKey: ["admin", "facilities", status, debouncedSearch, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (status) query.set("status", status);
      if (debouncedSearch) query.set("search", debouncedSearch);
      const data = await api.get<{ results: Facility[]; count: number }>(`/facilities/admin/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  const verify = useMutation({
    mutationFn: () => api.post<Facility>(`/facilities/${target?.id}/verify/`, { status: decision, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "facilities"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "queue"] });
      setTarget(null);
      setNotes("");
      toast({ title: "Facility review recorded", description: `Status set to ${titleCase(decision)}.`, variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Search name or registration number" aria-label="Search facilities" />
          <Select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} aria-label="Filter by verification status">
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="verified">Verified</option>
            <option value="rejected">Rejected</option>
            <option value="suspended">Suspended</option>
          </Select>
          <p className="self-center text-xs text-muted-foreground">Verification confirms the record was reviewed. It does not certify clinical services.</p>
        </CardContent>
      </Card>

      {facilities.isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : facilities.isError ? (
        <QueryError error={facilities.error} retry={() => facilities.refetch()} />
      ) : facilities.data?.items.length ? (
        <>
          <Card>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px] text-sm">
                  <thead>
                    <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-medium">Facility</th>
                      <th className="px-3 py-3 font-medium">Type</th>
                      <th className="px-3 py-3 font-medium">Location</th>
                      <th className="px-3 py-3 font-medium">Staff</th>
                      <th className="px-3 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {facilities.data.items.map((facility) => (
                      <tr key={facility.id} className="border-b last:border-0">
                        <td className="px-4 py-3">
                          <p className="font-semibold">{facility.name}</p>
                          <p className="font-mono text-[11px] text-muted-foreground">{facility.registration_number || "No registration no."}</p>
                        </td>
                        <td className="px-3 py-3 text-xs">{titleCase(facility.facility_type)}</td>
                        <td className="px-3 py-3 text-xs text-muted-foreground">{facility.city}, {facility.state}</td>
                        <td className="px-3 py-3 text-xs">{facility.staff_count ?? 0}</td>
                        <td className="px-3 py-3">
                          <Badge tone={statusTone(facility.verification_status)}>{titleCase(facility.verification_status)}</Badge>
                        </td>
                        <td className="px-4 py-3">
                          <Button size="sm" variant="outline" onClick={() => { setError(""); setTarget(facility); setDecision(facility.verification_status === "verified" ? "suspended" : "verified"); }}>
                            Review
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
          <Pagination page={page} pageSize={PAGE_SIZE} count={facilities.data.count} onPageChange={setPage} />
        </>
      ) : (
        <EmptyPanel icon={<Building2 className="h-5 w-5" />} title="No facilities match" description="Try a different status or search term." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title={`Review ${target?.name ?? "facility"}`}
        description="Record the decision you verified out of band. Notes are stored with the verification history."
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
            <Button variant={decision === "verified" ? "success" : "destructive"} loading={verify.isPending} onClick={() => verify.mutate()}>
              Save decision
            </Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <Field label="Decision" htmlFor="facility_decision">
            <Select id="facility_decision" value={decision} onChange={(event) => setDecision(event.target.value as typeof decision)}>
              <option value="verified">Verify facility</option>
              <option value="rejected">Reject registration</option>
              <option value="suspended">Suspend facility</option>
            </Select>
          </Field>
          <Field label="Review notes" htmlFor="facility_notes" hint="Reference the document or call that supports this decision. Do not paste credentials.">
            <Textarea id="facility_notes" value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}

function UsersTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [suspended, setSuspended] = useState(false);
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<AdminUser | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [isSuspended, setIsSuspended] = useState(false);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const debouncedSearch = useDebounce(search, 350);

  const allRoles = useQuery({
    queryKey: ["auth", "roles"],
    queryFn: () => api.get<Array<{ id: number; slug: string; name: string; description: string }>>("/auth/roles/"),
  });

  const users = useQuery({
    queryKey: ["admin", "users", debouncedSearch, role, suspended, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (debouncedSearch) query.set("search", debouncedSearch);
      if (role) query.set("role", role);
      if (suspended) query.set("suspended", "true");
      const data = await api.get<{ results: AdminUser[]; count: number }>(`/auth/admin/users/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  function openUser(user: AdminUser) {
    setTarget(user);
    setRoles(user.roles);
    setIsSuspended(user.is_suspended);
    setReason(user.suspension_reason || "");
    setError("");
  }

  const save = useMutation({
    mutationFn: () =>
      api.patch<AdminUser>(`/auth/admin/users/${target?.id}/`, {
        roles,
        is_suspended: isSuspended,
        suspension_reason: isSuspended ? reason : "",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
      setTarget(null);
      toast({ title: "Account updated", description: "Role and suspension changes were saved and audited.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Search email or name" aria-label="Search users" />
          <Select value={role} onChange={(event) => { setRole(event.target.value); setPage(1); }} aria-label="Filter by role">
            <option value="">All roles</option>
            {(allRoles.data ?? []).map((item) => (
              <option key={item.slug} value={item.slug}>{item.name}</option>
            ))}
          </Select>
          <label className="flex cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-input" checked={suspended} onChange={(event) => { setSuspended(event.target.checked); setPage(1); }} />
            Suspended accounts only
          </label>
        </CardContent>
      </Card>

      {users.isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : users.isError ? (
        <QueryError error={users.error} retry={() => users.refetch()} />
      ) : users.data?.items.length ? (
        <>
          <Card>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-sm">
                  <thead>
                    <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-medium">Account</th>
                      <th className="px-3 py-3 font-medium">Roles</th>
                      <th className="px-3 py-3 font-medium">Verified</th>
                      <th className="px-3 py-3 font-medium">MFA</th>
                      <th className="px-3 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.data.items.map((account) => (
                      <tr key={account.id} className="border-b last:border-0">
                        <td className="px-4 py-3">
                          <p className="font-semibold">{account.full_name}</p>
                          <p className="text-[11px] text-muted-foreground">{account.email}</p>
                        </td>
                        <td className="px-3 py-3">
                          <div className="flex flex-wrap gap-1">
                            {account.roles.map((slug) => (
                              <Badge key={slug} tone="slate">{titleCase(slug)}</Badge>
                            ))}
                          </div>
                        </td>
                        <td className="px-3 py-3 text-xs">{account.is_email_verified ? "Email" : "Email pending"}</td>
                        <td className="px-3 py-3 text-xs">{account.mfa_enabled ? "Enabled" : "Off"}</td>
                        <td className="px-3 py-3">
                          <Badge tone={account.is_suspended ? "red" : "green"}>{account.is_suspended ? "Suspended" : "Active"}</Badge>
                        </td>
                        <td className="px-4 py-3">
                          <Button size="sm" variant="outline" onClick={() => openUser(account)}>Manage</Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
          <Pagination page={page} pageSize={PAGE_SIZE} count={users.data.count} onPageChange={setPage} />
        </>
      ) : (
        <EmptyPanel icon={<UsersRound className="h-5 w-5" />} title="No accounts match" description="Try a different role or search term." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title={`Manage ${target?.full_name ?? "account"}`}
        description="Role changes and suspensions take effect immediately. Ending a suspension does not restore an inactive account."
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
            <Button loading={save.isPending} onClick={() => save.mutate()}>Save changes</Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <div>
            <p className="text-sm font-medium">Roles</p>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {(allRoles.data ?? []).map((item) => (
                <label key={item.slug} className="flex cursor-pointer items-start gap-2 rounded-xl border p-3 text-sm">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-input"
                    checked={roles.includes(item.slug)}
                    onChange={(event) =>
                      setRoles((current) =>
                        event.target.checked ? uniquify([...current, item.slug]) : current.filter((slug) => slug !== item.slug),
                      )
                    }
                  />
                  <span>
                    <span className="font-medium">{item.name}</span>
                    <span className="block text-[11px] text-muted-foreground">{item.description}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>
          <div className="rounded-xl border border-red-200 p-3 dark:border-red-900/40">
            <label className="flex cursor-pointer items-center gap-2 text-sm font-medium">
              <input type="checkbox" className="h-4 w-4 rounded border-input" checked={isSuspended} onChange={(event) => setIsSuspended(event.target.checked)} />
              Suspend this account
            </label>
            {isSuspended ? (
              <Field label="Suspension reason" htmlFor="suspension_reason" className="mt-3" hint="Required context for the audit trail.">
                <Input id="suspension_reason" value={reason} onChange={(event) => setReason(event.target.value)} />
              </Field>
            ) : null}
          </div>
        </div>
      </Dialog>
    </div>
  );
}

function TicketsTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<SupportTicket | null>(null);
  const [nextStatus, setNextStatus] = useState("in_progress");
  const [priority, setPriority] = useState("normal");
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");

  const tickets = useQuery({
    queryKey: ["admin", "tickets", status, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (status) query.set("status", status);
      const data = await api.get<{ results: SupportTicket[]; count: number }>(`/support/admin/tickets/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  function openTicket(ticket: SupportTicket) {
    setTarget(ticket);
    setNextStatus(ticket.status === "open" ? "in_progress" : ticket.status);
    setPriority(ticket.priority);
    setComment("");
    setError("");
  }

  const update = useMutation({
    mutationFn: () => api.patch<SupportTicket>(`/support/admin/tickets/${target?.id}/`, { status: nextStatus, priority }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "tickets"] });
      toast({ title: "Ticket updated", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const addComment = useMutation({
    mutationFn: () => api.post(`/support/tickets/${target?.id}/comments/`, { message: comment, is_internal: true }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "tickets"] });
      setComment("");
      toast({ title: "Internal note added", description: "Only support staff can see internal notes.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2">
          <Select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} aria-label="Filter tickets by status">
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="in_progress">In progress</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </Select>
          <p className="self-center text-xs text-muted-foreground">Support replies are visible to the requester. Internal notes are not.</p>
        </CardContent>
      </Card>

      {tickets.isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : tickets.isError ? (
        <QueryError error={tickets.error} retry={() => tickets.refetch()} />
      ) : tickets.data?.items.length ? (
        <>
          <Card>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px] text-sm">
                  <thead>
                    <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-medium">Ticket</th>
                      <th className="px-3 py-3 font-medium">Requester</th>
                      <th className="px-3 py-3 font-medium">Category</th>
                      <th className="px-3 py-3 font-medium">Status</th>
                      <th className="px-3 py-3 font-medium">Priority</th>
                      <th className="px-4 py-3 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tickets.data.items.map((ticket) => (
                      <tr key={ticket.id} className="border-b last:border-0">
                        <td className="px-4 py-3">
                          <p className="font-mono text-xs font-semibold">{ticket.code}</p>
                          <p className="max-w-[260px] truncate text-xs text-muted-foreground">{ticket.subject}</p>
                        </td>
                        <td className="px-3 py-3 text-xs">{ticket.user_email}</td>
                        <td className="px-3 py-3 text-xs">{titleCase(ticket.category)}</td>
                        <td className="px-3 py-3"><Badge tone={statusTone(ticket.status)}>{titleCase(ticket.status)}</Badge></td>
                        <td className="px-3 py-3 text-xs">{titleCase(ticket.priority)}</td>
                        <td className="px-4 py-3"><Button size="sm" variant="outline" onClick={() => openTicket(ticket)}>Open</Button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
          <Pagination page={page} pageSize={PAGE_SIZE} count={tickets.data.count} onPageChange={setPage} />
        </>
      ) : (
        <EmptyPanel icon={<LifeBuoy className="h-5 w-5" />} title="No tickets" description="Support tickets raised by users appear here." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title={target ? `${target.code} · ${target.subject}` : "Ticket"}
        description={target?.description}
        size="lg"
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Close</Button>
            <Button loading={update.isPending} onClick={() => update.mutate()}>Save ticket</Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Status" htmlFor="ticket_status">
              <Select id="ticket_status" value={nextStatus} onChange={(event) => setNextStatus(event.target.value)}>
                <option value="open">Open</option>
                <option value="in_progress">In progress</option>
                <option value="resolved">Resolved</option>
                <option value="closed">Closed</option>
              </Select>
            </Field>
            <Field label="Priority" htmlFor="ticket_priority">
              <Select id="ticket_priority" value={priority} onChange={(event) => setPriority(event.target.value)}>
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </Select>
            </Field>
          </div>

          <div className="max-h-56 space-y-2 overflow-y-auto rounded-xl border bg-muted/20 p-3">
            {target?.events.length ? (
              target.events.map((event) => (
                <div key={event.id} className={`rounded-lg border p-2 text-xs ${event.is_internal ? "border-amber-300 bg-amber-50 dark:border-amber-900/40 dark:bg-amber-950/30" : "bg-card"}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{event.actor_name}{event.is_internal ? " · internal" : ""}</span>
                    <span className="text-muted-foreground">{formatDateTime(event.created_at)}</span>
                  </div>
                  <p className="mt-1 whitespace-pre-wrap">{event.message}</p>
                </div>
              ))
            ) : (
              <p className="text-xs text-muted-foreground">No replies yet.</p>
            )}
          </div>

          <Field label="Internal note" htmlFor="ticket_comment" hint="Visible only to support staff.">
            <Textarea id="ticket_comment" value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Record what you checked or the next action…" />
          </Field>
          <Button variant="outline" disabled={!comment.trim()} loading={addComment.isPending} onClick={() => addComment.mutate()}>
            Add internal note
          </Button>
        </div>
      </Dialog>
    </div>
  );
}

function ReportsTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [status, setStatus] = useState("");
  const [target, setTarget] = useState<AbuseReport | null>(null);
  const [nextStatus, setNextStatus] = useState("investigating");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  const reports = useQuery({
    queryKey: ["admin", "reports", status],
    queryFn: async () => {
      const query = new URLSearchParams({ page_size: "50" });
      if (status) query.set("status", status);
      const data = await api.get<{ results: AbuseReport[] }>(`/security/admin/reports/?${query}`);
      return unwrapList(data);
    },
  });

  const review = useMutation({
    mutationFn: () => api.patch<AbuseReport>(`/security/admin/reports/${target?.id}/`, { status: nextStatus, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "reports"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "queue"] });
      setTarget(null);
      toast({ title: "Report reviewed", description: "The decision is recorded with your account.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="p-4">
          <Select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter abuse reports" className="max-w-xs">
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="investigating">Investigating</option>
            <option value="resolved">Resolved</option>
            <option value="dismissed">Dismissed</option>
          </Select>
        </CardContent>
      </Card>

      {reports.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : reports.isError ? (
        <QueryError error={reports.error} retry={() => reports.refetch()} />
      ) : reports.data?.length ? (
        <div className="grid gap-3 lg:grid-cols-2">
          {reports.data.map((report) => (
            <Card key={report.id}>
              <CardContent className="space-y-2 p-5 text-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold">{titleCase(report.category)}</p>
                    <p className="text-xs text-muted-foreground">
                      Reported by {report.reporter?.full_name ?? "unknown"} · {formatDateTime(report.created_at)}
                    </p>
                  </div>
                  <Badge tone={statusTone(report.status)}>{titleCase(report.status)}</Badge>
                </div>
                <p className="text-xs text-muted-foreground">
                  Subject: {report.reported_user?.full_name ?? "not specified"}
                  {report.request_code ? ` · Request ${report.request_code}` : ""}
                </p>
                <p className="whitespace-pre-wrap text-sm">{report.description}</p>
                {report.resolution_notes ? <p className="rounded-lg bg-muted p-2 text-xs">Resolution: {report.resolution_notes}</p> : null}
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setError("");
                    setTarget(report);
                    setNextStatus(report.status === "open" ? "investigating" : report.status);
                    setNotes(report.resolution_notes || "");
                  }}
                >
                  Review report
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <EmptyPanel icon={<FileWarning className="h-5 w-5" />} title="No abuse reports" description="Reports submitted by users appear here for human review." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title="Review abuse report"
        description="Risk signals and reports are decision support only. Confirm facts before suspending an account."
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
            <Button loading={review.isPending} onClick={() => review.mutate()}>Save review</Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <Field label="Outcome" htmlFor="report_status">
            <Select id="report_status" value={nextStatus} onChange={(event) => setNextStatus(event.target.value)}>
              <option value="open">Open</option>
              <option value="investigating">Investigating</option>
              <option value="resolved">Resolved</option>
              <option value="dismissed">Dismissed</option>
            </Select>
          </Field>
          <Field label="Resolution notes" htmlFor="report_notes">
            <Textarea id="report_notes" value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}

function RiskSignalsTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [target, setTarget] = useState<RiskSignal | null>(null);
  const [nextStatus, setNextStatus] = useState("reviewing");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  const signals = useQuery({
    queryKey: ["admin", "risk", status, severity],
    queryFn: async () => {
      const query = new URLSearchParams({ page_size: "50" });
      if (status) query.set("status", status);
      if (severity) query.set("severity", severity);
      const data = await api.get<{ results: RiskSignal[] }>(`/security/admin/risk-signals/?${query}`);
      return unwrapList(data);
    },
  });

  const review = useMutation({
    mutationFn: () => api.patch<RiskSignal>(`/security/admin/risk-signals/${target?.id}/`, { status: nextStatus, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "risk"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "queue"] });
      setTarget(null);
      toast({ title: "Risk signal reviewed", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2">
          <Select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter risk signals by status">
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="reviewing">Reviewing</option>
            <option value="confirmed">Confirmed</option>
            <option value="dismissed">Dismissed</option>
          </Select>
          <Select value={severity} onChange={(event) => setSeverity(event.target.value)} aria-label="Filter risk signals by severity">
            <option value="">All severities</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </Select>
        </CardContent>
      </Card>

      {signals.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : signals.isError ? (
        <QueryError error={signals.error} retry={() => signals.refetch()} />
      ) : signals.data?.length ? (
        <Card>
          <CardContent className="divide-y p-0">
            {signals.data.map((signal) => (
              <div key={signal.id} className="flex flex-wrap items-start gap-3 px-4 py-4 text-sm">
                <span className={`mt-0.5 rounded-lg p-2 ${signal.severity === "high" ? "bg-red-100 text-red-600 dark:bg-red-950/50 dark:text-red-300" : "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300"}`}>
                  <ShieldAlert className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{titleCase(signal.signal_type)}</p>
                    <Badge tone={signal.severity === "high" ? "red" : "amber"}>{titleCase(signal.severity)}</Badge>
                    <Badge tone={statusTone(signal.status)}>{titleCase(signal.status)}</Badge>
                    {signal.request_code ? <Badge tone="slate">{signal.request_code}</Badge> : null}
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {signal.subject_user?.full_name ?? "No linked account"} · score {signal.score} · {formatDateTime(signal.created_at)}
                  </p>
                  <p className="mt-1 text-sm">{signal.explanation}</p>
                  {signal.resolution_notes ? <p className="mt-1 text-xs text-muted-foreground">Review: {signal.resolution_notes}</p> : null}
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setError("");
                    setTarget(signal);
                    setNextStatus(signal.status === "open" ? "reviewing" : signal.status === "reviewing" ? "dismissed" : signal.status);
                    setNotes(signal.resolution_notes || "");
                  }}
                >
                  Review
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : (
        <EmptyPanel icon={<ShieldAlert className="h-5 w-5" />} title="No risk signals" description="Automated risk signals appear here for human review. They never trigger automatic account actions." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title="Review risk signal"
        description="These signals are heuristic decision support. Confirm with evidence before acting on an account."
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
            <Button loading={review.isPending} onClick={() => review.mutate()}>Save review</Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <Field label="Outcome" htmlFor="signal_status">
            <Select id="signal_status" value={nextStatus} onChange={(event) => setNextStatus(event.target.value)}>
              <option value="reviewing">Reviewing</option>
              <option value="confirmed">Confirmed concern</option>
              <option value="dismissed">Dismissed</option>
            </Select>
          </Field>
          <Field label="Review notes" htmlFor="signal_notes">
            <Textarea id="signal_notes" value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}

function PrivacyTab() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [status, setStatus] = useState("");
  const [target, setTarget] = useState<DataRequest | null>(null);
  const [approve, setApprove] = useState(true);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  const requests = useQuery({
    queryKey: ["admin", "privacy", status],
    queryFn: async () => {
      const query = new URLSearchParams({ page_size: "50" });
      if (status) query.set("status", status);
      const data = await api.get<{ results: DataRequest[] }>(`/donors/admin/data-requests/?${query}`);
      return unwrapList(data);
    },
  });

  const process = useMutation({
    mutationFn: () => api.patch<DataRequest>(`/donors/admin/data-requests/${target?.id}/`, { approve, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "privacy"] });
      setTarget(null);
      toast({ title: "Data request processed", description: "The outcome is recorded against the request.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2">
          <Select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter data requests by status">
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="in_progress">In progress</option>
            <option value="completed">Completed</option>
            <option value="rejected">Rejected</option>
          </Select>
          <p className="self-center text-xs text-muted-foreground">
            Approving a deletion deactivates the donor profile. Records required for clinical safety or law may be retained.
          </p>
        </CardContent>
      </Card>

      {requests.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : requests.isError ? (
        <QueryError error={requests.error} retry={() => requests.refetch()} />
      ) : requests.data?.length ? (
        <Card>
          <CardContent className="divide-y p-0">
            {requests.data.map((request) => (
              <div key={request.id} className="flex flex-wrap items-start gap-3 px-4 py-4 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{titleCase(request.request_type)} request</p>
                    <Badge tone={statusTone(request.status)}>{titleCase(request.status)}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">{request.user_email} · {formatDateTime(request.created_at)}</p>
                  {request.reason ? <p className="mt-1 text-sm">{request.reason}</p> : null}
                  {request.resolution_notes ? <p className="mt-1 text-xs text-muted-foreground">Resolution: {request.resolution_notes}</p> : null}
                </div>
                {request.status === "pending" || request.status === "in_progress" ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setError("");
                      setTarget(request);
                      setApprove(true);
                      setNotes(request.resolution_notes || "");
                    }}
                  >
                    Process
                  </Button>
                ) : (
                  <span className="text-xs text-muted-foreground">{request.processed_at ? `Processed ${formatDateTime(request.processed_at)}` : "No action"}</span>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      ) : (
        <EmptyPanel icon={<FileClock className="h-5 w-5" />} title="No data requests" description="Deletion and export requests submitted by donors appear here." />
      )}

      <Dialog
        open={Boolean(target)}
        onOpenChange={(open) => (!open ? setTarget(null) : undefined)}
        title="Process data-subject request"
        description="Record a legally defensible decision. Do not promise deletion of records that must be retained."
        footer={
          <>
            <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
            <Button variant={approve ? "success" : "destructive"} loading={process.isPending} onClick={() => process.mutate()}>
              {approve ? "Approve request" : "Reject request"}
            </Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <Field label="Decision" htmlFor="privacy_decision">
            <Select id="privacy_decision" value={approve ? "approve" : "reject"} onChange={(event) => setApprove(event.target.value === "approve")}>
              <option value="approve">Approve</option>
              <option value="reject">Reject</option>
            </Select>
          </Field>
          <Field label="Decision notes" htmlFor="privacy_notes" hint="Explain what was retained and why.">
            <Textarea id="privacy_notes" value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}

function AuditTab() {
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [actor, setActor] = useState("");
  const [page, setPage] = useState(1);
  const debouncedAction = useDebounce(action, 350);
  const debouncedEntity = useDebounce(entityType, 350);
  const debouncedActor = useDebounce(actor, 350);

  const logs = useQuery({
    queryKey: ["admin", "audit", debouncedAction, debouncedEntity, debouncedActor, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: "50" });
      if (debouncedAction) query.set("action", debouncedAction);
      if (debouncedEntity) query.set("entity_type", debouncedEntity);
      if (debouncedActor) query.set("actor", debouncedActor);
      const data = await api.get<{ results: AuditLog[]; count: number }>(`/security/admin/audit-logs/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input value={action} onChange={(event) => { setAction(event.target.value); setPage(1); }} placeholder="Filter action e.g. admin.user" aria-label="Filter audit action" />
          <Input value={entityType} onChange={(event) => { setEntityType(event.target.value); setPage(1); }} placeholder="Entity type e.g. user" aria-label="Filter entity type" />
          <Input value={actor} onChange={(event) => { setActor(event.target.value); setPage(1); }} placeholder="Actor email" aria-label="Filter actor" />
        </CardContent>
      </Card>

      {logs.isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : logs.isError ? (
        <QueryError error={logs.error} retry={() => logs.refetch()} />
      ) : logs.data?.items.length ? (
        <>
          <Card>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-sm">
                  <thead>
                    <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-medium">When</th>
                      <th className="px-3 py-3 font-medium">Actor</th>
                      <th className="px-3 py-3 font-medium">Action</th>
                      <th className="px-3 py-3 font-medium">Entity</th>
                      <th className="px-3 py-3 font-medium">IP</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logs.data.items.map((log) => (
                      <tr key={log.id} className="border-b align-top last:border-0">
                        <td className="px-4 py-3 text-xs text-muted-foreground">{formatDateTime(log.created_at)}</td>
                        <td className="px-3 py-3 text-xs">{log.actor?.full_name ?? "System"}</td>
                        <td className="px-3 py-3">
                          <p className="font-mono text-xs font-semibold">{log.action}</p>
                          {Object.keys(log.metadata ?? {}).length ? (
                            <p className="mt-0.5 max-w-[320px] truncate font-mono text-[10px] text-muted-foreground">{JSON.stringify(log.metadata)}</p>
                          ) : null}
                        </td>
                        <td className="px-3 py-3 text-xs">
                          <p>{log.entity_type}</p>
                          <p className="font-mono text-[10px] text-muted-foreground">{log.entity_id}</p>
                        </td>
                        <td className="px-3 py-3 font-mono text-[11px] text-muted-foreground">{log.ip_address ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
          <Pagination page={page} pageSize={50} count={logs.data.count} onPageChange={setPage} />
        </>
      ) : (
        <EmptyPanel icon={<ScrollText className="h-5 w-5" />} title="No audit events" description="Sensitive actions are recorded here as they happen." />
      )}
    </div>
  );
}

function LoginAttemptsTab() {
  const attempts = useQuery({
    queryKey: ["admin", "login-attempts"],
    queryFn: () => api.get<LoginAttempt[]>("/security/admin/login-attempts/"),
  });

  if (attempts.isLoading) return <Skeleton className="h-72 w-full" />;
  if (attempts.isError) return <QueryError error={attempts.error} retry={() => attempts.refetch()} />;
  if (!attempts.data?.length) {
    return <EmptyPanel icon={<LockKeyhole className="h-5 w-5" />} title="No failed logins" description="Failed authentication attempts are listed here for security review." />;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent failed sign-in attempts</CardTitle>
        <p className="text-xs text-muted-foreground">Most recent 100 failures. Use this for investigation, not automatic blocking.</p>
      </CardHeader>
      <CardContent className="p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[620px] text-sm">
            <thead>
              <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                <th className="px-4 py-3 font-medium">Email</th>
                <th className="px-3 py-3 font-medium">IP address</th>
                <th className="px-3 py-3 font-medium">When</th>
              </tr>
            </thead>
            <tbody>
              {attempts.data.map((attempt, index) => (
                <tr key={`${attempt.email}-${attempt.created_at}-${index}`} className="border-b last:border-0">
                  <td className="px-4 py-3">{attempt.email}</td>
                  <td className="px-3 py-3 font-mono text-xs">{attempt.ip_address || "—"}</td>
                  <td className="px-3 py-3 text-xs text-muted-foreground">{formatDateTime(attempt.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}
