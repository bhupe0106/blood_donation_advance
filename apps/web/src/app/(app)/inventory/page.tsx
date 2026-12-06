"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Boxes, ClipboardList, PackagePlus, Search, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { Dialog } from "@/components/ui/dialog";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  Field,
  Input,
  PageHeader,
  Pagination,
  Select,
  Skeleton,
  StatCard,
  Tabs,
} from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { useMyFacilities } from "@/lib/hooks";
import type { BloodUnit, StockReservation } from "@/lib/types";
import { BLOOD_GROUPS, COMPONENTS, componentLabel, formatDate, formatDateTime, titleCase, todayISO, unwrapList } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

interface Summary {
  facility_name: string;
  available_units: number;
  reserved_units: number;
  pending_testing: number;
  expiring_in_7_days: number;
  expired_units: number;
  low_stock_components: Array<{ component: string; count: number }>;
  low_stock_threshold: number;
  data_source: string;
}

interface Movement {
  id: string;
  unit_code: string;
  movement_type: string;
  from_status: string;
  to_status: string;
  actor_name: string;
  reason: string;
  created_at: string;
}

const PAGE_SIZE = 25;

export default function InventoryPage() {
  const queryClient = useQueryClient();
  const facilities = useMyFacilities();
  const [facility, setFacility] = useState("");
  const [tab, setTab] = useState<"units" | "reservations" | "movements">("units");
  const [search, setSearch] = useState("");
  const [component, setComponent] = useState("");
  const [bloodGroup, setBloodGroup] = useState("");
  const [availableOnly, setAvailableOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);
  const [discardTarget, setDiscardTarget] = useState<BloodUnit | null>(null);
  const [discardReason, setDiscardReason] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!facility && facilities.data?.length === 1) setFacility(facilities.data[0].id);
  }, [facilities.data, facility]);

  useEffect(() => setPage(1), [facility, search, component, bloodGroup, availableOnly]);

  const facilityParam = facility ? `facility=${facility}&` : "";

  const summary = useQuery({
    queryKey: ["inventory", "summary", facility],
    queryFn: () => api.get<Summary>(`/inventory/summary/?${facilityParam}`),
    enabled: Boolean(facility),
  });

  const units = useQuery({
    queryKey: ["inventory", "units", facility, search, component, bloodGroup, availableOnly, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (search) query.set("search", search);
      if (component) query.set("component", component);
      if (bloodGroup) query.set("blood_group", bloodGroup);
      if (availableOnly) query.set("available", "true");
      const data = await api.get<{ results: BloodUnit[]; count: number }>(`/inventory/units/?${facilityParam}${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
    enabled: Boolean(facility) && tab === "units",
  });

  const reservations = useQuery({
    queryKey: ["inventory", "reservations", facility],
    queryFn: async () => {
      const data = await api.get<{ results: StockReservation[] }>(`/inventory/reservations/list/?${facilityParam}`);
      return unwrapList(data);
    },
    enabled: Boolean(facility) && tab === "reservations",
  });

  const movements = useQuery({
    queryKey: ["inventory", "movements", facility],
    queryFn: async () => {
      const data = await api.get<{ results: Movement[] }>(`/inventory/movements/?${facilityParam}`);
      return unwrapList(data);
    },
    enabled: Boolean(facility) && tab === "movements",
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["inventory"] });
  };

  const discard = useMutation({
    mutationFn: () => api.post(`/inventory/units/${discardTarget?.id}/discard/`, { reason: discardReason }),
    onSuccess: () => {
      refresh();
      setDiscardTarget(null);
      setDiscardReason("");
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const reservationAction = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "release" | "issue" }) =>
      api.post(`/inventory/reservations/${id}/${action}/`),
    onSuccess: refresh,
  });

  const updateTesting = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch(`/inventory/units/${id}/`, { testing_status: status, reason: "Testing status recorded by facility staff." }),
    onSuccess: refresh,
  });

  return (
    <div>
      <PageHeader
        eyebrow="Facility operations"
        title="Blood inventory"
        description="Units, testing states, reservations and movements. Inventory is scoped to a facility you belong to."
        actions={
          <>
            {facilities.data && facilities.data.length > 1 ? (
              <Select value={facility} onChange={(event) => setFacility(event.target.value)} className="w-56" aria-label="Select facility">
                <option value="">Select facility</option>
                {facilities.data.map((item) => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </Select>
            ) : null}
            <Button disabled={!facility} onClick={() => setAddOpen(true)}>
              <PackagePlus className="h-4 w-4" /> Register unit
            </Button>
          </>
        }
      />

      {!facilities.isLoading && !facilities.data?.length ? (
        <Alert tone="amber" title="No facility membership">
          Inventory is only visible to staff assigned to a facility. Ask a facility manager or administrator to add you.
        </Alert>
      ) : !facility && facilities.data && facilities.data.length > 1 ? (
        <Alert tone="blue" title="Select a facility">
          You belong to more than one facility. Choose one to view its inventory.
        </Alert>
      ) : (
        <>
          {summary.isError ? <QueryError error={summary.error} retry={() => summary.refetch()} /> : null}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Available units"
              value={summary.isLoading ? <Skeleton className="h-8 w-12" /> : summary.data?.available_units ?? "—"}
              hint="Tested, in storage, unreserved"
              icon={<Boxes className="h-5 w-5" />}
              tone="green"
            />
            <StatCard
              label="Reserved"
              value={summary.isLoading ? <Skeleton className="h-8 w-12" /> : summary.data?.reserved_units ?? "—"}
              hint="Held for verified requests"
              icon={<ClipboardList className="h-5 w-5" />}
              tone="violet"
            />
            <StatCard
              label="Pending testing"
              value={summary.isLoading ? <Skeleton className="h-8 w-12" /> : summary.data?.pending_testing ?? "—"}
              hint="Not yet released"
              icon={<AlertTriangle className="h-5 w-5" />}
              tone="amber"
            />
            <StatCard
              label="Expiring in 7 days"
              value={summary.isLoading ? <Skeleton className="h-8 w-12" /> : summary.data?.expiring_in_7_days ?? "—"}
              hint={`${summary.data?.expired_units ?? 0} already expired`}
              icon={<AlertTriangle className="h-5 w-5" />}
              tone="red"
            />
          </div>

          {summary.data?.low_stock_components?.length ? (
            <Alert tone="amber" title="Low stock components" className="my-4">
              <div className="flex flex-wrap gap-2">
                {summary.data.low_stock_components.map((row) => (
                  <Badge key={row.component} tone="amber">
                    {componentLabel(row.component)}: {row.count} (threshold {summary.data?.low_stock_threshold})
                  </Badge>
                ))}
              </div>
            </Alert>
          ) : null}

          <Tabs
            className="my-4"
            value={tab}
            onChange={(value) => setTab(value as "units" | "reservations" | "movements")}
            tabs={[
              { value: "units", label: "Units" },
              { value: "reservations", label: "Reservations" },
              { value: "movements", label: "Movements" },
            ]}
          />

          {tab === "units" ? (
            <>
              <Card className="mb-4">
                <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                    <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search unit or traceability" className="pl-9" aria-label="Search units" />
                  </div>
                  <Select value={component} onChange={(event) => setComponent(event.target.value)} aria-label="Filter component">
                    <option value="">All components</option>
                    {COMPONENTS.map((item) => (
                      <option key={item.value} value={item.value}>{item.label}</option>
                    ))}
                  </Select>
                  <Select value={bloodGroup} onChange={(event) => setBloodGroup(event.target.value)} aria-label="Filter blood group">
                    <option value="">All blood groups</option>
                    {BLOOD_GROUPS.map((group) => (
                      <option key={group} value={group}>{group}</option>
                    ))}
                  </Select>
                  <label className="flex cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm">
                    <input type="checkbox" className="h-4 w-4 rounded border-input" checked={availableOnly} onChange={(event) => setAvailableOnly(event.target.checked)} />
                    Operationally available
                  </label>
                </CardContent>
              </Card>

              {units.isLoading ? (
                <Skeleton className="h-72 w-full" />
              ) : units.isError ? (
                <QueryError error={units.error} retry={() => units.refetch()} />
              ) : units.data?.items.length ? (
                <Card>
                  <CardContent className="p-0">
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[1000px] text-sm">
                        <thead>
                          <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                            <th className="px-4 py-3 font-medium">Unit</th>
                            <th className="px-3 py-3 font-medium">Component</th>
                            <th className="px-3 py-3 font-medium">Group</th>
                            <th className="px-3 py-3 font-medium">Expiry</th>
                            <th className="px-3 py-3 font-medium">Testing</th>
                            <th className="px-3 py-3 font-medium">Storage</th>
                            <th className="px-3 py-3 font-medium">Reservation</th>
                            <th className="px-4 py-3 font-medium">Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {units.data.items.map((unit) => (
                            <tr key={unit.id} className="border-b last:border-0">
                              <td className="px-4 py-3">
                                <p className="font-mono text-xs font-semibold">{unit.unit_code}</p>
                                <p className="text-[11px] text-muted-foreground">{unit.current_location || "Location not set"}</p>
                              </td>
                              <td className="px-3 py-3">{componentLabel(unit.component)}</td>
                              <td className="px-3 py-3"><Badge tone="red">{unit.blood_group}</Badge></td>
                              <td className="px-3 py-3">
                                <p className={unit.is_expired ? "font-semibold text-red-600" : ""}>{formatDate(unit.expiry_date)}</p>
                                <p className="text-[11px] text-muted-foreground">
                                  {unit.is_expired ? "Expired" : `${unit.days_to_expiry} day(s) left`}
                                </p>
                              </td>
                              <td className="px-3 py-3">
                                <Select
                                  value={unit.testing_status}
                                  className="h-8 w-32 text-xs"
                                  onChange={(event) => updateTesting.mutate({ id: unit.id, status: event.target.value })}
                                  aria-label={`Testing status for ${unit.unit_code}`}
                                >
                                  <option value="pending">Pending</option>
                                  <option value="passed">Passed</option>
                                  <option value="failed">Failed</option>
                                </Select>
                              </td>
                              <td className="px-3 py-3 text-xs">
                                <p>{titleCase(unit.storage_status)}</p>
                                <p className="text-[11px] text-muted-foreground">{titleCase(unit.processing_status)}</p>
                              </td>
                              <td className="px-3 py-3 text-xs">
                                <Badge tone={unit.reservation_status === "available" ? "green" : "violet"}>{titleCase(unit.reservation_status)}</Badge>
                              </td>
                              <td className="px-4 py-3">
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  className="text-red-600"
                                  onClick={() => {
                                    setError("");
                                    setDiscardTarget(unit);
                                  }}
                                >
                                  <Trash2 className="h-3.5 w-3.5" /> Discard
                                </Button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </CardContent>
                </Card>
              ) : (
                <EmptyPanel icon={<Boxes className="h-5 w-5" />} title="No units match" description="Register a collected unit or adjust filters." />
              )}
              {units.data ? <Pagination page={page} pageSize={PAGE_SIZE} count={units.data.count} onPageChange={setPage} /> : null}
            </>
          ) : null}

          {tab === "reservations" ? (
            reservations.isLoading ? (
              <Skeleton className="h-64 w-full" />
            ) : reservations.isError ? (
              <QueryError error={reservations.error} retry={() => reservations.refetch()} />
            ) : reservations.data?.length ? (
              <Card>
                <CardContent className="p-0">
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[820px] text-sm">
                      <thead>
                        <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                          <th className="px-4 py-3 font-medium">Request</th>
                          <th className="px-3 py-3 font-medium">Unit</th>
                          <th className="px-3 py-3 font-medium">Status</th>
                          <th className="px-3 py-3 font-medium">Expires</th>
                          <th className="px-4 py-3 font-medium">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {reservations.data.map((reservation) => (
                          <tr key={reservation.id} className="border-b last:border-0">
                            <td className="px-4 py-3 font-semibold">{reservation.request_code}</td>
                            <td className="px-3 py-3">
                              <p className="font-mono text-xs">{reservation.unit.unit_code}</p>
                              <p className="text-[11px] text-muted-foreground">{reservation.unit.blood_group} · {componentLabel(reservation.unit.component)}</p>
                            </td>
                            <td className="px-3 py-3"><Badge tone={reservation.status === "active" || reservation.status === "reserved" ? "violet" : reservation.status === "issued" ? "green" : "slate"}>{titleCase(reservation.status)}</Badge></td>
                            <td className="px-3 py-3 text-xs text-muted-foreground">{formatDateTime(reservation.expires_at)}</td>
                            <td className="px-4 py-3">
                              {reservation.status === "active" || reservation.status === "reserved" ? (
                                <div className="flex gap-2">
                                  <Button size="sm" variant="success" loading={reservationAction.isPending} onClick={() => reservationAction.mutate({ id: reservation.id, action: "issue" })}>Issue</Button>
                                  <Button size="sm" variant="outline" loading={reservationAction.isPending} onClick={() => reservationAction.mutate({ id: reservation.id, action: "release" })}>Release</Button>
                                </div>
                              ) : (
                                <span className="text-xs text-muted-foreground">No action</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <EmptyPanel icon={<ClipboardList className="h-5 w-5" />} title="No reservations" description="Reservations are created from verified requests against available units." />
            )
          ) : null}

          {tab === "movements" ? (
            movements.isLoading ? (
              <Skeleton className="h-64 w-full" />
            ) : movements.isError ? (
              <QueryError error={movements.error} retry={() => movements.refetch()} />
            ) : movements.data?.length ? (
              <Card>
                <CardContent className="divide-y p-0">
                  {movements.data.map((movement) => (
                    <div key={movement.id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
                      <span className="font-mono text-xs font-semibold">{movement.unit_code}</span>
                      <Badge tone="slate">{titleCase(movement.movement_type)}</Badge>
                      <span className="text-xs text-muted-foreground">
                        {titleCase(movement.from_status) || "—"} → {titleCase(movement.to_status) || "—"}
                      </span>
                      <span className="text-xs text-muted-foreground">by {movement.actor_name}</span>
                      <span className="ml-auto text-xs text-muted-foreground">{formatDateTime(movement.created_at)}</span>
                      {movement.reason ? <p className="w-full text-xs text-muted-foreground">{movement.reason}</p> : null}
                    </div>
                  ))}
                </CardContent>
              </Card>
            ) : (
              <EmptyPanel icon={<ClipboardList className="h-5 w-5" />} title="No movements recorded" description="Every status change is written to the inventory ledger." />
            )
          ) : null}
        </>
      )}

      <AddUnitDialog open={addOpen} onOpenChange={setAddOpen} facility={facility} onCreated={refresh} />

      <Dialog
        open={Boolean(discardTarget)}
        onOpenChange={(open) => {
          if (!open) setDiscardTarget(null);
        }}
        title="Discard blood unit"
        description="Discarding is permanent and audited. Provide the operational reason."
        footer={
          <>
            <Button variant="outline" onClick={() => setDiscardTarget(null)}>Cancel</Button>
            <Button variant="destructive" loading={discard.isPending} disabled={discardReason.trim().length < 3} onClick={() => discard.mutate()}>
              Discard unit
            </Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <Field label="Reason" htmlFor="discard_reason" className="mt-3" hint="At least 3 characters.">
          <Input id="discard_reason" value={discardReason} onChange={(event) => setDiscardReason(event.target.value)} placeholder="Expired, broken seal, temperature excursion…" />
        </Field>
      </Dialog>
    </div>
  );
}

function AddUnitDialog({
  open,
  onOpenChange,
  facility,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  facility: string;
  onCreated: () => void;
}) {
  const { toast } = useToast();
  const [form, setForm] = useState({
    component: "rbc",
    blood_group: "O+",
    collection_date: todayISO(),
    processing_status: "collected",
    testing_status: "pending",
    current_location: "",
    traceability_reference: "",
    notes: "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const create = useMutation({
    mutationFn: () => api.post<BloodUnit>("/inventory/units/", { ...form, facility }),
    onSuccess: () => {
      onCreated();
      onOpenChange(false);
      toast({ title: "Unit registered", description: "The unit is quarantined until testing is recorded.", variant: "success" });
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
      title="Register a collected unit"
      description="Record only units actually collected at this facility. Unit codes and expiry dates are generated by the server."
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button loading={create.isPending} disabled={!facility} onClick={() => create.mutate()}>Register unit</Button>
        </>
      }
    >
      {error ? <Alert tone="red">{error}</Alert> : null}
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        <Field label="Component" htmlFor="unit_component">
          <Select id="unit_component" value={form.component} onChange={(event) => setForm((current) => ({ ...current, component: event.target.value }))}>
            {COMPONENTS.map((item) => (
              <option key={item.value} value={item.value}>{item.label}</option>
            ))}
          </Select>
        </Field>
        <Field label="Blood group" htmlFor="unit_group">
          <Select id="unit_group" value={form.blood_group} onChange={(event) => setForm((current) => ({ ...current, blood_group: event.target.value }))}>
            {BLOOD_GROUPS.map((group) => (
              <option key={group} value={group}>{group}</option>
            ))}
          </Select>
        </Field>
        <Field label="Collection date" htmlFor="unit_date" error={errors.collection_date}>
          <Input id="unit_date" type="date" max={todayISO()} value={form.collection_date} onChange={(event) => setForm((current) => ({ ...current, collection_date: event.target.value }))} />
        </Field>
        <Field label="Processing status" htmlFor="unit_processing">
          <Select id="unit_processing" value={form.processing_status} onChange={(event) => setForm((current) => ({ ...current, processing_status: event.target.value }))}>
            <option value="collected">Collected</option>
            <option value="separated">Separated / processed</option>
            <option value="quarantined">Quarantined</option>
          </Select>
        </Field>
        <Field label="Testing status" htmlFor="unit_testing" hint="Only record results the laboratory actually reported.">
          <Select id="unit_testing" value={form.testing_status} onChange={(event) => setForm((current) => ({ ...current, testing_status: event.target.value }))}>
            <option value="pending">Pending</option>
            <option value="passed">Passed</option>
            <option value="failed">Failed</option>
          </Select>
        </Field>
        <Field label="Storage location" htmlFor="unit_location">
          <Input id="unit_location" value={form.current_location} onChange={(event) => setForm((current) => ({ ...current, current_location: event.target.value }))} placeholder="Cold room A, shelf 2" />
        </Field>
        <Field label="Traceability reference" htmlFor="unit_trace" error={errors.traceability_reference}>
          <Input id="unit_trace" value={form.traceability_reference} onChange={(event) => setForm((current) => ({ ...current, traceability_reference: event.target.value }))} />
        </Field>
        <Field label="Notes" htmlFor="unit_notes">
          <Input id="unit_notes" value={form.notes} onChange={(event) => setForm((current) => ({ ...current, notes: event.target.value }))} />
        </Field>
      </div>
    </Dialog>
  );
}
