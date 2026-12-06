"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertTriangle, BarChart3, Boxes, Droplets, Play, Sparkles, TrendingUp, UsersRound } from "lucide-react";
import { useState } from "react";

import { BreakdownChart, ForecastChart, TrendChart } from "@/components/charts";
import { EmptyPanel, QueryError } from "@/components/feedback";
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, PageHeader, Select, Skeleton, StatCard } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { ForecastSnapshot } from "@/lib/types";
import { COMPONENTS, formatNumber, titleCase } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

type Row = Record<string, any>;

function endpointFor(user: ReturnType<typeof useCurrentUser>) {
  if (hasRole(user, "super_admin", "regional_admin")) return { key: "admin", path: "admin" };
  if (hasRole(user, "blood_bank_staff")) return { key: "blood-bank", path: "blood-bank" };
  if (hasRole(user, "hospital_staff")) return { key: "hospital", path: "hospital" };
  if (hasRole(user, "donor")) return { key: "donor", path: "donor" };
  if (hasRole(user, "patient")) return { key: "requester", path: "requester" };
  if (hasRole(user, "volunteer")) return { key: "volunteer", path: "volunteer" };
  return null;
}

const KPI_FIELDS: Record<string, Array<{ key: string; label: string; suffix?: string }>> = {
  donor: [
    { key: "total_donations", label: "Total donations" },
    { key: "units_donated", label: "Units donated" },
    { key: "upcoming_appointments", label: "Upcoming appointments" },
    { key: "pending_invitations", label: "Pending invitations" },
    { key: "accepted_invitations", label: "Accepted invitations" },
    { key: "nearby_camps", label: "Nearby camps" },
  ],
  requester: [
    { key: "total_requests", label: "Total requests" },
    { key: "active_requests", label: "Active requests" },
    { key: "fulfilled_requests", label: "Fulfilled requests" },
    { key: "fulfilment_rate", label: "Fulfilment rate", suffix: "%" },
    { key: "donors_invited", label: "Donors invited" },
    { key: "donors_accepted", label: "Donors accepted" },
  ],
  hospital: [
    { key: "active_verified_requests", label: "Active verified requests" },
    { key: "pending_verification", label: "Pending verification" },
    { key: "appointments_today", label: "Appointments today" },
    { key: "inventory_available_units", label: "Available units" },
    { key: "fulfilled_this_month", label: "Fulfilled this month" },
    { key: "donors_contacted", label: "Donors contacted" },
  ],
  "blood-bank": [
    { key: "available_units", label: "Available units" },
    { key: "reserved_units", label: "Reserved units" },
    { key: "pending_testing", label: "Pending testing" },
    { key: "expiring_in_7_days", label: "Expiring in 7 days" },
    { key: "active_reservations", label: "Active reservations" },
    { key: "issued_units", label: "Issued units" },
  ],
  volunteer: [
    { key: "assigned_requests", label: "Assigned requests" },
    { key: "critical_assigned", label: "Critical assigned" },
    { key: "upcoming_camps", label: "Upcoming camps" },
  ],
};

export default function AnalyticsPage() {
  const user = useCurrentUser();
  const endpoint = endpointFor(user);
  const staff = hasRole(user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");
  const admin = hasRole(user, "regional_admin", "super_admin");
  const [forecastComponent, setForecastComponent] = useState("rbc");
  const [forecastRegion, setForecastRegion] = useState("Chennai");
  const [trainError, setTrainError] = useState("");

  const analytics = useQuery({
    queryKey: ["analytics", "page", endpoint?.key],
    queryFn: () => api.get<Row>(`/analytics/${endpoint?.path}/`),
    enabled: Boolean(endpoint),
  });

  const forecast = useQuery({
    queryKey: ["analytics", "forecast", forecastComponent, forecastRegion],
    queryFn: () =>
      api.get<ForecastSnapshot>(
        `/analytics/forecast/?component=${forecastComponent}&region=${encodeURIComponent(forecastRegion)}`,
      ),
    enabled: staff,
  });

  const queryClient = useQueryClient();
  const { toast } = useToast();

  const train = useMutation({
    mutationFn: () =>
      api.post<{ is_synthetic: boolean; metrics: Record<string, number>; note: string }>("/analytics/forecast/train/", {
        region: forecastRegion,
        component: forecastComponent,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["analytics", "forecast"] });
      toast({
        title: "Synthetic forecast trained",
        description: "Stored as synthetic. It is not connected to live inventory or clinical planning.",
        variant: "success",
      });
      setTrainError("");
    },
    onError: (caught) => setTrainError((caught as ApiError).message),
  });

  if (!endpoint) {
    return (
      <div>
        <PageHeader eyebrow="Insights" title="Analytics" />
        <EmptyPanel title="No analytics scope" description="This account has no analytics scope assigned." />
      </div>
    );
  }

  const data = analytics.data ?? {};

  const kpis = (KPI_FIELDS[endpoint.key] ?? []).map((field) => ({
    ...field,
    value: data[field.key],
  }));

  const statusData = Array.isArray(data.status_breakdown)
    ? data.status_breakdown.map((row: Row) => ({ name: titleCase(row.status), value: row.count }))
    : [];
  const trendData = Array.isArray(data.demand_trend)
    ? data.demand_trend.map((row: Row) => ({ day: row.day, count: row.count }))
    : Array.isArray(data.donation_trend)
      ? data.donation_trend.map((row: Row) => ({ day: row.donated_at, count: row.count }))
      : Array.isArray(data.movement_trend)
        ? data.movement_trend.map((row: Row) => ({ day: row.day, count: row.count }))
        : [];
  const groupData = Array.isArray(data.by_blood_group)
    ? data.by_blood_group.map((row: Row) => ({ name: row.blood_group ?? row.group, value: row.count }))
    : [];
  const extraBreakdown =
    Array.isArray(data.by_component) && !groupData.length
      ? data.by_component.map((row: Row) => ({ name: titleCase(row.component), value: row.count }))
      : [];

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Live insight"
        title="Analytics"
        description="Every chart reads this deployment's records. No estimates are filled in when data is missing."
        actions={<Badge tone="green">Live data</Badge>}
      />

      {analytics.isError ? <QueryError error={analytics.error} retry={() => analytics.refetch()} /> : null}

      {endpoint.key === "donor" && data.has_profile === false ? (
        <Alert tone="blue" title="No donor profile yet">
          Donor analytics appear after you create a donor profile.
        </Alert>
      ) : null}

      {kpis.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {kpis.map((kpi, index) => {
            const icons = [Droplets, Activity, Boxes, UsersRound, AlertTriangle, TrendingUp];
            const Icon = icons[index % icons.length];
            return (
              <StatCard
                key={kpi.key}
                label={kpi.label}
                value={
                  analytics.isLoading ? (
                    <Skeleton className="h-8 w-16" />
                  ) : kpi.value === undefined || kpi.value === null ? (
                    "—"
                  ) : typeof kpi.value === "number" ? (
                    `${formatNumber(kpi.value)}${kpi.suffix ?? ""}`
                  ) : (
                    String(kpi.value)
                  )
                }
                icon={<Icon className="h-5 w-5" />}
                tone={(["red", "blue", "green", "violet", "amber", "slate"] as const)[index % 6]}
              />
            );
          })}
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[1.35fr_0.65fr]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><BarChart3 className="h-4 w-4 text-[#DC2626]" /> Activity trend</CardTitle>
            <p className="text-xs text-muted-foreground">Recorded events over time. Blank means no recorded activity.</p>
          </CardHeader>
          <CardContent>
            {analytics.isLoading ? <Skeleton className="h-60 w-full" /> : <TrendChart data={trendData} label={endpoint.key === "donor" ? "Donations" : "Requests"} />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{groupData.length ? "Inventory by blood group" : "Status breakdown"}</CardTitle>
            <p className="text-xs text-muted-foreground">Counts, not projections.</p>
          </CardHeader>
          <CardContent>
            {analytics.isLoading ? (
              <Skeleton className="h-60 w-full" />
            ) : (
              <BreakdownChart data={groupData.length ? groupData : statusData.length ? statusData : extraBreakdown} layout="donut" />
            )}
          </CardContent>
        </Card>
      </div>

      {Array.isArray(data.regional_demand) && data.regional_demand.length ? (
        <Card>
          <CardHeader>
            <CardTitle>Regional demand</CardTitle>
          </CardHeader>
          <CardContent>
            <BreakdownChart
              data={data.regional_demand.map((row: Row) => ({ name: row.facility__city ?? "Unknown", value: row.count }))}
              height={280}
            />
          </CardContent>
        </Card>
      ) : null}

      {staff ? (
        <Card>
          <CardHeader className="flex-col gap-3 md:flex-row md:items-end md:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-[#DC2626]" /> Demand forecast</CardTitle>
              <p className="text-xs text-muted-foreground">
                Synthetic baseline only. Not connected to live inventory and not for clinical supply decisions.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Select value={forecastComponent} onChange={(event) => setForecastComponent(event.target.value)} className="w-40" aria-label="Forecast component">
                {COMPONENTS.map((item) => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </Select>
              <Input value={forecastRegion} onChange={(event) => setForecastRegion(event.target.value)} className="w-40" aria-label="Forecast region" />
              {admin ? (
                <Button variant="outline" loading={train.isPending} onClick={() => train.mutate()}>
                  <Play className="h-4 w-4" /> Train baseline
                </Button>
              ) : null}
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {trainError ? <Alert tone="red">{trainError}</Alert> : null}
            {forecast.isLoading ? (
              <Skeleton className="h-64 w-full" />
            ) : forecast.isError ? (
              <QueryError error={forecast.error} retry={() => forecast.refetch()} />
            ) : forecast.data?.available ? (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="amber">Synthetic</Badge>
                  <Badge tone="slate">Model {forecast.data.model_version}</Badge>
                  <Badge tone="slate">{forecast.data.horizon_days} day horizon</Badge>
                  <Badge tone="slate">{titleCase(forecast.data.component)}</Badge>
                  <span className="text-xs text-muted-foreground">{forecast.data.region}</span>
                </div>
                <ForecastChart series={forecast.data.series ?? []} />
                {forecast.data.metrics ? (
                  <div className="grid gap-3 sm:grid-cols-3">
                    {Object.entries(forecast.data.metrics).map(([key, value]) => (
                      <div key={key} className="rounded-xl border bg-muted/20 p-3">
                        <p className="text-[11px] uppercase tracking-wide text-muted-foreground">{titleCase(key)}</p>
                        <p className="mt-1 text-lg font-semibold">{typeof value === "number" ? value.toFixed(2) : String(value)}</p>
                      </div>
                    ))}
                  </div>
                ) : null}
                <Alert tone="amber" title="Synthetic demonstration">
                  {forecast.data.disclaimer}
                </Alert>
              </>
            ) : (
              <EmptyPanel
                icon={<Sparkles className="h-5 w-5" />}
                title="No forecast available"
                description={forecast.data?.message ?? "A super administrator can train the synthetic baseline."}
                action={admin ? <Button variant="outline" loading={train.isPending} onClick={() => train.mutate()}>Train baseline</Button> : undefined}
              />
            )}
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Data provenance</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 text-xs text-muted-foreground sm:grid-cols-2">
          <p>Source: {data.data_source ?? "live"}</p>
          <p>Generated: {data.generated_at ?? "—"}</p>
          <p>Scope: {titleCase(endpoint.key)}</p>
          <p>Facility scoping is enforced by the API for staff analytics.</p>
        </CardContent>
      </Card>
    </div>
  );
}
