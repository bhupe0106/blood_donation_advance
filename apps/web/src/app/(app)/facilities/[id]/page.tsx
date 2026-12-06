"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Building2, CalendarPlus, Clock, ExternalLink, MapPin, Phone, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { FacilityMap } from "@/components/facility-map";
import { QueryError } from "@/components/feedback";
import { Badge, buttonVariants, Card, CardContent, CardHeader, CardTitle, DataRow, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { Facility } from "@/lib/types";
import { titleCase } from "@/lib/utils";

export default function FacilityDetailPage() {
  const params = useParams<{ id: string }>();
  const facility = useQuery({
    queryKey: ["facilities", "public-detail", params.id],
    queryFn: () => api.get<Facility>(`/facilities/${params.id}/public/`),
  });

  if (facility.isLoading) return <Skeleton className="h-96 w-full" />;
  if (facility.isError || !facility.data) {
    return (
      <div className="space-y-4">
        <Link href="/facilities" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to facilities
        </Link>
        <QueryError error={facility.error} retry={() => facility.refetch()} />
      </div>
    );
  }

  const item = facility.data;

  return (
    <div className="space-y-4">
      <Link href="/facilities" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to facilities
      </Link>

      <PageHeader
        eyebrow={titleCase(item.facility_type)}
        title={item.name}
        description={item.description || "Verified facility in the LifeLink network."}
        actions={
          <>
            <Badge tone={item.verification_status === "verified" ? "green" : "amber"}>
              <ShieldCheck className="h-3.5 w-3.5" /> {titleCase(item.verification_status)}
            </Badge>
            <Link href="/requests/new" className={buttonVariants({ variant: "primary" })}>
              <CalendarPlus className="h-4 w-4" /> Create request
            </Link>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="space-y-4">
          <FacilityMap
            points={[{ id: item.id, name: item.name, city: item.city, latitude: item.latitude, longitude: item.longitude }]}
            height={320}
          />
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="h-4 w-4 text-[#DC2626]" /> Facility information
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y">
              <DataRow label="Type">{titleCase(item.facility_type)}</DataRow>
              <DataRow label="Registration number">{item.registration_number || "Not published"}</DataRow>
              <DataRow label="Address">
                {item.address_line}, {item.city}, {item.state} {item.pincode}
              </DataRow>
              <DataRow label="Phone">{item.phone}</DataRow>
              <DataRow label="Email">{item.email || "Not published"}</DataRow>
              <DataRow label="Website">
                {item.website ? (
                  <a href={item.website} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[#DC2626] hover:underline">
                    Visit site <ExternalLink className="h-3 w-3" />
                  </a>
                ) : (
                  "Not published"
                )}
              </DataRow>
              <DataRow label="Operating hours">{item.operating_hours}</DataRow>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Contact & access</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" />
                {item.address_line}, {item.city}
              </p>
              <p className="flex items-center gap-2">
                <Phone className="h-4 w-4 text-[#DC2626]" /> {item.phone}
              </p>
              <p className="flex items-start gap-2 text-xs text-muted-foreground">
                <Clock className="mt-0.5 h-4 w-4 shrink-0" /> {item.operating_hours}
              </p>
              <div className="flex flex-wrap gap-2 border-t pt-3">
                <a href={`tel:${item.phone}`} className={buttonVariants({ variant: "outline", size: "sm" })}>
                  Call facility
                </a>
                <a
                  href={`https://www.openstreetmap.org/?mlat=${item.latitude}&mlon=${item.longitude}#map=16/${item.latitude}/${item.longitude}`}
                  target="_blank"
                  rel="noreferrer"
                  className={buttonVariants({ variant: "ghost", size: "sm" })}
                >
                  Directions <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Verification</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p>
                Verification confirms the facility record was reviewed by a platform administrator. It is not a
                guarantee of stock availability or clinical outcomes.
              </p>
              <p>Emergency blood requests still require this facility to verify the request before donors are contacted.</p>
              <Link href="/support" className="inline-block font-semibold text-[#DC2626] hover:underline">
                Report incorrect information →
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
