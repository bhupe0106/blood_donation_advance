"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, CalendarPlus, CheckCircle2, Clock, MapPin, XCircle } from "lucide-react";
import { useMemo, useState } from "react";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { StatusBadge } from "@/components/domain/status";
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
} from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { usePublicFacilities } from "@/lib/hooks";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { Appointment, Slot } from "@/lib/types";
import { addDaysISO, COMPONENTS, formatDateTime, todayISO, unwrapList } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

const OPEN_STATUSES = ["scheduled", "confirmed", "checked_in"];

export default function AppointmentsPage() {
  const user = useCurrentUser();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const staff = hasRole(user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");

  const [tab, setTab] = useState<"upcoming" | "past">("upcoming");
  const [booking, setBooking] = useState(false);
  const [cancelTarget, setCancelTarget] = useState<Appointment | null>(null);
  const [completeTarget, setCompleteTarget] = useState<Appointment | null>(null);
  const [reason, setReason] = useState("");
  const [outcome, setOutcome] = useState("donated");
  const [component, setComponent] = useState("whole_blood");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  const appointments = useQuery({
    queryKey: ["appointments", tab],
    queryFn: async () => {
      const query = tab === "upcoming" ? "?upcoming=true&page_size=100" : "?page_size=100";
      const data = await api.get<{ results: Appointment[] }>(`/appointments/${query}`);
      return unwrapList(data);
    },
  });

  const visible = useMemo(() => {
    const items = appointments.data ?? [];
    if (tab === "upcoming") return items;
    return items.filter((item) => !OPEN_STATUSES.includes(item.status));
  }, [appointments.data, tab]);

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["appointments"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  }

  const cancel = useMutation({
    mutationFn: () => api.post(`/appointments/${cancelTarget?.id}/cancel/`, { reason }),
    onSuccess: () => {
      refresh();
      setCancelTarget(null);
      setReason("");
      toast({ title: "Appointment cancelled", description: "The donor and facility timeline were updated.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const checkIn = useMutation({
    mutationFn: (id: string) => api.post(`/appointments/${id}/check-in/`),
    onSuccess: () => {
      refresh();
      toast({ title: "Checked in", description: "The donor is marked as arrived.", variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not check in", description: (caught as ApiError).message, variant: "error" }),
  });

  const complete = useMutation({
    mutationFn: () =>
      api.post<{ appointment: Appointment; donation?: { id: string } }>(`/appointments/${completeTarget?.id}/complete/`, {
        outcome,
        component,
        notes: note,
      }),
    onSuccess: (data) => {
      refresh();
      queryClient.invalidateQueries({ queryKey: ["donor"] });
      setCompleteTarget(null);
      setNote("");
      toast({
        title: "Appointment completed",
        description: data.donation ? "A facility donation record was created." : "The outcome was recorded.",
        variant: "success",
      });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div>
      <PageHeader
        eyebrow="Donation coordination"
        title="Appointments"
        description="Book and manage donation slots at verified facilities. Completion is recorded by facility staff only."
        actions={
          <Button onClick={() => setBooking(true)}>
            <CalendarPlus className="h-4 w-4" /> Book appointment
          </Button>
        }
      />

      <Tabs
        className="mb-4"
        value={tab}
        onChange={(value) => setTab(value as "upcoming" | "past")}
        tabs={[
          { value: "upcoming", label: "Upcoming" },
          { value: "past", label: "History" },
        ]}
      />

      {appointments.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-40 w-full" />
          ))}
        </div>
      ) : appointments.isError ? (
        <QueryError error={appointments.error} retry={() => appointments.refetch()} />
      ) : visible.length ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visible.map((appointment) => {
            const open = OPEN_STATUSES.includes(appointment.status);
            return (
              <Card key={appointment.id}>
                <CardContent className="space-y-3 p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">{appointment.facility?.name}</p>
                      <p className="flex items-center gap-1 text-xs text-muted-foreground">
                        <MapPin className="h-3 w-3" /> {appointment.facility?.city}, {appointment.facility?.state}
                      </p>
                    </div>
                    <StatusBadge status={appointment.status} />
                  </div>

                  <div className="flex items-center gap-2 rounded-xl border bg-muted/20 p-3 text-sm">
                    <CalendarDays className="h-5 w-5 text-[#DC2626]" />
                    <div>
                      <p className="font-medium">{formatDateTime(appointment.scheduled_at)}</p>
                      <p className="flex items-center gap-1 text-xs text-muted-foreground">
                        <Clock className="h-3 w-3" /> {appointment.duration_minutes} min · {appointment.timezone_name}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone="red">{appointment.donor_blood_group || "Unknown group"}</Badge>
                    {staff ? <Badge tone="slate">Donor: {appointment.donor_name}</Badge> : null}
                    {appointment.request_code ? <Badge tone="blue">Request {appointment.request_code}</Badge> : null}
                  </div>

                  {appointment.cancellation_reason ? (
                    <p className="rounded-lg bg-red-50 p-2 text-xs text-red-700 dark:bg-red-950/30 dark:text-red-300">
                      {appointment.cancellation_reason}
                    </p>
                  ) : null}

                  {open ? (
                    <div className="flex flex-wrap gap-2 border-t pt-3">
                      {staff && ["scheduled", "confirmed"].includes(appointment.status) ? (
                        <Button size="sm" variant="outline" loading={checkIn.isPending} onClick={() => checkIn.mutate(appointment.id)}>
                          <CheckCircle2 className="h-4 w-4" /> Check in
                        </Button>
                      ) : null}
                      {staff && ["scheduled", "confirmed", "checked_in"].includes(appointment.status) ? (
                        <Button size="sm" variant="success" onClick={() => setCompleteTarget(appointment)}>
                          Complete
                        </Button>
                      ) : null}
                      <Button size="sm" variant="ghost" onClick={() => setCancelTarget(appointment)}>
                        <XCircle className="h-4 w-4" /> Cancel
                      </Button>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <EmptyPanel
          icon={<CalendarDays className="h-5 w-5" />}
          title={tab === "upcoming" ? "No upcoming appointments" : "No past appointments"}
          description={tab === "upcoming" ? "Book a slot at a verified facility near you." : "Completed and cancelled appointments will appear here."}
          action={tab === "upcoming" ? <Button onClick={() => setBooking(true)}>Book appointment</Button> : undefined}
        />
      )}

      <BookDialog open={booking} onOpenChange={setBooking} onBooked={refresh} />

      <Dialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => {
          if (!open) setCancelTarget(null);
        }}
        title="Cancel appointment"
        description="Cancellations are recorded and the facility is notified. Please cancel early so the slot can be reused."
        footer={
          <>
            <Button variant="outline" onClick={() => setCancelTarget(null)}>
              Keep appointment
            </Button>
            <Button variant="destructive" loading={cancel.isPending} onClick={() => cancel.mutate()}>
              Cancel appointment
            </Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <Field label="Reason (optional)" htmlFor="cancel_reason" className="mt-3">
          <Input id="cancel_reason" value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Unwell, travel, scheduling conflict…" />
        </Field>
      </Dialog>

      <Dialog
        open={Boolean(completeTarget)}
        onOpenChange={(open) => {
          if (!open) setCompleteTarget(null);
        }}
        title="Record appointment outcome"
        description="Only record what the facility actually observed. A 'donated' outcome creates a donation record."
        footer={
          <>
            <Button variant="outline" onClick={() => setCompleteTarget(null)}>
              Close
            </Button>
            <Button variant="success" loading={complete.isPending} onClick={() => complete.mutate()}>
              Save outcome
            </Button>
          </>
        }
      >
        {error ? <Alert tone="red">{error}</Alert> : null}
        <div className="mt-3 space-y-4">
          <Field label="Outcome" htmlFor="outcome">
            <Select id="outcome" value={outcome} onChange={(event) => setOutcome(event.target.value)}>
              <option value="donated">Donated</option>
              <option value="deferred">Deferred by clinician</option>
              <option value="not_eligible">Not eligible</option>
            </Select>
          </Field>
          {outcome === "donated" ? (
            <Field label="Component collected" htmlFor="component">
              <Select id="component" value={component} onChange={(event) => setComponent(event.target.value)}>
                {COMPONENTS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </Select>
            </Field>
          ) : null}
          <Field label="Private facility note" htmlFor="complete_note" hint="Only visible to authorised facility staff. Do not paste test results you cannot verify.">
            <Input id="complete_note" value={note} onChange={(event) => setNote(event.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}

function BookDialog({
  open,
  onOpenChange,
  onBooked,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onBooked: () => void;
}) {
  const { toast } = useToast();
  const facilities = usePublicFacilities();
  const [facility, setFacility] = useState("");
  const [day, setDay] = useState(addDaysISO(1));
  const [slot, setSlot] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  const slots = useQuery({
    queryKey: ["appointments", "slots", facility, day],
    queryFn: () => api.get<{ date: string; slots: Slot[] }>(`/appointments/slots/?facility=${facility}&date=${day}`),
    enabled: open && Boolean(facility) && Boolean(day),
  });

  const book = useMutation({
    mutationFn: () =>
      api.post<Appointment>("/appointments/", {
        facility,
        scheduled_at: slot,
        notes: note,
      }),
    onSuccess: () => {
      onBooked();
      onOpenChange(false);
      setSlot("");
      setNote("");
      toast({ title: "Appointment booked", description: "A reminder will be scheduled automatically.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Book a donation appointment"
      description="Choose a verified facility and an available slot. Booking requires a donor profile."
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button disabled={!facility || !slot} loading={book.isPending} onClick={() => book.mutate()}>
            Confirm booking
          </Button>
        </>
      }
    >
      {error ? <Alert tone="red">{error}</Alert> : null}
      <div className="mt-3 space-y-4">
        <Field label="Facility" htmlFor="book_facility">
          <Select
            id="book_facility"
            value={facility}
            onChange={(event) => {
              setFacility(event.target.value);
              setSlot("");
            }}
          >
            <option value="">Select a verified facility</option>
            {facilities.data?.items.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} · {item.city}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Date" htmlFor="book_day" hint="Slots are shown for the next 90 days.">
          <Input
            id="book_day"
            type="date"
            min={todayISO()}
            max={addDaysISO(90)}
            value={day}
            onChange={(event) => {
              setDay(event.target.value);
              setSlot("");
            }}
          />
        </Field>

        <div>
          <p className="mb-2 text-sm font-medium">Available slots</p>
          {!facility ? (
            <p className="rounded-xl border border-dashed p-4 text-sm text-muted-foreground">Select a facility to load slots.</p>
          ) : slots.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : slots.isError ? (
            <p className="text-sm text-red-600">{(slots.error as ApiError)?.message ?? "Could not load slots."}</p>
          ) : slots.data?.slots.filter((item) => item.available).length ? (
            <div className="grid max-h-64 grid-cols-2 gap-2 overflow-y-auto pr-1 sm:grid-cols-3">
              {slots.data.slots
                .filter((item) => item.available)
                .map((item) => {
                  const start = item.scheduled_at ?? item.start ?? "";
                  const selected = slot === start;
                  return (
                    <button
                      key={start}
                      type="button"
                      onClick={() => setSlot(start)}
                      className={`rounded-xl border px-3 py-2 text-sm transition ${
                        selected ? "border-[#DC2626] bg-[#DC2626]/10 font-semibold text-[#B91C1C]" : "hover:bg-muted"
                      }`}
                    >
                      {start ? new Date(start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}
                      <span className="ml-1 text-[10px] text-muted-foreground">{item.remaining ?? 0} left</span>
                    </button>
                  );
                })}
            </div>
          ) : (
            <p className="rounded-xl border border-dashed p-4 text-sm text-muted-foreground">
              No open slots on this date. Try another day or facility.
            </p>
          )}
        </div>

        <Field label="Note for the facility (optional)" htmlFor="book_note">
          <Input id="book_note" value={note} onChange={(event) => setNote(event.target.value)} placeholder="Accessibility needs, preferred time…" />
        </Field>

        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
          A booking is not an eligibility decision. The facility screens every donor before collection and may defer you
          for clinical reasons.
        </div>
      </div>
    </Dialog>
  );
}
