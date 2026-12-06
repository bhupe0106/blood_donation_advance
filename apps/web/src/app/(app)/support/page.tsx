"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, LifeBuoy, MessageSquarePlus, ShieldAlert, Ticket } from "lucide-react";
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
  Select,
  Skeleton,
  Tabs,
  Textarea,
} from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import type { SupportTicket } from "@/lib/types";
import { formatDateTime, statusTone, titleCase } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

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

const TICKET_CATEGORIES = [
  { value: "account", label: "Account access" },
  { value: "donation", label: "Donation process" },
  { value: "request", label: "Blood request" },
  { value: "appointment", label: "Appointment" },
  { value: "privacy", label: "Privacy & data" },
  { value: "technical", label: "Technical issue" },
  { value: "other", label: "Other" },
];

const REPORT_CATEGORIES = [
  { value: "suspicious_request", label: "Suspicious request" },
  { value: "spam", label: "Spam or repeated alerts" },
  { value: "abusive_message", label: "Abusive message" },
  { value: "privacy", label: "Privacy concern" },
  { value: "impersonation", label: "Impersonation" },
  { value: "other", label: "Other" },
];

export default function SupportPage() {
  const [tab, setTab] = useState<"tickets" | "report">("tickets");

  return (
    <div>
      <PageHeader
        eyebrow="Help centre"
        title="Support"
        description="Raise a support ticket or report a safety concern. For a medical emergency, call local emergency services — this queue is not monitored in real time."
      />

      <Tabs
        className="mb-5"
        value={tab}
        onChange={(value) => setTab(value as "tickets" | "report")}
        tabs={[
          { value: "tickets", label: "My tickets" },
          { value: "report", label: "Report a concern" },
        ]}
      />

      {tab === "tickets" ? <TicketsPanel /> : <ReportPanel />}
    </div>
  );
}

function TicketsPanel() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [createOpen, setCreateOpen] = useState(false);
  const [active, setActive] = useState<SupportTicket | null>(null);
  const [reply, setReply] = useState("");
  const [replyError, setReplyError] = useState("");

  const tickets = useQuery({
    queryKey: ["support", "tickets"],
    queryFn: () => api.get<SupportTicket[]>("/support/tickets/"),
  });

  const comment = useMutation({
    mutationFn: () => api.post(`/support/tickets/${active?.id}/comments/`, { message: reply }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["support", "tickets"] });
      setReply("");
      toast({ title: "Reply sent", description: "Support staff can now see your message.", variant: "success" });
    },
    onError: (caught) => setReplyError((caught as ApiError).message),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          {tickets.data?.length ? `${tickets.data.length} ticket(s) raised from this account.` : "No tickets yet."}
        </p>
        <Button onClick={() => setCreateOpen(true)}>
          <MessageSquarePlus className="h-4 w-4" /> New ticket
        </Button>
      </div>

      {tickets.isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-24 w-full" />
          ))}
        </div>
      ) : tickets.isError ? (
        <QueryError error={tickets.error} retry={() => tickets.refetch()} />
      ) : tickets.data?.length ? (
        <div className="grid gap-3 lg:grid-cols-2">
          {tickets.data.map((ticket) => (
            <Card key={ticket.id}>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold">{ticket.subject}</p>
                    <p className="font-mono text-[11px] text-muted-foreground">{ticket.code}</p>
                  </div>
                  <Badge tone={statusTone(ticket.status)}>{titleCase(ticket.status)}</Badge>
                </div>
                <p className="line-clamp-2 text-sm text-muted-foreground">{ticket.description}</p>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                  <Badge tone="slate">{titleCase(ticket.category)}</Badge>
                  <span>Priority: {titleCase(ticket.priority)}</span>
                  <span>· Updated {formatDateTime(ticket.updated_at)}</span>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setReply("");
                    setReplyError("");
                    setActive(ticket);
                  }}
                >
                  View conversation
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <EmptyPanel
          icon={<LifeBuoy className="h-5 w-5" />}
          title="No support tickets"
          description="Open a ticket for account, donation, request or privacy questions. Never include passwords or one-time codes."
          action={<Button onClick={() => setCreateOpen(true)}>Raise a ticket</Button>}
        />
      )}

      <CreateTicketDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        onCreated={() => queryClient.invalidateQueries({ queryKey: ["support", "tickets"] })}
      />

      <Dialog
        open={Boolean(active)}
        onOpenChange={(open) => (!open ? setActive(null) : undefined)}
        title={active ? `${active.code} · ${active.subject}` : "Ticket"}
        description="Support replies appear here. Internal staff notes are hidden from your view."
        size="lg"
        footer={
          <>
            <Button variant="outline" onClick={() => setActive(null)}>Close</Button>
            <Button loading={comment.isPending} disabled={!reply.trim()} onClick={() => comment.mutate()}>
              Send reply
            </Button>
          </>
        }
      >
        {active ? (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Badge tone={statusTone(active.status)}>{titleCase(active.status)}</Badge>
              <Badge tone="slate">{titleCase(active.category)}</Badge>
              <Badge tone="slate">Priority: {titleCase(active.priority)}</Badge>
            </div>

            <div className="max-h-72 space-y-2 overflow-y-auto rounded-xl border bg-muted/20 p-3">
              {active.events.length ? (
                active.events.map((event) => (
                  <div key={event.id} className="rounded-lg border bg-card p-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{event.actor_name}</span>
                      <span className="text-muted-foreground">{formatDateTime(event.created_at)}</span>
                    </div>
                    <p className="mt-1 whitespace-pre-wrap">{event.message}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No messages yet.</p>
              )}
            </div>

            {replyError ? <Alert tone="red">{replyError}</Alert> : null}
            <Field label="Your reply" htmlFor="ticket_reply" hint="Never include passwords, OTPs or patient identifiers.">
              <Textarea id="ticket_reply" value={reply} onChange={(event) => setReply(event.target.value)} />
            </Field>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}

function CreateTicketDialog({
  open,
  onOpenChange,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated: () => void;
}) {
  const { toast } = useToast();
  const [form, setForm] = useState({ subject: "", category: "account", priority: "normal", description: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const create = useMutation({
    mutationFn: () => api.post<SupportTicket>("/support/tickets/", form),
    onSuccess: () => {
      onCreated();
      onOpenChange(false);
      setForm({ subject: "", category: "account", priority: "normal", description: "" });
      toast({ title: "Ticket created", description: "Support can now see your request.", variant: "success" });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Raise a support ticket"
      description="Describe the issue with enough detail to investigate. Do not include clinical data you cannot verify."
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button loading={create.isPending} onClick={() => create.mutate()}>Submit ticket</Button>
        </>
      }
    >
      {error ? <Alert tone="red">{error}</Alert> : null}
      <div className="mt-3 space-y-4">
        <Field label="Subject" htmlFor="ticket_subject" error={errors.subject}>
          <Input id="ticket_subject" value={form.subject} onChange={(event) => setForm((current) => ({ ...current, subject: event.target.value }))} maxLength={180} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Category" htmlFor="ticket_category" error={errors.category}>
            <Select id="ticket_category" value={form.category} onChange={(event) => setForm((current) => ({ ...current, category: event.target.value }))}>
              {TICKET_CATEGORIES.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </Select>
          </Field>
          <Field label="Priority" htmlFor="ticket_priority" error={errors.priority}>
            <Select id="ticket_priority" value={form.priority} onChange={(event) => setForm((current) => ({ ...current, priority: event.target.value }))}>
              <option value="low">Low</option>
              <option value="normal">Normal</option>
              <option value="high">High</option>
            </Select>
          </Field>
        </div>
        <Field label="Description" htmlFor="ticket_description" error={errors.description} hint="At least 20 characters.">
          <Textarea
            id="ticket_description"
            value={form.description}
            onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
            placeholder="What happened, when, and what you expected."
            className="min-h-[120px]"
          />
        </Field>
      </div>
    </Dialog>
  );
}

function ReportPanel() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [form, setForm] = useState({ category: "suspicious_request", description: "", request_id: "", reported_user_id: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const reports = useQuery({
    queryKey: ["support", "abuse-reports"],
    queryFn: () => api.get<AbuseReport[]>("/security/reports/mine/"),
  });

  const submit = useMutation({
    mutationFn: () =>
      api.post<AbuseReport>("/security/reports/", {
        category: form.category,
        description: form.description,
        request_id: form.request_id || null,
        reported_user_id: form.reported_user_id || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["support", "abuse-reports"] });
      setForm({ category: "suspicious_request", description: "", request_id: "", reported_user_id: "" });
      setErrors({});
      toast({ title: "Concern reported", description: "A moderator will review it. Reporting is not an emergency channel.", variant: "success" });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  return (
    <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-[#DC2626]" /> Report a safety or privacy concern
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            Use this for suspicious requests, abusive messages, spam, impersonation or privacy concerns. Reports are
            reviewed by a human moderator.
          </p>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError("");
              setErrors({});
              submit.mutate();
            }}
          >
            {error ? <Alert tone="red">{error}</Alert> : null}
            <Field label="Category" htmlFor="report_category" error={errors.category}>
              <Select id="report_category" value={form.category} onChange={(event) => setForm((current) => ({ ...current, category: event.target.value }))}>
                {REPORT_CATEGORIES.map((item) => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </Select>
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Request ID (optional)" htmlFor="report_request" error={errors.request_id} hint="Only if the concern relates to a blood request.">
                <Input id="report_request" value={form.request_id} onChange={(event) => setForm((current) => ({ ...current, request_id: event.target.value }))} placeholder="Request UUID" />
              </Field>
              <Field label="Reported user ID (optional)" htmlFor="report_user" error={errors.reported_user_id}>
                <Input id="report_user" value={form.reported_user_id} onChange={(event) => setForm((current) => ({ ...current, reported_user_id: event.target.value }))} placeholder="User UUID" />
              </Field>
            </div>
            <Field label="What happened?" htmlFor="report_description" error={errors.description} hint="At least 10 characters. Do not include patient identifiers or test results.">
              <Textarea
                id="report_description"
                value={form.description}
                onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
                className="min-h-[120px]"
              />
            </Field>
            <Button type="submit" loading={submit.isPending}>
              <AlertTriangle className="h-4 w-4" /> Submit report
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Alert tone="amber" title="Not an emergency channel">
          If someone is in immediate danger or needs urgent blood, contact local emergency services and the treating
          hospital directly. Moderators do not dispatch help.
        </Alert>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Your reports</CardTitle>
          </CardHeader>
          <CardContent>
            {reports.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : reports.isError ? (
              <p className="text-xs text-muted-foreground">Your reports are unavailable right now.</p>
            ) : reports.data?.length ? (
              <div className="space-y-2">
                {reports.data.map((report) => (
                  <div key={report.id} className="rounded-xl border p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{titleCase(report.category)}</span>
                      <Badge tone={statusTone(report.status)}>{titleCase(report.status)}</Badge>
                    </div>
                    <p className="mt-1 text-muted-foreground">{formatDateTime(report.created_at)}</p>
                    <p className="mt-1 line-clamp-2">{report.description}</p>
                    {report.resolution_notes ? <p className="mt-1 text-muted-foreground">Resolution: {report.resolution_notes}</p> : null}
                  </div>
                ))}
              </div>
            ) : (
              <p className="flex items-center gap-2 text-xs text-muted-foreground">
                <Ticket className="h-4 w-4" /> You have not submitted any reports.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
