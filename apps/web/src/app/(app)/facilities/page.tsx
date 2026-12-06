"use client";

import { useQuery } from "@tanstack/react-query";
import { Building2, ExternalLink, MapPin, Phone, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { FacilityMap } from "@/components/facility-map";
import { EmptyPanel, QueryError } from "@/components/feedback";
import { Badge, Button, buttonVariants, Card, CardContent, Input, Pagination, PageHeader, Select, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useDebounce } from "@/lib/hooks";
import type { Facility } from "@/lib/types";
import { formatNumber, titleCase, unwrapList } from "@/lib/utils";

const PAGE_SIZE = 24;

export default function FacilitiesPage() {
  const [search, setSearch] = useState("");
  const [city, setCity] = useState("");
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounce(search, 350);
  const debouncedCity = useDebounce(city, 350);

  useEffect(() => setPage(1), [debouncedSearch, debouncedCity, type]);

  const facilities = useQuery({
    queryKey: ["facilities", "directory", debouncedSearch, debouncedCity, type, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (debouncedSearch) query.set("search", debouncedSearch);
      if (debouncedCity) query.set("city", debouncedCity);
      if (type) query.set("type", type);
      const data = await api.get<{ results: Facility[]; count: number }>(`/facilities/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  return (
    <div>
      <PageHeader
        eyebrow="Verified network"
        title="Facilities"
        description="Verified hospitals, blood banks, diagnostic centres and camp organisers. Unverified facilities are not listed publicly."
      />

      <Card className="mb-4">
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search facility name" className="pl-9" aria-label="Search facilities" />
          </div>
          <Input value={city} onChange={(event) => setCity(event.target.value)} placeholder="Filter by city" aria-label="Filter by city" />
          <Select value={type} onChange={(event) => setType(event.target.value)} aria-label="Filter by facility type">
            <option value="">All facility types</option>
            <option value="hospital">Hospital</option>
            <option value="blood_bank">Blood bank</option>
            <option value="diagnostic_centre">Diagnostic centre</option>
            <option value="camp_organiser">Camp organiser</option>
          </Select>
        </CardContent>
      </Card>

      {facilities.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-80 w-full" />
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <Skeleton key={index} className="h-44 w-full" />
            ))}
          </div>
        </div>
      ) : facilities.isError ? (
        <QueryError error={facilities.error} retry={() => facilities.refetch()} />
      ) : (
        <>
          <Card className="mb-4 overflow-hidden">
            <FacilityMap
              points={(facilities.data?.items ?? []).map((facility) => ({
                id: facility.id,
                name: facility.name,
                city: facility.city,
                latitude: facility.latitude,
                longitude: facility.longitude,
              }))}
            />
            <p className="px-4 py-2 text-[11px] text-muted-foreground">
              Map tiles by OpenStreetMap contributors. Locations are facility addresses, not donor locations.
            </p>
          </Card>

          {facilities.data?.items.length ? (
            <>
              <p className="mb-3 text-xs text-muted-foreground">
                {formatNumber(facilities.data.count)} verified facilit{facilities.data.count === 1 ? "y" : "ies"}.
              </p>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {facilities.data.items.map((facility) => (
                  <Card key={facility.id} className="flex flex-col transition hover:shadow-premium">
                    <CardContent className="flex flex-1 flex-col gap-3 p-5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-3">
                          <span className="rounded-xl bg-[#DC2626]/10 p-2.5 text-[#DC2626]">
                            <Building2 className="h-5 w-5" />
                          </span>
                          <div>
                            <p className="font-semibold leading-tight">{facility.name}</p>
                            <p className="text-xs text-muted-foreground">{titleCase(facility.facility_type)}</p>
                          </div>
                        </div>
                        <Badge tone={facility.verification_status === "verified" ? "green" : "amber"}>
                          {titleCase(facility.verification_status)}
                        </Badge>
                      </div>

                      <div className="space-y-1 text-xs text-muted-foreground">
                        <p className="flex items-start gap-1.5">
                          <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {facility.address_line}, {facility.city}, {facility.state} {facility.pincode}
                        </p>
                        <p className="flex items-center gap-1.5">
                          <Phone className="h-3.5 w-3.5" /> {facility.phone}
                        </p>
                      </div>

                      {facility.description ? (
                        <p className="line-clamp-2 text-xs text-muted-foreground">{facility.description}</p>
                      ) : null}

                      <p className="text-xs text-muted-foreground">
                        <span className="font-medium text-foreground">Hours:</span> {facility.operating_hours}
                      </p>

                      <div className="mt-auto flex gap-2 pt-2">
                        <Link href={`/facilities/${facility.id}`} className={buttonVariants({ variant: "outline", size: "sm", className: "flex-1" })}>
                          View details
                        </Link>
                        <a
                          href={`https://www.openstreetmap.org/?mlat=${facility.latitude}&mlon=${facility.longitude}#map=16/${facility.latitude}/${facility.longitude}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-xl px-2 text-xs font-medium text-muted-foreground hover:text-foreground"
                        >
                          Map <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
              <Pagination page={page} pageSize={PAGE_SIZE} count={facilities.data.count} onPageChange={setPage} />
            </>
          ) : (
            <EmptyPanel
              icon={<Building2 className="h-5 w-5" />}
              title="No verified facilities match"
              description="Try a different city or facility type. Only facilities verified by a regional administrator appear here."
              action={<Button variant="outline" onClick={() => { setSearch(""); setCity(""); setType(""); }}>Clear filters</Button>}
            />
          )}
        </>
      )}
    </div>
  );
}
