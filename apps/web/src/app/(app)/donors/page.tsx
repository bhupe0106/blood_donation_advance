"use client";

import { useQuery } from "@tanstack/react-query";
import { Filter, MapPin, Search, ShieldCheck, UsersRound } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyPanel, PageLoading, QueryError } from "@/components/feedback";
import { Badge, Button, Card, CardContent, Input, Pagination, PageHeader, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useDebounce } from "@/lib/hooks";
import { BLOOD_GROUPS, formatNumber, titleCase, unwrapList } from "@/lib/utils";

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

const PAGE_SIZE = 24;

export default function DonorDirectoryPage() {
  const [search, setSearch] = useState("");
  const [bloodGroup, setBloodGroup] = useState("");
  const [city, setCity] = useState("");
  const [availableOnly, setAvailableOnly] = useState(true);
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounce(search, 350);
  const debouncedCity = useDebounce(city, 350);

  useEffect(() => {
    setPage(1);
  }, [debouncedSearch, debouncedCity, bloodGroup, availableOnly]);

  const donors = useQuery({
    queryKey: ["donors", "directory", debouncedSearch, debouncedCity, bloodGroup, availableOnly, page],
    queryFn: async () => {
      const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
      if (debouncedSearch) query.set("search", debouncedSearch);
      if (debouncedCity) query.set("city", debouncedCity);
      if (bloodGroup) query.set("blood_group", bloodGroup);
      if (availableOnly) query.set("available", "true");
      const data = await api.get<{ results: DirectoryDonor[]; count: number }>(`/donors/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  return (
    <div>
      <PageHeader
        eyebrow="Facility network"
        title="Donor directory"
        description="Privacy-preserving donor search for verified facility staff. Phone numbers stay masked unless the donor granted contact sharing."
        actions={
          <Badge tone="slate">
            <ShieldCheck className="h-3.5 w-3.5" /> Staff access
          </Badge>
        }
      />

      <Card className="mb-4">
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2 lg:col-span-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search donor or city"
              className="pl-9"
              aria-label="Search donors"
            />
          </div>
          <Select value={bloodGroup} onChange={(event) => setBloodGroup(event.target.value)} aria-label="Filter by blood group">
            <option value="">All blood groups</option>
            {BLOOD_GROUPS.map((group) => (
              <option key={group} value={group}>
                {group}
              </option>
            ))}
          </Select>
          <Input value={city} onChange={(event) => setCity(event.target.value)} placeholder="Filter by city" aria-label="Filter by city" />
          <label className="flex cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-input"
              checked={availableOnly}
              onChange={(event) => setAvailableOnly(event.target.checked)}
            />
            Available &amp; consenting only
          </label>
        </CardContent>
      </Card>

      {donors.isLoading ? (
        <PageLoading />
      ) : donors.isError ? (
        <QueryError error={donors.error} retry={() => donors.refetch()} />
      ) : donors.data?.items.length ? (
        <>
          <div className="mb-3 flex items-center justify-between text-xs text-muted-foreground">
            <p>
              {formatNumber(donors.data.count)} donor{donors.data.count === 1 ? "" : "s"} match this search.
            </p>
            <p className="inline-flex items-center gap-1">
              <Filter className="h-3.5 w-3.5" /> {availableOnly ? "Available only" : "All donors"}
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {donors.data.items.map((donor) => (
              <Card key={donor.id} className="transition hover:shadow-premium">
                <CardContent className="space-y-3 p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-[#991B1B] to-[#DC2626] text-sm font-bold text-white">
                        {donor.blood_group || "?"}
                      </span>
                      <div>
                        <p className="font-semibold">{donor.display_name}</p>
                        <p className="flex items-center gap-1 text-xs text-muted-foreground">
                          <MapPin className="h-3 w-3" /> {donor.city || "City unknown"}, {donor.state || "—"}
                        </p>
                      </div>
                    </div>
                    <Badge tone={donor.is_available ? "green" : "slate"}>{donor.is_available ? "Available" : "Paused"}</Badge>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone={donor.interval_met ? "green" : "amber"}>
                      {donor.interval_met ? "Interval met" : "Interval pending"}
                    </Badge>
                    <Badge tone={donor.verification_status === "verified" ? "green" : "slate"}>
                      {titleCase(donor.verification_status)}
                    </Badge>
                    <Badge tone={donor.phone_verified ? "blue" : "slate"}>
                      {donor.phone_verified ? "Phone verified" : "Phone unverified"}
                    </Badge>
                  </div>

                  <div className="grid grid-cols-2 gap-2 border-t pt-3 text-xs">
                    <div>
                      <p className="text-muted-foreground">Phone</p>
                      <p className="mt-0.5 font-medium">{donor.phone || "—"}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground">Donations</p>
                      <p className="mt-0.5 font-medium">{donor.total_donations}</p>
                    </div>
                  </div>

                  <p className="text-[11px] leading-relaxed text-muted-foreground">
                    {donor.contact_sharing_consent
                      ? "Contact sharing consent granted. Verify identity before sharing details."
                      : "Contact sharing not granted. Coordinate through invitations and the facility."}
                  </p>

                  <div className="flex gap-2">
                    <Link href={`/donors/${donor.id}`} className="flex-1">
                      <Button variant="outline" size="sm" className="w-full">
                        View donor
                      </Button>
                    </Link>
                    <Link href={`/requests?search=${encodeURIComponent(donor.city || "")}`} className="flex-1">
                      <Button variant="ghost" size="sm" className="w-full">
                        Requests
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} count={donors.data.count} onPageChange={setPage} />
        </>
      ) : (
        <EmptyPanel
          icon={<UsersRound className="h-5 w-5" />}
          title="No donors match these filters"
          description="Try widening the blood group or city filter. Only donors who granted matching consent appear in matching runs."
        />
      )}
    </div>
  );
}
