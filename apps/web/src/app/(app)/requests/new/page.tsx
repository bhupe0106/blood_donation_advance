"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, LockKeyhole, Send, Siren } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";

import { ClinicalBoundary } from "@/components/feedback";
import { Alert, Button, Card, CardContent, Field, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { usePublicFacilities } from "@/lib/hooks";
import type { BloodRequest } from "@/lib/types";
import { BLOOD_GROUPS, COMPONENTS } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

function localDatetimeValue(hoursAhead = 3) {
  const date = new Date(Date.now() + hoursAhead * 3600_000);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
}

function NewRequestForm() {
  const router = useRouter();
  const params = useSearchParams();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const facilities = usePublicFacilities();
  const emergency = params.get("emergency") === "1";
  const [form, setForm] = useState({
    facility: "",
    patient_reference: "",
    component: "rbc",
    blood_group: "O+",
    units_required: "1",
    required_by: localDatetimeValue(),
    urgency: emergency ? "critical" : "urgent",
    description: "",
    save_as_draft: false,
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const selectedFacility = useMemo(
    () => facilities.data?.items.find((item) => item.id === form.facility),
    [facilities.data, form.facility],
  );

  function update(key: keyof typeof form, value: string | boolean) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  const create = useMutation({
    mutationFn: async () => {
      const payload = {
        facility: form.facility,
        patient_reference: form.patient_reference.trim(),
        component: form.component,
        blood_group: form.blood_group,
        units_required: Number(form.units_required),
        required_by: new Date(form.required_by).toISOString(),
        urgency: form.urgency,
        description: form.description,
        save_as_draft: form.save_as_draft,
        is_emergency: emergency,
      };
      if (emergency) {
        return api.post<{ request: BloodRequest; message: string }>("/requests/sos/", payload);
      }
      return api.post<BloodRequest>("/requests/", payload);
    },
    onSuccess: (response) => {
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      const request = "request" in response ? response.request : response;
      const message = "message" in response ? response.message : "Request created and submitted for facility verification.";
      toast({ title: emergency ? "Emergency request submitted" : "Request created", description: message, variant: "success" });
      router.push(`/requests/${request.id}`);
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setErrors({});
    create.mutate();
  }

  return (
    <div>
      <PageHeader
        eyebrow={emergency ? "Emergency workflow" : "New request"}
        title={emergency ? "Emergency blood request" : "Create a blood request"}
        description={
          emergency
            ? "Emergency requests are marked critical but still require verification by the selected facility before donor contact details are shared."
            : "Requests are tied to a verified hospital or blood bank. Never include patient names, phone numbers, Aadhaar or other identifiers."
        }
      />

      {emergency ? (
        <Alert tone="red" title="LifeLink AI does not replace emergency services" className="mb-4">
          If someone is in immediate danger, call your local emergency number now. This platform coordinates blood
          availability and cannot dispatch an ambulance or guarantee stock.
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[1.5fr_0.5fr]">
        <Card>
          <CardContent className="p-5">
            <form onSubmit={onSubmit} className="space-y-4">
              {error ? <Alert tone="red">{error}</Alert> : null}

              <Field label="Verified facility" htmlFor="facility" error={errors.facility}>
                <Select
                  id="facility"
                  required
                  value={form.facility}
                  onChange={(event) => update("facility", event.target.value)}
                >
                  <option value="">Select a verified hospital or blood bank</option>
                  {facilities.data?.items.map((facility) => (
                    <option key={facility.id} value={facility.id}>
                      {facility.name} · {facility.city} ({facility.facility_type.replace("_", " ")})
                    </option>
                  ))}
                </Select>
              </Field>

              {selectedFacility ? (
                <div className="rounded-xl border bg-muted/30 p-3 text-xs text-muted-foreground">
                  <p className="font-semibold text-foreground">{selectedFacility.name}</p>
                  <p>
                    {selectedFacility.address_line}, {selectedFacility.city}, {selectedFacility.state} ·{" "}
                    {selectedFacility.operating_hours}
                  </p>
                  <p className="mt-1">Phone: {selectedFacility.phone}</p>
                </div>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Patient reference"
                  htmlFor="patient_reference"
                  error={errors.patient_reference}
                  hint="Opaque hospital reference only, e.g. REF-2026-1042."
                >
                  <Input
                    id="patient_reference"
                    required
                    value={form.patient_reference}
                    onChange={(event) => update("patient_reference", event.target.value)}
                    placeholder="REF-2026-1042"
                  />
                </Field>
                <Field label="Required by" htmlFor="required_by" error={errors.required_by}>
                  <Input
                    id="required_by"
                    type="datetime-local"
                    required
                    value={form.required_by}
                    onChange={(event) => update("required_by", event.target.value)}
                  />
                </Field>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <Field label="Component" htmlFor="component">
                  <Select id="component" value={form.component} onChange={(event) => update("component", event.target.value)}>
                    {COMPONENTS.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Blood group" htmlFor="blood_group">
                  <Select id="blood_group" value={form.blood_group} onChange={(event) => update("blood_group", event.target.value)}>
                    {BLOOD_GROUPS.map((group) => (
                      <option key={group} value={group}>
                        {group}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Units required" htmlFor="units_required" error={errors.units_required}>
                  <Input
                    id="units_required"
                    type="number"
                    min={1}
                    max={20}
                    required
                    value={form.units_required}
                    onChange={(event) => update("units_required", event.target.value)}
                  />
                </Field>
              </div>

              <Field label="Urgency" htmlFor="urgency">
                <Select
                  id="urgency"
                  value={emergency ? "critical" : form.urgency}
                  disabled={emergency}
                  onChange={(event) => update("urgency", event.target.value)}
                >
                  <option value="routine">Routine</option>
                  <option value="urgent">Urgent</option>
                  <option value="critical">Critical</option>
                </Select>
              </Field>

              <Field
                label="Clinical context (no personal identifiers)"
                htmlFor="description"
                error={errors.description}
                hint="Describe the component and timing. Do not include patient names, IDs, phone numbers or test results."
              >
                <Textarea
                  id="description"
                  value={form.description}
                  onChange={(event) => update("description", event.target.value)}
                  placeholder="e.g. Post-operative support requested by the treating unit. Cross-match handled by the hospital blood bank."
                />
              </Field>

              {!emergency ? (
                <label className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="mt-1 h-4 w-4 rounded border-input"
                    checked={form.save_as_draft}
                    onChange={(event) => update("save_as_draft", event.target.checked)}
                  />
                  <span>
                    Save as draft
                    <span className="block text-xs text-muted-foreground">Drafts are not visible to facilities until submitted.</span>
                  </span>
                </label>
              ) : null}

              <Button type="submit" size="lg" className="w-full" loading={create.isPending}>
                {emergency ? <Siren className="h-4 w-4" /> : <Send className="h-4 w-4" />}
                {emergency ? "Submit emergency request" : form.save_as_draft ? "Save draft" : "Submit request"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardContent className="space-y-4 p-5 text-sm">
              <div className="flex items-center gap-2 font-semibold">
                <LockKeyhole className="h-4 w-4 text-[#DC2626]" /> Privacy guardrails
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                The API rejects obvious identifiers in the patient reference and description. Donors see your facility
                and request code, not patient identity.
              </p>
              <div className="space-y-2 text-xs">
                {[
                  "Verified facility required",
                  "Facility staff verify before matching",
                  "Every transition is logged",
                  "Emergency requests remain traceable",
                ].map((item) => (
                  <p key={item} className="flex items-center gap-2">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#16A34A]" /> {item}
                  </p>
                ))}
              </div>
            </CardContent>
          </Card>
          <ClinicalBoundary />
          <Card>
            <CardContent className="p-5">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <AlertTriangle className="h-4 w-4 text-amber-500" /> What happens next
              </div>
              <ol className="mt-3 space-y-2 text-xs leading-relaxed text-muted-foreground">
                <li>1. The facility verifies the request against its own records.</li>
                <li>2. Staff run explainable matching and invite eligible donors.</li>
                <li>3. Donors accept or decline; appointments and inventory are coordinated.</li>
                <li>4. Facility staff record fulfilment, which closes the request.</li>
              </ol>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function NewRequestPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-muted" />}>
      <NewRequestForm />
    </Suspense>
  );
}
