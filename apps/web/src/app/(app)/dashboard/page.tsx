"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  Boxes,
  CalendarDays,
  ClipboardCheck,
  Droplets,
  HeartHandshake,
  HeartPulse,
  Hospital,
  Search,
  ShieldCheck,
  Sparkles,
  Tent,
  UsersRound,
} from "lucide-react";
import Link from "next/link";

import { BreakdownChart, TrendChart } from "@/components/charts";
import { EmptyPanel, QueryError } from "@/components/feedback";
import { BloodGroupBadge, StatusBadge, UrgencyBadge } from "@/components/domain/status";
import {
  Alert,
  Badge,
  buttonVariants,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Progress,
  Skeleton,
  StatCard,
} from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useDonorProfile } from "@/lib/hooks";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { Appointment, BloodRequest } from "@/lib/types";
import { componentLabel, formatDateTime, unwrapList, titleCase } from "@/lib/utils";

type Analytics = Record<string, any>;

function roleDashboard(user: ReturnType<typeof useCurrentUser>) {
  if (hasRole(user, "super_admin", "regional_admin")) return { key: "admin", path: "admin" };
  if (hasRole(user, "blood_bank_staff")) return { key: "blood-bank", path: "blood-bank" };
  if (hasRole(user, "hospital_staff")) return { key: "hospital", path: "hospital" };
  if (hasRole(user, "donor")) return { key: "donor", path: "donor" };
  if (hasRole(user, "patient")) return { key: "requester", path: "requester" };
  if (hasRole(user, "volunteer")) return { key: "volunteer", path: "volunteer" };
  return null;
}

export default function DashboardPage() {
  const user = useCurrentUser();
  const role = roleDashboard(user);
  const donor = useDonorProfile(hasRole(user, "donor"));

  const analytics = useQuery({
    queryKey: ["analytics", "dashboard", role?.key],
    queryFn: () => api.get<Analytics>(`/analytics/${role?.path}/`),
    enabled: Boolean(role),
  });

  const recentRequests = useQuery({
    queryKey: ["requests", "recent"],
    queryFn: async () => {
      const data = await api.get<{ results: BloodRequest[] }>("/requests/?page_size=5");
      return unwrapList(data);
    },
  });

  const appointments = useQuery({
    queryKey: ["appointments", "upcoming", "dashboard"],
    queryFn: async () => {
      const data = await api.get<{ results: Appointment[] }>("/appointments/?upcoming=true&page_size=4");
      return unwrapList(data);
    },
  });

  if (!user) return null;
  const data = (analytics.data ?? {}) as Analytics;

  const kpis = (() => {
    switch (role?.key) {
      case "donor":
        return [
          { label: "Total donations", value: data.total_donations ?? "—", icon: Droplets, tone: "red" as const, hint: "Recorded donation history" },
          { label: "Upcoming appointments", value: data.upcoming_appointments ?? "—", icon: CalendarDays, tone: "blue" as const, hint: "Scheduled or confirmed" },
          { label: "Pending invitations", value: data.pending_invitations ?? "—", icon: HeartHandshake, tone: "amber" as const, hint: "From verified facilities" },
          { label: "Nearby camps", value: data.nearby_camps ?? "—", icon: Tent, tone: "green" as const, hint: "Published in your city" },
        ];
      case "requester":
        return [
          { label: "Active requests", value: data.active_requests ?? "—", icon: HeartPulse, tone: "red" as const, hint: "Open requests you created" },
          { label: "Verified requests", value: data.total_requests ?? "—", icon: BadgeCheck, tone: "green" as const, hint: "Total requests" },
          { label: "Donors accepted", value: data.donors_accepted ?? "—", icon: UsersRound, tone: "blue" as const, hint: "Accepted invitations" },
          { label: "Fulfilment rate", value: data.fulfilment_rate !== undefined ? `${data.fulfilment_rate}%` : "—", icon: Activity, tone: "violet" as const, hint: "Completed requests" },
        ];
      case "hospital":
        return [
          { label: "Active verified", value: data.active_verified_requests ?? "—", icon: HeartPulse, tone: "red" as const, hint: "Requests in progress" },
          { label: "Pending verification", value: data.pending_verification ?? "—", icon: ClipboardCheck, tone: "amber" as const, hint: "Awaiting facility review" },
          { label: "Appointments today", value: data.appointments_today ?? "—", icon: CalendarDays, tone: "blue" as const, hint: "Excluding cancellations" },
          { label: "Available units", value: data.inventory_available_units ?? "—", icon: Boxes, tone: "green" as const, hint: "Live facility inventory" },
        ];
      case "blood-bank":
        return [
          { label: "Available units", value: data.available_units ?? "—", icon: Boxes, tone: "green" as const, hint: "Tested and in storage" },
          { label: "Reserved units", value: data.reserved_units ?? "—", icon: ShieldCheck, tone: "violet" as const, hint: "Active reservations" },
          { label: "Expiring in 7 days", value: data.expiring_in_7_days ?? "—", icon: AlertTriangle, tone: "amber" as const, hint: "Review rotation" },
          { label: "Active reservations", value: data.active_reservations ?? "—", icon: ClipboardCheck, tone: "blue" as const, hint: "Across live requests" },
        ];
      case "volunteer":
        return [
          { label: "Assigned requests", value: data.assigned_requests ?? "—", icon: HeartHandshake, tone: "red" as const, hint: "Open requests you coordinate" },
          { label: "Critical assigned", value: data.critical_assigned ?? "—", icon: AlertTriangle, tone: "amber" as const, hint: "Needs attention" },
          { label: "Upcoming camps", value: data.upcoming_camps ?? "—", icon: Tent, tone: "green" as const, hint: "Published camps" },
        ];
      case "admin":
        return [
          { label: "Active requests", value: data.requests?.active ?? "—", icon: HeartPulse, tone: "red" as const, hint: "Across the platform" },
          { label: "Pending facilities", value: data.facilities?.pending ?? "—", icon: Hospital, tone: "amber" as const, hint: "Awaiting verification" },
          { label: "Consenting donors", value: data.donors?.available_consenting ?? "—", icon: UsersRound, tone: "green" as const, hint: "Available and consenting" },
          { label: "Open risk signals", value: data.trust?.open_risk_signals ?? "—", icon: ShieldCheck, tone: "violet" as const, hint: "Moderation queue" },
        ];
      default:
        return [];
    }
  })();

  const statusData = Array.isArray(data.status_breakdown)
    ? data.status_breakdown.map((row: any) => ({ name: titleCase(row.status), value: row.count }))
    : [];
  const demandData = Array.isArray(data.demand_trend)
    ? data.demand_trend.map((row: any) => ({ day: row.day, count: row.count }))
    : Array.isArray(data.donation_trend)
      ? data.donation_trend.map((row: any) => ({ day: row.donated_at, count: row.count }))
      : Array.isArray(data.movement_trend)
        ? data.movement_trend.map((row: any) => ({ day: row.day, count: row.count }))
        : [];
  const groupData = Array.isArray(data.by_blood_group)
    ? data.by_blood_group.map((row: any) => ({ name: row.blood_group ?? row.group, value: row.count }))
    : [];
  const regionalData = Array.isArray(data.regional_demand)
    ? data.regional_demand.map((row: any) => ({ name: row.facility__city ?? "Unknown", value: row.count }))
    : [];

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-2xl border bg-navy p-6 text-white md:p-8">
        <div className="hero-glow absolute inset-0" />
        <div className="relative flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-white/60">
              {titleCase(role?.key ?? "workspace")} dashboard
            </p>
            <h1 className="mt-2 text-2xl font-bold tracking-tight md:text-3xl">
              Good to see you, {user.full_name.split(" ")[0]}.
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-slate-300">
              {role?.key === "donor"
                ? "Your availability, consent and eligibility interval decide when you can be matched. You stay in control."
                : role?.key === "admin"
                  ? "Facility verification, trust signals and live platform health — from real deployment records."
                  : "Coordinate verified requests, donors and inventory with a complete audit trail."}
            </p>
            <div className="mt-4 flex flex-wrap gap-2 text-[11px] text-slate-300">
              <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1">Role: {titleCase(user.primary_role)}</span>
              <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1">
                {user.is_email_verified ? "Email verified" : "Email not verified"}
              </span>
              <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1">
                {data.data_source === "live" || data.data_source === "live_facility_inventory" ? "Live data" : "Role scoped"}
              </span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {hasRole(user, "patient", "volunteer", "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin") ? (
              <Link href="/requests/new" className={buttonVariants({ variant: "primary" })}>
                <HeartPulse className="h-4 w-4" /> New request
              </Link>
            ) : null}
            {hasRole(user, "donor") ? (
              <Link href="/donors/me" className={buttonVariants({ variant: "secondary" })}>
                <Droplets className="h-4 w-4" /> Donor profile
              </Link>
            ) : null}
            <Link href="/assistant" className={buttonVariants({ variant: "outline", className: "border-white/30 bg-white/5 text-white hover:bg-white/10 hover:text-white" })}>
              <Sparkles className="h-4 w-4" /> Ask assistant
            </Link>
          </div>
        </div>
      </section>

      {!user.is_email_verified ? (
        <Alert tone="amber" title="Verify your email to unlock coordination">
          Email verification is required before creating requests or accepting donor invitations.{" "}
          <Link href="/settings" className="font-semibold underline">
            Open account settings
          </Link>
        </Alert>
      ) : null}

      {hasRole(user, "donor") && donor.data === null ? (
        <Alert tone="blue" title="Create your donor profile">
          Add your blood group, city and consent preferences to become visible to verified facilities.{" "}
          <Link href="/donors/me" className="font-semibold underline">
            Create profile
          </Link>
        </Alert>
      ) : null}

      {kpis.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {kpis.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <StatCard
                key={kpi.label}
                label={kpi.label}
                value={analytics.isLoading ? <Skeleton className="h-8 w-16" /> : kpi.value}
                hint={kpi.hint}
                icon={<Icon className="h-5 w-5" />}
                tone={kpi.tone}
              />
            );
          })}
        </div>
      ) : null}

      {analytics.isError ? <QueryError error={analytics.error} retry={() => analytics.refetch()} /> : null}

      <div className="grid gap-4 lg:grid-cols-[1.35fr_0.65fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>{role?.key === "donor" ? "Donation history" : "Demand trend"}</CardTitle>
              <p className="text-xs text-muted-foreground">
                {role?.key === "donor" ? "Recorded donations, not self-reported." : "Live records from this deployment."}
              </p>
            </div>
            <Badge tone="slate">Live</Badge>
          </CardHeader>
          <CardContent>
            {analytics.isLoading ? <Skeleton className="h-60 w-full" /> : <TrendChart data={demandData} />}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{role?.key === "admin" ? "Regional demand" : "Status breakdown"}</CardTitle>
            <p className="text-xs text-muted-foreground">Counts are not estimates or projections.</p>
          </CardHeader>
          <CardContent>
            {analytics.isLoading ? (
              <Skeleton className="h-60 w-full" />
            ) : (
              <BreakdownChart data={role?.key === "admin" ? regionalData : statusData} layout="donut" />
            )}
          </CardContent>
        </Card>
      </div>

      {role?.key === "blood-bank" || role?.key === "hospital" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Inventory by blood group</CardTitle>
            </CardHeader>
            <CardContent>
              {analytics.isLoading ? <Skeleton className="h-56 w-full" /> : <BreakdownChart data={groupData} />}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Quick actions</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2">
              {[
                { href: "/inventory", label: "Open inventory", icon: Boxes },
                { href: "/requests", label: "Review requests", icon: ClipboardCheck },
                { href: "/appointments", label: "Appointments", icon: CalendarDays },
                { href: "/donors", label: "Donor directory", icon: Search },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="flex items-center gap-3 rounded-xl border bg-muted/20 p-3 text-sm font-medium transition hover:bg-muted"
                  >
                    <span className="rounded-lg bg-card p-2 text-[#DC2626] shadow-sm">
                      <Icon className="h-4 w-4" />
                    </span>
                    {item.label}
                    <ArrowRight className="ml-auto h-4 w-4 text-muted-foreground" />
                  </Link>
                );
              })}
            </CardContent>
          </Card>
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Recent requests</CardTitle>
              <p className="text-xs text-muted-foreground">Scoped to your role and facility.</p>
            </div>
            <Link href="/requests" className="text-xs font-semibold text-[#DC2626] hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardContent className="space-y-2">
            {recentRequests.isLoading ? (
              Array.from({ length: 3 }).map((_, index) => <Skeleton key={index} className="h-16 w-full" />)
            ) : recentRequests.isError ? (
              <QueryError error={recentRequests.error} retry={() => recentRequests.refetch()} />
            ) : recentRequests.data?.length ? (
              recentRequests.data.map((request) => (
                <Link
                  key={request.id}
                  href={`/requests/${request.id}`}
                  className="flex items-center gap-3 rounded-xl border p-3 transition hover:bg-muted/50"
                >
                  <BloodGroupBadge group={request.blood_group} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">
                      {componentLabel(request.component)} · {request.units_required} unit{request.units_required === 1 ? "" : "s"}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {request.facility_name ?? request.facility?.name} · {formatDateTime(request.created_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-col items-end gap-1">
                    <StatusBadge status={request.status} />
                    <UrgencyBadge urgency={request.urgency} />
                  </div>
                </Link>
              ))
            ) : (
              <EmptyPanel title="No requests yet" description="Requests you can see will appear here." />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Upcoming appointments</CardTitle>
              <p className="text-xs text-muted-foreground">Reminders are sent by the backend scheduler.</p>
            </div>
            <Link href="/appointments" className="text-xs font-semibold text-[#DC2626] hover:underline">
              Manage
            </Link>
          </CardHeader>
          <CardContent className="space-y-2">
            {appointments.isLoading ? (
              Array.from({ length: 3 }).map((_, index) => <Skeleton key={index} className="h-16 w-full" />)
            ) : appointments.data?.length ? (
              appointments.data.map((appointment) => (
                <div key={appointment.id} className="flex items-center gap-3 rounded-xl border p-3">
                  <span className="rounded-lg bg-sky-50 p-2 text-sky-600 dark:bg-sky-950/40 dark:text-sky-300">
                    <CalendarDays className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">{appointment.facility?.name}</p>
                    <p className="text-xs text-muted-foreground">{formatDateTime(appointment.scheduled_at)}</p>
                  </div>
                  <StatusBadge status={appointment.status} />
                </div>
              ))
            ) : (
              <EmptyPanel title="No upcoming appointments" description="Book a slot from the appointments page." />
            )}
          </CardContent>
        </Card>
      </div>

      {hasRole(user, "donor") && donor.data ? (
        <Card>
          <CardHeader>
            <CardTitle>Donor readiness</CardTitle>
            <p className="text-xs text-muted-foreground">You can pause availability or withdraw consent at any time.</p>
          </CardHeader>
          <CardContent className="grid gap-6 md:grid-cols-2">
            <div className="space-y-3">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Profile completion</span>
                <span className="font-semibold">{donor.data.completion_score}%</span>
              </div>
              <Progress value={donor.data.completion_score} />
              <div className="flex flex-wrap gap-2">
                <Badge tone={donor.data.is_available ? "green" : "slate"}>{donor.data.is_available ? "Available" : "Paused"}</Badge>
                <Badge tone={donor.data.matching_consent ? "green" : "red"}>{donor.data.matching_consent ? "Matching consent" : "No matching consent"}</Badge>
                <Badge tone="slate">{donor.data.blood_group || "Blood group missing"}</Badge>
                <Badge tone="slate">{donor.data.donation_radius_km} km radius</Badge>
              </div>
            </div>
            <div className="space-y-2 text-sm">
              <p className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Display name</span>
                <span className="font-medium">{donor.data.display_name || "—"}</span>
              </p>
              <p className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Last donation</span>
                <span className="font-medium">{donor.data.last_donation_date ?? "—"}</span>
              </p>
              <p className="flex justify-between">
                <span className="text-muted-foreground">Verification</span>
                <span className="font-medium capitalize">{donor.data.verification_status}</span>
              </p>
              <Link href="/donors/me" className={buttonVariants({ variant: "outline", size: "sm", className: "mt-2" })}>
                Update donor settings
              </Link>
            </div>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
