"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Droplets, MapPin, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { QueryError } from "@/components/feedback";
import { Badge, Card, CardContent, CardHeader, CardTitle, DataRow, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/utils";

interface DirectoryDonor {
  id: string;
  display_name: string;
  blood_group: string;
  city: string;
  state: string;
  is_available: boolean;
  verification_status: string;
  phone_verified: boolean;
  phone: string;
  contact_sharing_consent: boolean;
  interval_met: boolean;
  total_donations: number;
  distance_km: number | null;
}

export default function DonorDetailPage() {
  const params = useParams<{ id: string }>();
  const donor = useQuery({
    queryKey: ["donors", "detail", params.id],
    queryFn: () => api.get<DirectoryDonor>(`/donors/${params.id}/`),
  });

  if (donor.isLoading) return <Skeleton className="h-80 w-full" />;
  if (donor.isError || !donor.data) {
    return (
      <div className="space-y-4">
        <Link href="/donors" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to directory
        </Link>
        <QueryError error={donor.error} retry={() => donor.refetch()} />
      </div>
    );
  }

  const profile = donor.data;

  return (
    <div className="space-y-4">
      <Link href="/donors" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to directory
      </Link>
      <PageHeader
        eyebrow="Donor directory"
        title={profile.display_name}
        description="Facility-facing projection. Exact coordinates and unmasked contact details are not exposed by the API."
        actions={
          <Badge tone={profile.is_available ? "green" : "slate"}>{profile.is_available ? "Available" : "Paused"}</Badge>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Droplets className="h-4 w-4 text-[#DC2626]" /> Donor snapshot
            </CardTitle>
          </CardHeader>
          <CardContent className="divide-y">
            <DataRow label="Blood group">{profile.blood_group || "Not recorded"}</DataRow>
            <DataRow label="City">{profile.city || "—"}</DataRow>
            <DataRow label="State">{profile.state || "—"}</DataRow>
            <DataRow label="Phone">{profile.phone || "—"}</DataRow>
            <DataRow label="Phone verified">{profile.phone_verified ? "Yes" : "No"}</DataRow>
            <DataRow label="Contact sharing">{profile.contact_sharing_consent ? "Consented" : "Not consented"}</DataRow>
            <DataRow label="Interval status">{profile.interval_met ? "Met" : "Not met"}</DataRow>
            <DataRow label="Recorded donations">{profile.total_donations}</DataRow>
            <DataRow label="Distance">{profile.distance_km !== null ? `${profile.distance_km} km` : "Not calculated"}</DataRow>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-[#16A34A]" /> Safe coordination
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" /> Invite this donor through a verified blood request rather than
                sharing patient details directly.
              </p>
              <p>
                A listed interval status is platform guidance only. The collecting facility screens every donor before
                collection.
              </p>
              <Link href="/requests" className="inline-block pt-2 text-xs font-semibold text-[#DC2626] hover:underline">
                Open verified requests →
              </Link>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Verification</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <Badge tone={profile.verification_status === "verified" ? "green" : "amber"}>
                {titleCase(profile.verification_status)}
              </Badge>
              <p className="text-xs text-muted-foreground">
                Donor identity and blood group verification is performed by facility staff during donation. This
                directory does not assert clinical eligibility.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
