"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  Circle,
  Clock,
  Droplets,
  HeartHandshake,
  MapPin,
  MessageSquare,
  Play,
  Send,
  ShieldCheck,
  Sparkles,

  XCircle,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { EmergencyBadge, StatusBadge, UrgencyBadge, VerificationBadge } from "@/components/domain/status";
import {
  Alert,
  Badge,
  Button,
  buttonVariants,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataRow,
  Progress,
  Skeleton,
  Textarea,
  Field,
  Input,
} from "@/components/ui/primitives";
import { Dialog } from "@/components/ui/dialog";
import { api, ApiError } from "@/lib/api";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { BloodRequest, DonorResponse, MatchingRun } from "@/lib/types";
import { componentLabel, formatDateTime, titleCase } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

type ActionType = "verify" | "reject" | "cancel" | "fulfill" | "match" | "invite";

export default function RequestDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const user = useCurrentUser();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [dialog, setDialog] = useState<ActionType | null>(null);
  const [note, setNote] = useState("");
  const [units, setUnits] = useState("1");
  const [radius, setRadius] = useState("25");
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState("");

  const requestQuery = useQuery({
    queryKey: ["request", id],
    queryFn: () => api.get<BloodRequest>(`/requests/${id}/`),
  });

  const staff = hasRole(user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");
  const donor = hasRole(user, "donor");
  const admin = hasRole(user, "regional_admin", "super_admin");

  const matching = useQuery({
    queryKey: ["matching", id],
    queryFn: () => api.get<{ run: MatchingRun | null }>(`/matches/requests/${id}/`),
    enabled: staff || admin,
  });

  const invitations = useQuery({
    queryKey: ["invitations", "pending"],
    queryFn: () => api.get<Array<DonorResponse & { request?: BloodRequest }>>("/requests/invitations/?pending=true"),
    enabled: donor,
  });

  const pendingInvitation = invitations.data?.find((item) => item.request?.id === id);

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["request", id] });
    queryClient.invalidateQueries({ queryKey: ["requests"] });
    queryClient.invalidateQueries({ queryKey: ["matching", id] });
    queryClient.invalidateQueries({ queryKey: ["invitations"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  }

  const action = useMutation({
    mutationFn: async (type: ActionType) => {
      if (type === "verify") return api.post(`/requests/${id}/verify/`, { note });
      if (type === "reject") return api.post(`/requests/${id}/reject/`, { reason: note });
      if (type === "cancel") return api.post(`/requests/${id}/cancel/`, { reason: note });
      if (type === "fulfill") return api.post(`/requests/${id}/fulfill/`, { units: Number(units), note });
      if (type === "match") return api.post(`/matches/requests/${id}/run/`, { radius_km: Number(radius), limit: 30 });
      const runId = matching.data?.run?.id;
      if (!runId) throw new ApiError(400, "no_run", "Run matching before inviting donors.");
      return api.post(`/matches/runs/${runId}/invite/`, { candidate_ids: selected });
    },
    onSuccess: () => {
      refresh();
      setDialog(null);
      setNote("");
      setSelected([]);
      setError("");
      toast({ title: "Action completed", description: "The request and audit timeline were updated.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const respond = useMutation({
    mutationFn: (decision: "accept" | "decline") => api.post(`/requests/${id}/respond/`, { decision }),
    onSuccess: () => {
      refresh();
      toast({ title: "Response recorded", description: "The facility can see your decision.", variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not respond", description: (caught as ApiError).message, variant: "error" }),
  });

  const conversation = useMutation({
    mutationFn: () => api.post<{ id: string }>(`/messages/requests/${id}/conversation/`),
    onSuccess: (data) => router.push(`/messages/${data.id}`),
    onError: (caught) => toast({ title: "Could not open conversation", description: (caught as ApiError).message, variant: "error" }),
  });

  if (requestQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-28 w-full" />
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-80 lg:col-span-2" />
          <Skeleton className="h-80" />
        </div>
      </div>
    );
  }

  if (requestQuery.isError || !requestQuery.data) {
    return (
      <div className="space-y-4">
        <Link href="/requests" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to requests
        </Link>
        <QueryError error={requestQuery.error} retry={() => requestQuery.refetch()} />
      </div>
    );
  }

  const request = requestQuery.data;
  const isRequester = request.requester?.id === user?.id;
  const progress = request.units_required ? Math.round((request.units_fulfilled / request.units_required) * 100) : 0;
  const open = !["fulfilled", "cancelled", "expired", "rejected"].includes(request.status);
  const canFulfil = staff && ["verified", "donors_contacted", "partial"].includes(request.status);
  const canCancel = open && (isRequester || staff || admin);
  const run = matching.data?.run;
  const candidates = run?.candidates ?? [];
  const allSelected = candidates.length > 0 && selected.length === candidates.length;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <Link href="/requests" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to requests
        </Link>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => conversation.mutate()} loading={conversation.isPending}>
            <MessageSquare className="h-4 w-4" /> Conversation
          </Button>
          {request.can_verify ? (
            <>
              <Button variant="outline" size="sm" onClick={() => setDialog("reject")}>
                <XCircle className="h-4 w-4" /> Reject
              </Button>
              <Button size="sm" onClick={() => setDialog("verify")}>
                <BadgeCheck className="h-4 w-4" /> Verify request
              </Button>
            </>
          ) : null}
          {canFulfil ? (
            <Button size="sm" variant="success" onClick={() => setDialog("fulfill")}>
              <CheckCircle2 className="h-4 w-4" /> Record fulfilment
            </Button>
          ) : null}
          {staff || admin ? (
            <Button size="sm" onClick={() => setDialog("match")}>
              <Play className="h-4 w-4" /> {run ? "Re-run matching" : "Run matching"}
            </Button>
          ) : null}
          {canCancel ? (
            <Button variant="ghost" size="sm" onClick={() => setDialog("cancel")}>
              Cancel request
            </Button>
          ) : null}
        </div>
      </div>

      <Card className="overflow-hidden">
        <div className="border-b bg-navy p-5 text-white md:p-6">
          <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-white/60">{request.request_code}</span>
                {request.is_emergency ? <EmergencyBadge /> : null}
              </div>
              <h1 className="mt-1 text-2xl font-bold tracking-tight md:text-3xl">
                {componentLabel(request.component)} · {request.blood_group}
              </h1>
              <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-300">
                <span className="inline-flex items-center gap-1"><MapPin className="h-4 w-4" /> {request.facility?.name}, {request.facility?.city}</span>
                <span>·</span>
                <span className="inline-flex items-center gap-1"><CalendarClock className="h-4 w-4" /> Required {formatDateTime(request.required_by)}</span>
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={request.status} />
              <UrgencyBadge urgency={request.urgency} />
              <VerificationBadge status={request.verification_status} />
            </div>
          </div>
          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            <div>
              <p className="text-[11px] uppercase tracking-wide text-white/60">Units required</p>
              <p className="mt-1 text-xl font-bold">{request.units_required}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide text-white/60">Fulfilled</p>
              <p className="mt-1 text-xl font-bold">{request.units_fulfilled}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wide text-white/60">Remaining</p>
              <p className="mt-1 text-xl font-bold">{request.units_remaining}</p>
            </div>
          </div>
          <div className="mt-3">
            <Progress value={progress} className="bg-white/15" />
          </div>
        </div>

        <CardContent className="grid gap-6 p-5 md:grid-cols-[1.4fr_0.6fr] md:p-6">
          <div className="space-y-6">
            <section>
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Request details</h2>
              <dl className="mt-2 divide-y">
                <DataRow label="Facility">
                  {request.facility?.name} · {request.facility?.facility_type?.replace("_", " ")}
                </DataRow>
                <DataRow label="Facility phone">{request.facility?.phone || "—"}</DataRow>
                <DataRow label="Patient reference">{request.patient_reference}</DataRow>
                <DataRow label="Component">{componentLabel(request.component)}</DataRow>
                <DataRow label="Blood group">{request.blood_group}</DataRow>
                <DataRow label="Created">{formatDateTime(request.created_at)}</DataRow>
                <DataRow label="Expires">{formatDateTime(request.expires_at)}</DataRow>
                <DataRow label="Verified by">{request.verified_by?.full_name ?? "Not yet verified"}</DataRow>
                <DataRow label="Assigned coordinator">{request.assigned_coordinator?.full_name ?? "Unassigned"}</DataRow>
              </dl>
            </section>

            {request.description ? (
              <section>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Clinical context</h2>
                <p className="mt-2 whitespace-pre-wrap rounded-xl border bg-muted/20 p-4 text-sm leading-relaxed">
                  {request.description}
                </p>
                <p className="mt-2 text-[11px] text-muted-foreground">
                  Provided by the requester. Facility staff remain responsible for clinical verification and screening.
                </p>
              </section>
            ) : null}

            {request.rejection_reason ? (
              <Alert tone="red" title="Rejection reason">
                {request.rejection_reason}
              </Alert>
            ) : null}

            {pendingInvitation ? (
              <Alert tone="blue" title="You have a pending invitation">
                <p>This verified facility invited you for this request. Accepting shares your response with facility staff.</p>
                <div className="mt-3 flex gap-2">
                  <Button size="sm" loading={respond.isPending} onClick={() => respond.mutate("accept")}>
                    <HeartHandshake className="h-4 w-4" /> Accept
                  </Button>
                  <Button size="sm" variant="outline" loading={respond.isPending} onClick={() => respond.mutate("decline")}>
                    Decline
                  </Button>
                </div>
              </Alert>
            ) : null}

            {request.responses?.length ? (
              <section>
                <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Donor responses</h2>
                <div className="mt-2 overflow-hidden rounded-xl border">
                  <table className="w-full text-sm">
                    <thead className="bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 font-medium">Donor</th>
                        <th className="px-3 py-2 font-medium">Group</th>
                        <th className="px-3 py-2 font-medium">Status</th>
                        <th className="px-3 py-2 font-medium">Created</th>
                      </tr>
                    </thead>
                    <tbody>
                      {request.responses.map((response: any) => (
                        <tr key={response.id} className="border-t">
                          <td className="px-3 py-2">{response.donor_name}</td>
                          <td className="px-3 py-2"><Badge tone="red">{response.donor_blood_group}</Badge></td>
                          <td className="px-3 py-2"><StatusBadge status={response.status} /></td>
                          <td className="px-3 py-2 text-xs text-muted-foreground">{formatDateTime(response.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ) : null}
          </div>

          <div className="space-y-4">
            <Card className="border-dashed">
              <CardContent className="space-y-3 p-4 text-sm">
                <div className="flex items-center gap-2 font-semibold">
                  <ShieldCheck className="h-4 w-4 text-[#16A34A]" /> Verification status
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {request.verification_status === "verified"
                    ? "A facility staff member verified this request against facility records."
                    : "Donor matching is blocked until facility staff verify this request."}
                </p>
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Clock className="h-3.5 w-3.5" /> Updated {formatDateTime(request.updated_at)}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Facility</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p className="font-semibold">{request.facility?.name}</p>
                <p className="text-xs text-muted-foreground">
                  {request.facility?.address_line}, {request.facility?.city}, {request.facility?.state} {request.facility?.pincode}
                </p>
                <p className="text-xs"><span className="text-muted-foreground">Hours:</span> {request.facility?.operating_hours}</p>
                <p className="text-xs"><span className="text-muted-foreground">Phone:</span> {request.facility?.phone}</p>
                <Badge tone={request.facility?.verification_status === "verified" ? "green" : "amber"}>
                  {titleCase(request.facility?.verification_status)}
                </Badge>
                <Link href={`/facilities/${request.facility?.id}`} className={buttonVariants({ variant: "outline", size: "sm", className: "w-full" })}>
                  View facility
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <CardTitle className="text-sm">Explainable matching</CardTitle>
                {run ? <Badge tone="slate">{run.algorithm}</Badge> : null}
              </CardHeader>
              <CardContent className="space-y-3 text-xs text-muted-foreground">
                {matching.isLoading ? (
                  <Skeleton className="h-24 w-full" />
                ) : run ? (
                  <>
                    <p>
                      {run.candidate_count} candidate{run.candidate_count === 1 ? "" : "s"} within {run.radius_km} km. Scores
                      combine compatibility, distance, availability, verification, interval, response history and profile
                      quality.
                    </p>
                    <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                      {candidates.slice(0, 12).map((candidate) => (
                        <div key={candidate.id} className="rounded-lg border bg-card p-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <label className="flex items-center gap-2 font-medium text-foreground">
                              <input
                                type="checkbox"
                                className="h-3.5 w-3.5 rounded border-input"
                                checked={selected.includes(candidate.id)}
                                onChange={(event) =>
                                  setSelected((current) =>
                                    event.target.checked
                                      ? [...current, candidate.id]
                                      : current.filter((value) => value !== candidate.id),
                                  )
                                }
                              />
                              {candidate.display_name}
                            </label>
                            <Badge tone="red">{candidate.blood_group}</Badge>
                          </div>
                          <p className="mt-1 text-[11px]">
                            Score {candidate.score} · {candidate.distance_km ?? "—"} km ·{" "}
                            {candidate.available ? "available" : "unavailable"}
                          </p>
                        </div>
                      ))}
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <button
                        className="text-[11px] font-semibold text-muted-foreground hover:text-foreground"
                        onClick={() => setSelected(allSelected ? [] : candidates.map((candidate) => candidate.id))}
                      >
                        {allSelected ? "Clear selection" : "Select all"}
                      </button>
                      <Button size="sm" disabled={!selected.length} onClick={() => setDialog("invite")}>
                        <Send className="h-4 w-4" /> Invite {selected.length || ""}
                      </Button>
                    </div>
                  </>
                ) : (
                  <>
                    <p>No matching run yet. Matching requires a verified request and facility staff access.</p>
                    {staff || admin ? (
                      <Button size="sm" variant="outline" className="w-full" onClick={() => setDialog("match")}>
                        <Sparkles className="h-4 w-4" /> Run matching
                      </Button>
                    ) : null}
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Timeline</CardTitle>
          <p className="text-xs text-muted-foreground">Immutable request events recorded by the API.</p>
        </CardHeader>
        <CardContent>
          {request.events?.length ? (
            <ol className="relative space-y-4 border-l pl-5">
              {request.events.map((event) => (
                <li key={event.id} className="relative">
                  <span className="absolute -left-[27px] top-0.5 rounded-full bg-background p-0.5 text-[#DC2626]">
                    <Circle className="h-3.5 w-3.5 fill-current" />
                  </span>
                  <p className="text-sm font-medium">{event.message}</p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {titleCase(event.event_type)} · {event.actor?.full_name ?? "System"} · {formatDateTime(event.created_at)}
                  </p>
                </li>
              ))}
            </ol>
          ) : (
            <EmptyPanel title="No timeline events" description="The request has no recorded events yet." />
          )}
        </CardContent>
      </Card>

      <Dialog
        open={dialog !== null}
        onOpenChange={(open) => {
          if (!open) setDialog(null);
        }}
        title={
          dialog === "verify"
            ? "Verify this request"
            : dialog === "reject"
              ? "Reject this request"
              : dialog === "cancel"
                ? "Cancel this request"
                : dialog === "fulfill"
                  ? "Record fulfilment"
                  : dialog === "match"
                    ? "Run explainable matching"
                    : "Invite selected donors"
        }
        description={
          dialog === "match"
            ? "Matching ranks consenting, available donors. It does not determine clinical eligibility."
            : dialog === "invite"
              ? `${selected.length} donor(s) will be notified. Contact details remain masked unless donors consent.`
              : "This action is recorded in the audit trail."
        }
        footer={
          <>
            <Button variant="outline" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button
              variant={dialog === "reject" || dialog === "cancel" ? "destructive" : "primary"}
              loading={action.isPending}
              onClick={() => (dialog ? action.mutate(dialog) : undefined)}
            >
              Confirm
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          {error ? <Alert tone="red">{error}</Alert> : null}
          {dialog === "match" ? (
            <Field label="Search radius (km)" htmlFor="radius">
              <Input id="radius" type="number" min={1} max={100} value={radius} onChange={(event) => setRadius(event.target.value)} />
            </Field>
          ) : null}
          {dialog === "fulfill" ? (
            <Field label="Units fulfilled" htmlFor="units">
              <Input
                id="units"
                type="number"
                min={1}
                max={request.units_remaining}
                value={units}
                onChange={(event) => setUnits(event.target.value)}
              />
            </Field>
          ) : null}
          {dialog === "verify" || dialog === "reject" || dialog === "cancel" || dialog === "fulfill" ? (
            <Field
              label={dialog === "reject" || dialog === "cancel" ? "Reason" : "Note"}
              htmlFor="note"
              hint={dialog === "reject" ? "Required. Explain why the request cannot be verified." : undefined}
            >
              <Textarea
                id="note"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder={dialog === "reject" ? "Duplicate request, already covered by the hospital blood bank." : "Optional operational note."}
              />
            </Field>
          ) : null}
          {dialog === "invite" ? (
            <div className="rounded-xl border bg-muted/30 p-3 text-sm">
              {selected.length} candidate(s) selected. Invitations create donor responses and notifications.
            </div>
          ) : null}
        </div>
      </Dialog>

      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <Droplets className="h-3.5 w-3.5" /> All counts are read from this deployment. No clinical eligibility is inferred.
      </div>
    </div>
  );
}
