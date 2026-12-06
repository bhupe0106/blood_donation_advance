"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, Clock, MapPin, Ticket, UsersRound } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { FacilityMap } from "@/components/facility-map";
import { QueryError } from "@/components/feedback";
import { Dialog } from "@/components/ui/dialog";
import { useState } from "react";
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, DataRow, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import type { Camp } from "@/lib/types";
import { formatDateTime, titleCase } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

export default function CampDetailPage() {
  const params = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [confirmCancel, setConfirmCancel] = useState(false);

  const camp = useQuery({
    queryKey: ["camps", "detail", params.id],
    queryFn: () => api.get<Camp>(`/camps/${params.id}/`),
  });

  const register = useMutation({
    mutationFn: () => api.post<{ message: string }>(`/camps/${params.id}/register/`),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["camps"] });
      toast({ title: "Registered", description: data.message, variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not register", description: (caught as ApiError).message, variant: "error" }),
  });

  const cancel = useMutation({
    mutationFn: () => api.delete(`/camps/${params.id}/register/`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["camps"] });
      setConfirmCancel(false);
      toast({ title: "Registration cancelled", description: "You can register again while space remains.", variant: "success" });
    },
    onError: (caught) => toast({ title: "Could not cancel", description: (caught as ApiError).message, variant: "error" }),
  });

  if (camp.isLoading) return <Skeleton className="h-96 w-full" />;
  if (camp.isError || !camp.data) {
    return (
      <div className="space-y-4">
        <Link href="/camps" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to camps
        </Link>
        <QueryError error={camp.error} retry={() => camp.refetch()} />
      </div>
    );
  }

  const item = camp.data;
  const registered = item.my_registration && item.my_registration.status !== "cancelled";
  const full = item.remaining_capacity <= 0;

  return (
    <div className="space-y-4">
      <Link href="/camps" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to camps
      </Link>

      <PageHeader
        eyebrow={titleCase(item.status)}
        title={item.name}
        description={`Organised by ${item.organizer_name}`}
        actions={
          <>
            <Badge tone={full ? "red" : "green"}>{full ? "Camp full" : `${item.remaining_capacity} places left`}</Badge>
            {registered ? (
              <Button variant="outline" onClick={() => setConfirmCancel(true)}>Cancel registration</Button>
            ) : (
              <Button disabled={full} loading={register.isPending} onClick={() => register.mutate()}>
                <Ticket className="h-4 w-4" /> {full ? "Camp full" : "Register"}
              </Button>
            )}
          </>
        }
      />

      {registered ? (
        <Alert tone="green" title="You are registered">
          Bring a photo ID and arrive hydrated. A clinician will screen you before donation.
          {item.my_registration?.certificate_code ? (
            <span className="mt-1 block font-mono text-xs">Certificate: {item.my_registration.certificate_code}</span>
          ) : null}
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="space-y-4">
          <FacilityMap
            points={[{ id: item.id, name: item.name, city: item.city, latitude: item.latitude, longitude: item.longitude }]}
            height={320}
          />
          {item.description ? (
            <Card>
              <CardHeader><CardTitle>About this camp</CardTitle></CardHeader>
              <CardContent>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-muted-foreground">{item.description}</p>
              </CardContent>
            </Card>
          ) : null}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="text-sm">Camp details</CardTitle></CardHeader>
            <CardContent className="divide-y">
              <DataRow label="Organiser">{item.organizer_name}</DataRow>
              <DataRow label="Starts">{formatDateTime(item.starts_at)}</DataRow>
              <DataRow label="Ends">{formatDateTime(item.ends_at)}</DataRow>
              <DataRow label="Venue">
                {item.address_line}, {item.city}, {item.state} {item.pincode}
              </DataRow>
              <DataRow label="Capacity">{item.capacity}</DataRow>
              <DataRow label="Registered">{item.registered_count}</DataRow>
              <DataRow label="Status">{titleCase(item.status)}</DataRow>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-2 p-5 text-xs text-muted-foreground">
              <p className="flex items-center gap-2 text-sm font-semibold text-foreground"><CalendarDays className="h-4 w-4 text-[#DC2626]" /> Before you go</p>
              <p className="flex items-start gap-2"><Clock className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Eat a normal meal and drink water before donating.</p>
              <p className="flex items-start gap-2"><MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Arrive within the camp window; late arrivals may not be accommodated.</p>
              <p className="flex items-start gap-2"><UsersRound className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Registration does not guarantee eligibility. The camp clinician decides.</p>
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog
        open={confirmCancel}
        onOpenChange={setConfirmCancel}
        title="Cancel camp registration"
        description="This frees your place for another donor. You can register again while capacity remains."
        footer={
          <>
            <Button variant="outline" onClick={() => setConfirmCancel(false)}>Keep registration</Button>
            <Button variant="destructive" loading={cancel.isPending} onClick={() => cancel.mutate()}>Cancel registration</Button>
          </>
        }
      />
    </div>
  );
}
