"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, MapPin, Search, Tent, Ticket, UsersRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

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
  Select,
  Skeleton,
  Tabs,
  Textarea,
} from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { useDebounce, useMyFacilities } from "@/lib/hooks";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { Camp } from "@/lib/types";
import { formatDateTime, titleCase, unwrapList } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

interface Registration {
  id: string;
  camp: string;
  donor_name: string;
  donor_blood_group: string;
  status: string;
  certificate_code: string;
  created_at: string;
  camp_name: string;
  camp_starts_at: string;
  camp_city: string;
}

export default function CampsPage() {
  const user = useCurrentUser();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const staff = hasRole(user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");
  const [tab, setTab] = useState<"discover" | "mine">("discover");
  const [search, setSearch] = useState("");
  const [city, setCity] = useState("");
  const [hostOpen, setHostOpen] = useState(false);
  const debouncedSearch = useDebounce(search, 350);
  const debouncedCity = useDebounce(city, 350);

  const camps = useQuery({
    queryKey: ["camps", "list", debouncedSearch, debouncedCity],
    queryFn: async () => {
      const query = new URLSearchParams({ page_size: "60" });
      if (debouncedSearch) query.set("search", debouncedSearch);
      if (debouncedCity) query.set("city", debouncedCity);
      const data = await api.get<{ results: Camp[] }>(`/camps/?${query}`);
      return unwrapList(data);
    },
  });

  const registrations = useQuery({
    queryKey: ["camps", "registrations"],
    queryFn: () => api.get<Registration[]>("/camps/my-registrations/"),
    enabled: tab === "mine",
  });

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["camps"] });
  }

  const register = useMutation({
    mutationFn: (campId: string) => api.post<{ message: string }>(`/camps/${campId}/register/`),
    onSuccess: (data) => {
      refresh();
      toast({ title: "Registered", description: data.message, variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not register", description: (caught as ApiError).message, variant: "error" }),
  });

  const unregister = useMutation({
    mutationFn: (campId: string) => api.delete(`/camps/${campId}/register/`),
    onSuccess: () => {
      refresh();
      toast({ title: "Registration cancelled", description: "Your camp registration was cancelled.", variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not cancel", description: (caught as ApiError).message, variant: "error" }),
  });

  return (
    <div>
      <PageHeader
        eyebrow="Community donation"
        title="Donation camps"
        description="Published camps from verified organisers. Registration is free and does not confirm eligibility."
        actions={
          staff ? (
            <Button onClick={() => setHostOpen(true)}>
              <Tent className="h-4 w-4" /> Host a camp
            </Button>
          ) : null
        }
      />

      <Tabs
        className="mb-4"
        value={tab}
        onChange={(value) => setTab(value as "discover" | "mine")}
        tabs={[
          { value: "discover", label: "Discover camps" },
          { value: "mine", label: "My registrations" },
        ]}
      />

      {tab === "discover" ? (
        <>
          <Card className="mb-4">
            <CardContent className="grid gap-3 p-4 sm:grid-cols-2">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search camp or organiser" className="pl-9" aria-label="Search camps" />
              </div>
              <Input value={city} onChange={(event) => setCity(event.target.value)} placeholder="Filter by city" aria-label="Filter by city" />
            </CardContent>
          </Card>

          {camps.isLoading ? (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {Array.from({ length: 6 }).map((_, index) => (
                <Skeleton key={index} className="h-64 w-full" />
              ))}
            </div>
          ) : camps.isError ? (
            <QueryError error={camps.error} retry={() => camps.refetch()} />
          ) : camps.data?.length ? (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {camps.data.map((camp) => {
                const registered = camp.my_registration && camp.my_registration.status !== "cancelled";
                const full = camp.remaining_capacity <= 0;
                return (
                  <Card key={camp.id} className="flex flex-col">
                    <CardContent className="flex flex-1 flex-col gap-3 p-5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold leading-tight">{camp.name}</p>
                          <p className="text-xs text-muted-foreground">{camp.organizer_name}</p>
                        </div>
                        <Badge tone={full ? "red" : "green"}>{full ? "Full" : `${camp.remaining_capacity} left`}</Badge>
                      </div>

                      <div className="space-y-1 text-xs text-muted-foreground">
                        <p className="flex items-start gap-1.5"><CalendarDays className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {formatDateTime(camp.starts_at)}</p>
                        <p className="flex items-start gap-1.5"><MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {camp.address_line}, {camp.city}, {camp.state}</p>
                        <p className="flex items-center gap-1.5"><UsersRound className="h-3.5 w-3.5" /> {camp.registered_count} / {camp.capacity} registered</p>
                      </div>

                      {camp.description ? <p className="line-clamp-2 text-xs text-muted-foreground">{camp.description}</p> : null}

                      {registered ? (
                        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2 text-xs text-emerald-800 dark:border-emerald-900/40 dark:bg-emerald-950/30 dark:text-emerald-200">
                          You are registered. Bring a photo ID.
                          {camp.my_registration?.certificate_code ? (
                            <span className="mt-1 block font-mono text-[11px]">Certificate: {camp.my_registration.certificate_code}</span>
                          ) : null}
                        </div>
                      ) : null}

                      <div className="mt-auto flex gap-2 pt-2">
                        {registered ? (
                          <Button variant="outline" size="sm" className="flex-1" loading={unregister.isPending} onClick={() => unregister.mutate(camp.id)}>
                            Cancel registration
                          </Button>
                        ) : (
                          <Button size="sm" className="flex-1" disabled={full || register.isPending} onClick={() => register.mutate(camp.id)}>
                            <Ticket className="h-4 w-4" /> {full ? "Camp full" : "Register"}
                          </Button>
                        )}
                        <Link href={`/camps/${camp.id}`}>
                          <Button variant="ghost" size="sm">Details</Button>
                        </Link>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          ) : (
            <EmptyPanel
              icon={<Tent className="h-5 w-5" />}
              title="No published camps found"
              description="Upcoming verified camps will appear here. Try clearing filters or check back later."
            />
          )}
        </>
      ) : (
        <Card>
          <CardContent className="p-0">
            {registrations.isLoading ? (
              <Skeleton className="m-4 h-40" />
            ) : registrations.isError ? (
              <div className="p-4"><QueryError error={registrations.error} retry={() => registrations.refetch()} /></div>
            ) : registrations.data?.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-sm">
                  <thead>
                    <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-medium">Camp</th>
                      <th className="px-4 py-3 font-medium">Date</th>
                      <th className="px-4 py-3 font-medium">City</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Certificate</th>
                    </tr>
                  </thead>
                  <tbody>
                    {registrations.data.map((registration) => (
                      <tr key={registration.id} className="border-b last:border-0">
                        <td className="px-4 py-3 font-medium">{registration.camp_name}</td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">{formatDateTime(registration.camp_starts_at)}</td>
                        <td className="px-4 py-3">{registration.camp_city}</td>
                        <td className="px-4 py-3"><Badge tone={registration.status === "attended" ? "green" : registration.status === "cancelled" ? "red" : "blue"}>{titleCase(registration.status)}</Badge></td>
                        <td className="px-4 py-3 font-mono text-xs">{registration.certificate_code || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-4">
                <EmptyPanel
                  icon={<Ticket className="h-5 w-5" />}
                  title="No camp registrations"
                  description="Register for a published camp to see it here."
                  action={<Button onClick={() => setTab("discover")}>Discover camps</Button>}
                />
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <HostCampDialog open={hostOpen} onOpenChange={setHostOpen} onCreated={refresh} />
    </div>
  );
}

function HostCampDialog({
  open,
  onOpenChange,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated: () => void;
}) {
  const { toast } = useToast();
  const facilities = useMyFacilities();
  const [form, setForm] = useState({
    organizer: "",
    name: "",
    description: "",
    address_line: "",
    city: "",
    state: "",
    pincode: "",
    latitude: "",
    longitude: "",
    starts_at: "",
    ends_at: "",
    capacity: "30",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const create = useMutation({
    mutationFn: async () => {
      const camp = await api.post<Camp>("/camps/create/", {
        ...form,
        capacity: Number(form.capacity),
        latitude: form.latitude || "0",
        longitude: form.longitude || "0",
        starts_at: new Date(form.starts_at).toISOString(),
        ends_at: new Date(form.ends_at).toISOString(),
      });
      return api.post<Camp>(`/camps/${camp.id}/submit/`);
    },
    onSuccess: () => {
      onCreated();
      onOpenChange(false);
      toast({
        title: "Camp submitted",
        description: "A regional administrator must verify and publish it before donors can register.",
        variant: "success",
      });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Host a donation camp"
      description="Camps are created as drafts, submitted for verification, then published by an administrator."
      size="xl"
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button loading={create.isPending} onClick={() => create.mutate()}>Create &amp; submit</Button>
        </>
      }
    >
      {error ? <Alert tone="red">{error}</Alert> : null}
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        <Field label="Organising facility" htmlFor="organizer" error={errors.organizer} className="sm:col-span-2">
          <Select id="organizer" value={form.organizer} onChange={(event) => update("organizer", event.target.value)}>
            <option value="">Select your verified facility</option>
            {facilities.data?.map((facility) => (
              <option key={facility.id} value={facility.id}>{facility.name}</option>
            ))}
          </Select>
        </Field>
        <Field label="Camp name" htmlFor="camp_name" error={errors.name} className="sm:col-span-2">
          <Input id="camp_name" value={form.name} onChange={(event) => update("name", event.target.value)} placeholder="e.g. Adyar Community Blood Drive" />
        </Field>
        <Field label="Description" htmlFor="camp_description" error={errors.description} className="sm:col-span-2">
          <Textarea id="camp_description" value={form.description} onChange={(event) => update("description", event.target.value)} />
        </Field>
        <Field label="Address" htmlFor="camp_address" error={errors.address_line} className="sm:col-span-2">
          <Input id="camp_address" value={form.address_line} onChange={(event) => update("address_line", event.target.value)} />
        </Field>
        <Field label="City" htmlFor="camp_city" error={errors.city}><Input id="camp_city" value={form.city} onChange={(event) => update("city", event.target.value)} /></Field>
        <Field label="State" htmlFor="camp_state" error={errors.state}><Input id="camp_state" value={form.state} onChange={(event) => update("state", event.target.value)} /></Field>
        <Field label="Pincode" htmlFor="camp_pin" error={errors.pincode}><Input id="camp_pin" inputMode="numeric" maxLength={6} value={form.pincode} onChange={(event) => update("pincode", event.target.value)} /></Field>
        <Field label="Capacity" htmlFor="camp_capacity" error={errors.capacity}><Input id="camp_capacity" type="number" min={5} value={form.capacity} onChange={(event) => update("capacity", event.target.value)} /></Field>
        <Field label="Latitude" htmlFor="camp_lat" error={errors.latitude}><Input id="camp_lat" value={form.latitude} onChange={(event) => update("latitude", event.target.value)} placeholder="13.0067" /></Field>
        <Field label="Longitude" htmlFor="camp_lng" error={errors.longitude}><Input id="camp_lng" value={form.longitude} onChange={(event) => update("longitude", event.target.value)} placeholder="80.2570" /></Field>
        <Field label="Starts at" htmlFor="camp_start" error={errors.starts_at}><Input id="camp_start" type="datetime-local" value={form.starts_at} onChange={(event) => update("starts_at", event.target.value)} /></Field>
        <Field label="Ends at" htmlFor="camp_end" error={errors.ends_at}><Input id="camp_end" type="datetime-local" value={form.ends_at} onChange={(event) => update("ends_at", event.target.value)} /></Field>
      </div>
    </Dialog>
  );
}
