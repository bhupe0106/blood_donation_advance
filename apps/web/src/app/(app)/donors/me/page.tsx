"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  Download,
  Droplets,
  HeartPulse,
  Loader2,
  LocateFixed,
  MapPin,
  Pause,
  Play,
  ShieldCheck,
  Sparkles,
  Trash2,
  UserRoundCheck,
} from "lucide-react";
import { useState } from "react";

import { ClinicalBoundary, QueryError } from "@/components/feedback";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataRow,
  Field,
  Input,
  PageHeader,
  Progress,
  Select,
  Skeleton,
  Switch,
  Tabs,
  Textarea,
} from "@/components/ui/primitives";
import { api, ApiError, fieldErrors } from "@/lib/api";
import { useDonorProfile } from "@/lib/hooks";
import type { DonorProfile } from "@/lib/types";
import { BLOOD_GROUPS, componentLabel, formatDate, formatDateTime, titleCase, unwrapList } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

interface Milestones {
  total_donations: number;
  next_eligible_date: string | null;
  is_interval_met: boolean;
  badges: Array<{ name: string; threshold: number }>;
  disclaimer: string;
}

interface Donation {
  id: string;
  facility_name: string;
  component: string;
  units: number;
  donated_at: string;
  status: string;
}

interface ConsentRecord {
  id: string;
  consent_type: string;
  version: string;
  granted: boolean;
  granted_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

interface DataRequest {
  id: string;
  request_type: string;
  reason: string;
  status: string;
  resolution_notes: string;
  created_at: string;
  processed_at: string | null;
}

const CONSENT_TYPES = [
  { value: "data_processing", label: "Data processing", body: "Store and process my donor profile for coordination." },
  { value: "matching", label: "Donor matching", body: "Include me in explainable matching for verified requests." },
  { value: "contact_sharing", label: "Contact sharing", body: "Share my verified phone with facility staff when I respond." },
  { value: "email_updates", label: "Email updates", body: "Send donation reminders and camp announcements." },
  { value: "research", label: "De-identified research", body: "Use de-identified data for published research." },
] as const;

const SCREEN_QUESTIONS = [
  { key: "feeling_well", label: "I am feeling well today", flag: false },
  { key: "recent_illness", label: "Fever, cold or infection in the last 7 days", flag: true },
  { key: "antibiotics_last_7_days", label: "Antibiotics in the last 7 days", flag: true },
  { key: "recent_tattoo_or_piercing", label: "Tattoo or piercing in the last 6 months", flag: true },
  { key: "recent_surgery", label: "Surgery in the last 6 months", flag: true },
  { key: "pregnant_or_recent_birth", label: "Pregnant, or gave birth in the last 6 months", flag: true },
  { key: "low_haemoglobin_known", label: "Known low haemoglobin or anaemia", flag: true },
  { key: "recent_travel_malaria_zone", label: "Travelled to a malaria-risk area recently", flag: true },
  { key: "on_medication", label: "Currently taking prescription medication", flag: true },
] as const;

type TabKey = "overview" | "profile" | "consent" | "screening" | "history";

export default function DonorProfilePage() {
  const queryClient = useQueryClient();
  const profileQuery = useDonorProfile();
  const profile = profileQuery.data ?? null;
  const [tab, setTab] = useState<TabKey>("overview");

  function onSaved(next: DonorProfile) {
    queryClient.setQueryData(["donor", "me"], next);
    queryClient.invalidateQueries({ queryKey: ["donor", "milestones"] });
    queryClient.invalidateQueries({ queryKey: ["donor", "donations"] });
  }

  if (profileQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-28 w-full" />
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-72 lg:col-span-2" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (profileQuery.isError) {
    return <QueryError error={profileQuery.error} retry={() => profileQuery.refetch()} />;
  }

  if (!profile) {
    return <CreateProfile onSaved={onSaved} />;
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Donor workspace"
        title="My donor profile"
        description="Control your availability, consent and contact sharing. Final clinical eligibility is always decided by the collecting facility."
        actions={
          <Badge tone={profile.verification_status === "verified" ? "green" : "amber"}>
            <BadgeCheck className="h-3.5 w-3.5" /> {titleCase(profile.verification_status)}
          </Badge>
        }
      />

      <ReadinessCard profile={profile} onSaved={onSaved} />

      <Tabs
        value={tab}
        onChange={(value) => setTab(value as TabKey)}
        tabs={[
          { value: "overview", label: "Overview" },
          { value: "profile", label: "Profile" },
          { value: "consent", label: "Consent" },
          { value: "screening", label: "Self-check" },
          { value: "history", label: "Donations" },
        ]}
      />

      {tab === "overview" ? <OverviewTab profile={profile} /> : null}
      {tab === "profile" ? <ProfileForm profile={profile} onSaved={onSaved} /> : null}
      {tab === "consent" ? <ConsentTab profile={profile} onSaved={onSaved} /> : null}
      {tab === "screening" ? <SelfScreenTab /> : null}
      {tab === "history" ? <HistoryTab /> : null}

      <PrivacyCard />
    </div>
  );
}

function CreateProfile({ onSaved }: { onSaved: (profile: DonorProfile) => void }) {
  const { toast } = useToast();
  const [form, setForm] = useState({ display_name: "", date_of_birth: "", blood_group: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const create = useMutation({
    mutationFn: () =>
      api.post<DonorProfile>("/donors/me/", {
        display_name: form.display_name,
        date_of_birth: form.date_of_birth || null,
        blood_group: form.blood_group,
      }),
    onSuccess: (data) => {
      onSaved(data);
      toast({ title: "Donor profile created", description: "Grant matching consent to become discoverable.", variant: "success" });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  return (
    <div>
      <PageHeader
        eyebrow="Donor workspace"
        title="Create your donor profile"
        description="A donor profile lets verified facilities find consenting donors. You can pause or withdraw consent at any time."
      />
      <div className="grid gap-4 lg:grid-cols-[1.4fr_0.6fr]">
        <Card>
          <CardHeader>
            <CardTitle>Donor details</CardTitle>
            <p className="text-xs text-muted-foreground">Only the fields below are required to start. You can add address and contact details later.</p>
          </CardHeader>
          <CardContent>
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                setError("");
                setErrors({});
                create.mutate();
              }}
            >
              {error ? <Alert tone="red">{error}</Alert> : null}
              <Field label="Display name" htmlFor="display_name" error={errors.display_name} hint="Shown to facility staff. Use a name you are comfortable sharing.">
                <Input
                  id="display_name"
                  value={form.display_name}
                  onChange={(event) => setForm((current) => ({ ...current, display_name: event.target.value }))}
                  placeholder="e.g. Priya S."
                  maxLength={120}
                />
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Date of birth" htmlFor="date_of_birth" error={errors.date_of_birth} hint="Online registration is for ages 18–65.">
                  <Input
                    id="date_of_birth"
                    type="date"
                    value={form.date_of_birth}
                    onChange={(event) => setForm((current) => ({ ...current, date_of_birth: event.target.value }))}
                  />
                </Field>
                <Field label="Blood group" htmlFor="blood_group" error={errors.blood_group} hint="Self-reported until a facility verifies it.">
                  <Select
                    id="blood_group"
                    value={form.blood_group}
                    onChange={(event) => setForm((current) => ({ ...current, blood_group: event.target.value }))}
                  >
                    <option value="">Select blood group</option>
                    {BLOOD_GROUPS.map((group) => (
                      <option key={group} value={group}>
                        {group}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <Button type="submit" size="lg" loading={create.isPending}>
                <UserRoundCheck className="h-4 w-4" /> Create donor profile
              </Button>
            </form>
          </CardContent>
        </Card>
        <div className="space-y-4">
          <ClinicalBoundary />
          <Card>
            <CardContent className="space-y-2 p-5 text-xs text-muted-foreground">
              <p className="flex items-center gap-2 font-semibold text-foreground">
                <ShieldCheck className="h-4 w-4 text-[#16A34A]" /> What facilities can see
              </p>
              <p>Abbreviated name, blood group, city, availability, interval status and a masked phone number.</p>
              <p>Exact coordinates and personal contact details are never exposed unless you grant contact sharing.</p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function ReadinessCard({ profile, onSaved }: { profile: DonorProfile; onSaved: (profile: DonorProfile) => void }) {
  const { toast } = useToast();
  const milestones = useQuery({
    queryKey: ["donor", "milestones"],
    queryFn: () => api.get<Milestones>("/donors/me/milestones/"),
  });

  const availability = useMutation({
    mutationFn: (payload: { is_available: boolean; donation_radius_km?: number }) =>
      api.post<DonorProfile>("/donors/me/availability/", payload),
    onSuccess: (data) => {
      onSaved(data);
      toast({
        title: data.is_available ? "You are available" : "Availability paused",
        description: data.is_available
          ? "Consenting facilities within your radius can now match you."
          : "You will not appear in new matching runs.",
        variant: "success",
      });
    },
    onError: (caught) =>
      toast({ title: "Could not change availability", description: (caught as ApiError).message, variant: "error" }),
  });

  return (
    <Card className="overflow-hidden">
      <div className="grid gap-0 lg:grid-cols-[1.2fr_0.8fr]">
        <CardContent className="space-y-4 p-5 md:p-6">
          <div className="flex flex-wrap items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#DC2626]/10 text-[#B91C1C] dark:text-red-300">
              <Droplets className="h-6 w-6" />
            </span>
            <div>
              <p className="text-lg font-semibold">{profile.display_name || profile.user.full_name}</p>
              <p className="text-sm text-muted-foreground">
                {profile.blood_group || "Blood group not set"} · {profile.city || "City not set"} · {profile.donation_radius_km} km radius
              </p>
            </div>
            <div className="ml-auto flex flex-wrap gap-2">
              <Badge tone={profile.is_available ? "green" : "slate"}>{profile.is_available ? "Available" : "Paused"}</Badge>
              <Badge tone={profile.matching_consent ? "green" : "red"}>
                {profile.matching_consent ? "Matching consent" : "No matching consent"}
              </Badge>
              {milestones.data ? (
                <Badge tone={milestones.data.is_interval_met ? "green" : "amber"}>
                  {milestones.data.is_interval_met ? "Interval met" : "Interval not met"}
                </Badge>
              ) : null}
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-muted-foreground">Profile completion</span>
              <span className="font-semibold">{profile.completion_score}%</span>
            </div>
            <Progress value={profile.completion_score} />
            <p className="text-xs text-muted-foreground">
              {profile.is_profile_complete
                ? "Your profile has the fields facilities need for matching."
                : "Complete your blood group, city and date of birth to improve match quality."}
            </p>
          </div>

          {profile.is_available && !profile.matching_consent ? (
            <Alert tone="amber" title="Availability needs matching consent">
              Grant matching consent before becoming available. You can still keep your profile paused.
            </Alert>
          ) : null}

          <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-muted/20 p-3">
            <span className="text-sm font-medium">{profile.is_available ? "Available for matching" : "Availability paused"}</span>
            <Switch
              checked={profile.is_available}
              disabled={availability.isPending || (!profile.matching_consent && !profile.is_available)}
              onCheckedChange={(checked) => availability.mutate({ is_available: checked })}
              label="Toggle donor availability"
            />
            <span className="ml-auto text-xs text-muted-foreground">
              {profile.is_available ? <Pause className="mr-1 inline h-3.5 w-3.5" /> : <Play className="mr-1 inline h-3.5 w-3.5" />}
              Change any time
            </span>
          </div>
        </CardContent>

        <div className="border-t bg-muted/20 p-5 md:p-6 lg:border-l lg:border-t-0">
          <p className="flex items-center gap-2 text-sm font-semibold">
            <Sparkles className="h-4 w-4 text-[#DC2626]" /> Donation milestones
          </p>
          {milestones.isLoading ? (
            <Skeleton className="mt-3 h-20 w-full" />
          ) : milestones.isError ? (
            <p className="mt-3 text-xs text-muted-foreground">Milestones are unavailable right now.</p>
          ) : (
            <>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-3xl font-bold">{milestones.data?.total_donations ?? 0}</span>
                <span className="text-xs text-muted-foreground">verified donations</span>
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                Next eligible: {milestones.data?.next_eligible_date ? formatDate(milestones.data.next_eligible_date) : "no recorded interval"}
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {milestones.data?.badges.length ? (
                  milestones.data.badges.map((badge) => (
                    <Badge key={badge.name} tone="violet">
                      {badge.name}
                    </Badge>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">
                    Badges appear after facility-recorded donations.
                  </span>
                )}
              </div>
              <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground">{milestones.data?.disclaimer}</p>
            </>
          )}
        </div>
      </div>
    </Card>
  );
}

function OverviewTab({ profile }: { profile: DonorProfile }) {
  const milestones = useQuery({
    queryKey: ["donor", "milestones"],
    queryFn: () => api.get<Milestones>("/donors/me/milestones/"),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Profile summary</CardTitle>
          <p className="text-xs text-muted-foreground">Data shown to verified facility staff during matching.</p>
        </CardHeader>
        <CardContent className="divide-y">
          <DataRow label="Blood group">{profile.blood_group || "Not set"}</DataRow>
          <DataRow label="Age">{profile.age ?? "Not set"}</DataRow>
          <DataRow label="City">{profile.city || "Not set"}</DataRow>
          <DataRow label="State">{profile.state || "Not set"}</DataRow>
          <DataRow label="Donation radius">{profile.donation_radius_km} km</DataRow>
          <DataRow label="Last donation">{formatDate(profile.last_donation_date)}</DataRow>
          <DataRow label="Total donations">{profile.total_donations}</DataRow>
          <DataRow label="Phone sharing">{profile.contact_sharing_consent ? "Consented" : "Masked"}</DataRow>
          <DataRow label="Emergency contact">{profile.emergency_contact_name || "Not set"}</DataRow>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Readiness checklist</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {[
              { label: "Blood group recorded", done: Boolean(profile.blood_group) },
              { label: "City recorded", done: Boolean(profile.city) },
              { label: "Matching consent granted", done: profile.matching_consent },
              { label: "Between donation intervals", done: milestones.data?.is_interval_met ?? false },
              { label: "Availability enabled", done: profile.is_available },
            ].map((item) => (
              <p key={item.label} className="flex items-center gap-2">
                {item.done ? (
                  <CheckCircle2 className="h-4 w-4 text-[#16A34A]" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-amber-500" />
                )}
                <span className={item.done ? "" : "text-muted-foreground"}>{item.label}</span>
              </p>
            ))}
            <p className="border-t pt-3 text-[11px] leading-relaxed text-muted-foreground">
              This checklist only reflects platform data. It is not a clinical eligibility assessment.
            </p>
          </CardContent>
        </Card>
        <ClinicalBoundary />
      </div>
    </div>
  );
}

function ProfileForm({ profile, onSaved }: { profile: DonorProfile; onSaved: (profile: DonorProfile) => void }) {
  const { toast } = useToast();
  const [form, setForm] = useState({
    display_name: profile.display_name,
    date_of_birth: profile.date_of_birth ?? "",
    blood_group: profile.blood_group,
    gender: profile.gender,
    address_line: profile.address_line,
    city: profile.city,
    state: profile.state,
    pincode: profile.pincode,
    latitude: profile.latitude ?? "",
    longitude: profile.longitude ?? "",
    donation_radius_km: String(profile.donation_radius_km),
    emergency_contact_name: profile.emergency_contact_name,
    emergency_contact_phone: profile.emergency_contact_phone,
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [locating, setLocating] = useState(false);

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  const save = useMutation({
    mutationFn: () =>
      api.patch<DonorProfile>("/donors/me/", {
        display_name: form.display_name,
        date_of_birth: form.date_of_birth || null,
        blood_group: form.blood_group,
        gender: form.gender,
        address_line: form.address_line,
        city: form.city,
        state: form.state,
        pincode: form.pincode,
        latitude: form.latitude ? Number(form.latitude) : null,
        longitude: form.longitude ? Number(form.longitude) : null,
        donation_radius_km: Number(form.donation_radius_km),
        emergency_contact_name: form.emergency_contact_name,
        emergency_contact_phone: form.emergency_contact_phone,
      }),
    onSuccess: (data) => {
      onSaved(data);
      toast({ title: "Profile updated", description: "Your donor details were saved.", variant: "success" });
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setErrors(fieldErrors(caught));
    },
  });

  function locate() {
    if (!("geolocation" in navigator)) {
      toast({ title: "Location unavailable", description: "This browser does not support geolocation.", variant: "warning" });
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        update("latitude", position.coords.latitude.toFixed(6));
        update("longitude", position.coords.longitude.toFixed(6));
        setLocating(false);
        toast({ title: "Coordinates captured", description: "Save the form to update your matching radius location.", variant: "success" });
      },
      () => {
        setLocating(false);
        toast({
          title: "Location permission denied",
          description: "Enter coordinates manually or skip location — city-level matching still works.",
          variant: "warning",
        });
      },
      { enableHighAccuracy: false, timeout: 10_000 },
    );
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1.45fr_0.55fr]">
      <Card>
        <CardHeader>
          <CardTitle>Edit donor details</CardTitle>
          <p className="text-xs text-muted-foreground">
            Providing coordinates improves distance ranking. Exact coordinates are never exposed to other users.
          </p>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setError("");
              setErrors({});
              save.mutate();
            }}
          >
            {error ? <Alert tone="red">{error}</Alert> : null}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Display name" htmlFor="display_name" error={errors.display_name}>
                <Input id="display_name" value={form.display_name} onChange={(event) => update("display_name", event.target.value)} />
              </Field>
              <Field label="Date of birth" htmlFor="date_of_birth" error={errors.date_of_birth}>
                <Input
                  id="date_of_birth"
                  type="date"
                  value={form.date_of_birth}
                  onChange={(event) => update("date_of_birth", event.target.value)}
                />
              </Field>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Blood group" htmlFor="blood_group" error={errors.blood_group}>
                <Select id="blood_group" value={form.blood_group} onChange={(event) => update("blood_group", event.target.value)}>
                  <option value="">Select</option>
                  {BLOOD_GROUPS.map((group) => (
                    <option key={group} value={group}>
                      {group}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Gender" htmlFor="gender" error={errors.gender}>
                <Select id="gender" value={form.gender} onChange={(event) => update("gender", event.target.value)}>
                  <option value="">Prefer not to say</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                  <option value="prefer_not_to_say">Prefer not to say</option>
                </Select>
              </Field>
            </div>
            <Field label="Address" htmlFor="address_line" error={errors.address_line}>
              <Input id="address_line" value={form.address_line} onChange={(event) => update("address_line", event.target.value)} />
            </Field>
            <div className="grid gap-4 sm:grid-cols-3">
              <Field label="City" htmlFor="city" error={errors.city}>
                <Input id="city" value={form.city} onChange={(event) => update("city", event.target.value)} />
              </Field>
              <Field label="State" htmlFor="state" error={errors.state}>
                <Input id="state" value={form.state} onChange={(event) => update("state", event.target.value)} />
              </Field>
              <Field label="Pincode" htmlFor="pincode" error={errors.pincode}>
                <Input id="pincode" inputMode="numeric" maxLength={6} value={form.pincode} onChange={(event) => update("pincode", event.target.value)} />
              </Field>
            </div>

            <div className="rounded-xl border bg-muted/20 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium">Approximate location</p>
                  <p className="text-xs text-muted-foreground">Used only to compute distance during matching.</p>
                </div>
                <Button type="button" size="sm" variant="outline" onClick={locate} loading={locating}>
                  <LocateFixed className="h-4 w-4" /> Use my location
                </Button>
              </div>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                <Field label="Latitude" htmlFor="latitude" error={errors.latitude}>
                  <Input id="latitude" value={form.latitude} onChange={(event) => update("latitude", event.target.value)} placeholder="e.g. 13.082680" />
                </Field>
                <Field label="Longitude" htmlFor="longitude" error={errors.longitude}>
                  <Input id="longitude" value={form.longitude} onChange={(event) => update("longitude", event.target.value)} placeholder="e.g. 80.270718" />
                </Field>
              </div>
            </div>

            <Field label="Donation radius" htmlFor="donation_radius_km" error={errors.donation_radius_km} hint="1–100 km. Facilities outside this radius will not rank you.">
              <Input
                id="donation_radius_km"
                type="number"
                min={1}
                max={100}
                value={form.donation_radius_km}
                onChange={(event) => update("donation_radius_km", event.target.value)}
              />
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Emergency contact name" htmlFor="emergency_contact_name" error={errors.emergency_contact_name}>
                <Input id="emergency_contact_name" value={form.emergency_contact_name} onChange={(event) => update("emergency_contact_name", event.target.value)} />
              </Field>
              <Field label="Emergency contact phone" htmlFor="emergency_contact_phone" error={errors.emergency_contact_phone}>
                <Input id="emergency_contact_phone" value={form.emergency_contact_phone} onChange={(event) => update("emergency_contact_phone", event.target.value)} />
              </Field>
            </div>

            <Button type="submit" loading={save.isPending}>
              <CheckCircle2 className="h-4 w-4" /> Save changes
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Why we ask</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs leading-relaxed text-muted-foreground">
            <p className="flex items-start gap-2"><MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" /> City and coordinates only feed the distance factor in matching.</p>
            <p className="flex items-start gap-2"><CalendarClock className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Date of birth enforces the 18–65 online registration range.</p>
            <p className="flex items-start gap-2"><ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Emergency contact is shown only to authorised facility staff during an active donation.</p>
          </CardContent>
        </Card>
        <ClinicalBoundary />
      </div>
    </div>
  );
}

function ConsentTab({ profile, onSaved }: { profile: DonorProfile; onSaved: (profile: DonorProfile) => void }) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const history = useQuery({
    queryKey: ["donor", "consent-history"],
    queryFn: () => api.get<ConsentRecord[]>("/donors/me/consent/"),
  });

  const update = useMutation({
    mutationFn: (payload: { consent_type: string; granted: boolean }) =>
      api.post<{ consent: ConsentRecord; profile: DonorProfile }>("/donors/me/consent/", {
        ...payload,
        version: "1.0",
      }),
    onSuccess: (data) => {
      onSaved(data.profile);
      queryClient.invalidateQueries({ queryKey: ["donor", "consent-history"] });
      toast({ title: "Consent updated", description: "The change is recorded in your consent history.", variant: "success" });
    },
    onError: (caught) =>
      toast({ title: "Could not update consent", description: (caught as ApiError).message, variant: "error" }),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-[1.3fr_0.7fr]">
      <Card>
        <CardHeader>
          <CardTitle>Consent controls</CardTitle>
          <p className="text-xs text-muted-foreground">Each consent is separate and can be withdrawn. Withdrawing matching consent removes you from future matching runs.</p>
        </CardHeader>
        <CardContent className="space-y-3">
          {CONSENT_TYPES.map((consent) => {
            const granted = Boolean(profile.current_consents?.[consent.value]);
            return (
              <div key={consent.value} className="flex items-start gap-3 rounded-xl border p-4">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold">{consent.label}</p>
                  <p className="mt-0.5 text-xs text-muted-foreground">{consent.body}</p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1">
                  <Switch
                    checked={granted}
                    disabled={update.isPending}
                    onCheckedChange={(checked) => update.mutate({ consent_type: consent.value, granted: checked })}
                    label={`Toggle ${consent.label} consent`}
                  />
                  <Badge tone={granted ? "green" : "slate"}>{granted ? "Granted" : "Not granted"}</Badge>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Consent history</CardTitle>
        </CardHeader>
        <CardContent>
          {history.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : history.isError ? (
            <p className="text-xs text-muted-foreground">Consent history is unavailable.</p>
          ) : history.data?.length ? (
            <ol className="space-y-3 border-l pl-4">
              {history.data.slice(0, 20).map((record) => (
                <li key={record.id} className="relative text-xs">
                  <span className="absolute -left-[21px] top-1 h-2 w-2 rounded-full bg-[#DC2626]" />
                  <p className="font-medium">
                    {titleCase(record.consent_type)} · {record.granted ? "granted" : "withdrawn"}
                  </p>
                  <p className="text-muted-foreground">
                    v{record.version} · {formatDateTime(record.created_at)}
                  </p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-xs text-muted-foreground">No consent records yet.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function SelfScreenTab() {
  const { toast } = useToast();
  const [answers, setAnswers] = useState<Record<string, boolean>>({});
  const [result, setResult] = useState<{ outcome: string; message: string; seek_urgent_care: boolean } | null>(null);
  const [error, setError] = useState("");

  const submit = useMutation({
    mutationFn: () =>
      api.post<{ screening: { outcome: string }; message: string; seek_urgent_care: boolean }>("/donors/me/self-screen/", answers),
    onSuccess: (data) => {
      setResult({ outcome: data.screening.outcome, message: data.message, seek_urgent_care: data.seek_urgent_care });
      toast({ title: "Self-check recorded", description: "This is informational and not an eligibility decision.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-[1.35fr_0.65fr]">
      <Card>
        <CardHeader>
          <CardTitle>Informational self-check</CardTitle>
          <p className="text-xs text-muted-foreground">
            Answer honestly. This never confirms or denies eligibility — a qualified clinician at the facility makes the final decision.
          </p>
        </CardHeader>
        <CardContent>
          {result ? (
            <Alert tone={result.outcome === "flags_reported" ? "amber" : "green"} title={result.outcome === "flags_reported" ? "Flags reported — speak to a clinician" : "No flags reported"}>
              <p>{result.message}</p>
              {result.seek_urgent_care ? (
                <p className="mt-2 font-semibold">Seek urgent medical care if you feel unwell. Do not rely on this self-check.</p>
              ) : null}
              <Button
                size="sm"
                variant="outline"
                className="mt-3"
                onClick={() => {
                  setResult(null);
                  setAnswers({});
                }}
              >
                Start a new self-check
              </Button>
            </Alert>
          ) : (
            <form
              className="space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                setError("");
                if (!Object.keys(answers).length) {
                  setError("Answer at least one question before submitting.");
                  return;
                }
                submit.mutate();
              }}
            >
              {error ? <Alert tone="red">{error}</Alert> : null}
              {SCREEN_QUESTIONS.map((question) => (
                <label key={question.key} className="flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm hover:bg-muted/40">
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-input"
                    checked={Boolean(answers[question.key])}
                    onChange={(event) => setAnswers((current) => ({ ...current, [question.key]: event.target.checked }))}
                  />
                  <span>
                    {question.label}
                    {question.flag ? <span className="ml-1 text-[10px] font-semibold uppercase tracking-wide text-amber-600">flag</span> : null}
                  </span>
                </label>
              ))}
              <Button type="submit" loading={submit.isPending}>
                <ClipboardCheck className="h-4 w-4" /> Submit self-check
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
      <div className="space-y-4">
        <Alert tone="amber" title="Important">
          This self-check is not a medical assessment and is not shared as a clinical decision. If you have symptoms or
          concerns, contact a healthcare professional. In an emergency, call local emergency services.
        </Alert>
        <ClinicalBoundary />
      </div>
    </div>
  );
}

function HistoryTab() {
  const donations = useQuery({
    queryKey: ["donor", "donations"],
    queryFn: () => api.get<Donation[]>("/donors/me/donations/"),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Donation history</CardTitle>
        <p className="text-xs text-muted-foreground">Facility-recorded donations only. Self-reported donations are not shown.</p>
      </CardHeader>
      <CardContent>
        {donations.isLoading ? (
          <Skeleton className="h-48 w-full" />
        ) : donations.isError ? (
          <QueryError error={donations.error} retry={() => donations.refetch()} />
        ) : unwrapList(donations.data).length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-sm">
              <thead>
                <tr className="border-b bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <th className="px-4 py-3 font-medium">Facility</th>
                  <th className="px-4 py-3 font-medium">Component</th>
                  <th className="px-4 py-3 font-medium">Units</th>
                  <th className="px-4 py-3 font-medium">Donated</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {unwrapList(donations.data).map((donation) => (
                  <tr key={donation.id} className="border-b last:border-0">
                    <td className="px-4 py-3 font-medium">{donation.facility_name}</td>
                    <td className="px-4 py-3">{componentLabel(donation.component)}</td>
                    <td className="px-4 py-3">{donation.units}</td>
                    <td className="px-4 py-3 text-xs text-muted-foreground">{formatDate(donation.donated_at)}</td>
                    <td className="px-4 py-3">
                      <Badge tone={donation.status === "verified" ? "green" : donation.status === "void" ? "red" : "slate"}>
                        {titleCase(donation.status)}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2 py-10 text-center">
            <span className="rounded-full bg-muted p-3 text-muted-foreground">
              <HeartPulse className="h-5 w-5" />
            </span>
            <p className="font-semibold">No recorded donations yet</p>
            <p className="max-w-sm text-sm text-muted-foreground">
              Donations are added by facility staff after a completed appointment. Nothing is self-reported.
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function PrivacyCard() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");

  const requests = useQuery({
    queryKey: ["donor", "data-requests"],
    queryFn: () => api.get<DataRequest[]>("/donors/me/deletion-request/"),
  });

  const deletion = useMutation({
    mutationFn: () => api.post<DataRequest>("/donors/me/deletion-request/", { reason }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["donor", "data-requests"] });
      setReason("");
      toast({ title: "Deletion request submitted", description: "A platform administrator will review the request.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  async function exportData() {
    setExporting(true);
    setError("");
    try {
      const data = await api.get<Record<string, unknown>>("/donors/me/export/");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `lifelink-donor-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      toast({ title: "Export downloaded", description: "The export was generated from your live records.", variant: "success" });
    } catch (caught) {
      setError((caught as ApiError).message);
    } finally {
      setExporting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your data</CardTitle>
        <p className="text-xs text-muted-foreground">
          Export a copy of your donor data, or request deletion. Deletions are reviewed because donation records may be
          subject to retention requirements.
        </p>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-2">
        <div className="space-y-3">
          <Button variant="outline" onClick={exportData} loading={exporting}>
            <Download className="h-4 w-4" /> Download my data (JSON)
          </Button>
          {error ? <Alert tone="red">{error}</Alert> : null}
          {requests.data?.length ? (
            <div className="space-y-2">
              {requests.data.slice(0, 3).map((request) => (
                <div key={request.id} className="rounded-lg border bg-muted/20 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{titleCase(request.request_type)} request</span>
                    <Badge tone={request.status === "completed" ? "green" : request.status === "rejected" ? "red" : "amber"}>
                      {titleCase(request.status)}
                    </Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">Submitted {formatDateTime(request.created_at)}</p>
                  {request.resolution_notes ? <p className="mt-1">{request.resolution_notes}</p> : null}
                </div>
              ))}
            </div>
          ) : null}
        </div>

        <div className="space-y-3 rounded-xl border border-red-200 bg-red-50/50 p-4 dark:border-red-900/40 dark:bg-red-950/20">
          <p className="flex items-center gap-2 text-sm font-semibold text-red-700 dark:text-red-300">
            <Trash2 className="h-4 w-4" /> Request account deletion
          </p>
          <p className="text-xs text-muted-foreground">
            This deactivates your donor profile immediately and opens a reviewable data-subject request. Some records may
            be retained where law or clinical safety requires it.
          </p>
          <Field label="Reason (optional)" htmlFor="deletion_reason">
            <Textarea
              id="deletion_reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder="Tell us why you are leaving (optional)."
            />
          </Field>
          <Button variant="destructive" disabled={deletion.isPending} onClick={() => deletion.mutate()}>
            {deletion.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
            Submit deletion request
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
