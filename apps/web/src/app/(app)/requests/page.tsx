"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Filter, Plus, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyPanel, PageLoading, QueryError } from "@/components/feedback";
import { BloodGroupBadge, StatusBadge, UrgencyBadge, VerificationBadge } from "@/components/domain/status";
import {
  buttonVariants,
  Card,
  CardContent,
  Input,
  Pagination,
  PageHeader,
  Select,
} from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useDebounce } from "@/lib/hooks";
import { hasRole, useCurrentUser } from "@/lib/store";
import type { BloodRequest } from "@/lib/types";
import { COMPONENTS, componentLabel, formatDateTime, titleCase, unwrapList } from "@/lib/utils";

const PAGE_SIZE = 20;

export default function RequestsPage() {
  const user = useCurrentUser();
  const [status, setStatus] = useState("open");
  const [urgency, setUrgency] = useState("");
  const [component, setComponent] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounce(search, 350);

  useEffect(() => {
    setPage(1);
  }, [status, urgency, component, debouncedSearch]);

  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (status) query.set("status", status);
  if (urgency) query.set("urgency", urgency);
  if (component) query.set("component", component);
  if (debouncedSearch) query.set("search", debouncedSearch);

  const requests = useQuery({
    queryKey: ["requests", "list", status, urgency, component, debouncedSearch, page],
    queryFn: async () => {
      const data = await api.get<{ results: BloodRequest[]; count: number }>(`/requests/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });

  const canCreate = hasRole(user, "patient", "volunteer", "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");

  return (
    <div>
      <PageHeader
        eyebrow="Coordination"
        title="Blood requests"
        description="Verified facility requests visible to your role. Emergency requests still require facility verification."
        actions={
          canCreate ? (
            <>
              <Link href="/requests/new?emergency=1" className={buttonVariants({ variant: "outline" })}>
                Emergency SOS
              </Link>
              <Link href="/requests/new" className={buttonVariants({ variant: "primary" })}>
                <Plus className="h-4 w-4" /> New request
              </Link>
            </>
          ) : null
        }
      />

      <Card className="mb-4">
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2 lg:col-span-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search request code or facility"
              className="pl-9"
              aria-label="Search requests"
            />
          </div>
          <Select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter by status">
            <option value="open">Open requests</option>
            <option value="">All statuses</option>
            {["draft", "pending_verification", "verified", "donors_contacted", "partial", "fulfilled", "cancelled", "expired", "rejected"].map(
              (value) => (
                <option key={value} value={value}>
                  {titleCase(value)}
                </option>
              ),
            )}
          </Select>
          <Select value={urgency} onChange={(event) => setUrgency(event.target.value)} aria-label="Filter by urgency">
            <option value="">All urgency levels</option>
            <option value="routine">Routine</option>
            <option value="urgent">Urgent</option>
            <option value="critical">Critical</option>
          </Select>
          <Select value={component} onChange={(event) => setComponent(event.target.value)} aria-label="Filter by component">
            <option value="">All components</option>
            {COMPONENTS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {requests.isLoading ? (
        <PageLoading />
      ) : requests.isError ? (
        <QueryError error={requests.error} retry={() => requests.refetch()} />
      ) : requests.data?.items.length ? (
        <Card>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-sm">
                <thead>
                  <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <th className="px-5 py-3 font-medium">Request</th>
                    <th className="px-3 py-3 font-medium">Facility</th>
                    <th className="px-3 py-3 font-medium">Units</th>
                    <th className="px-3 py-3 font-medium">Required by</th>
                    <th className="px-3 py-3 font-medium">Urgency</th>
                    <th className="px-3 py-3 font-medium">Status</th>
                    <th className="px-3 py-3 font-medium">Verification</th>
                    <th className="px-5 py-3" />
                  </tr>
                </thead>
                <tbody>
                  {requests.data.items.map((request) => (
                    <tr key={request.id} className="border-b last:border-0 hover:bg-muted/30">
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          <BloodGroupBadge group={request.blood_group} />
                          <div>
                            <Link href={`/requests/${request.id}`} className="font-semibold hover:text-[#DC2626]">
                              {request.request_code}
                            </Link>
                            <p className="text-xs text-muted-foreground">
                              {componentLabel(request.component)}
                              {request.is_emergency ? " · Emergency" : ""}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-4">
                        <p className="font-medium">{request.facility_name ?? request.facility?.name}</p>
                        <p className="text-xs text-muted-foreground">{request.facility_city ?? request.facility?.city}</p>
                      </td>
                      <td className="px-3 py-4">
                        <p className="font-semibold">{request.units_required}</p>
                        <p className="text-xs text-muted-foreground">{request.units_remaining} remaining</p>
                      </td>
                      <td className="px-3 py-4 text-xs text-muted-foreground">{formatDateTime(request.required_by)}</td>
                      <td className="px-3 py-4"><UrgencyBadge urgency={request.urgency} /></td>
                      <td className="px-3 py-4"><StatusBadge status={request.status} /></td>
                      <td className="px-3 py-4"><VerificationBadge status={request.verification_status} /></td>
                      <td className="px-5 py-4 text-right">
                        <Link
                          href={`/requests/${request.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-[#DC2626] hover:underline"
                        >
                          Open <ArrowUpRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      ) : (
        <EmptyPanel
          title="No requests match these filters"
          description="Try clearing filters, or create a new request if your role allows it."
          icon={<Filter className="h-5 w-5" />}
          action={
            canCreate ? (
              <Link href="/requests/new" className={buttonVariants({ size: "sm" })}>
                Create request
              </Link>
            ) : undefined
          }
        />
      )}

      {requests.data ? (
        <Pagination page={page} pageSize={PAGE_SIZE} count={requests.data.count} onPageChange={setPage} />
      ) : null}
    </div>
  );
}
