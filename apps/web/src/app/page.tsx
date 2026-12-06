"use client";

import {
  ArrowRight,
  BadgeCheck,
  Boxes,
  Building2,
  CalendarCheck,
  CheckCircle2,
  Globe2,
  HeartPulse,
  LockKeyhole,
  MapPin,
  ShieldCheck,
  Siren,
  Sparkles,
  Tent,
  UserRoundCheck,
  UsersRound,
} from "lucide-react";
import Link from "next/link";

import { Brand } from "@/components/brand";
import { Badge, Button, Card, CardContent } from "@/components/ui/primitives";
import { usePublicStats } from "@/lib/hooks";
import { formatNumber } from "@/lib/utils";

const features = [
  {
    icon: ShieldCheck,
    title: "Verified requests only",
    body: "Facility staff review every non-emergency request before donors are contacted. Emergency requests still require facility verification.",
  },
  {
    icon: Sparkles,
    title: "Explainable matching",
    body: "Blood group compatibility, distance, eligibility interval, availability and consent are combined in a transparent weighted score.",
  },
  {
    icon: LockKeyhole,
    title: "Privacy by default",
    body: "Exact donor coordinates and contact details are never exposed. Phone sharing requires explicit consent and verification.",
  },
  {
    icon: Boxes,
    title: "Live inventory ledger",
    body: "Units, testing states, reservations and movements are tracked with transactional safeguards against double allocation.",
  },
  {
    icon: CalendarCheck,
    title: "Appointments & camps",
    body: "Donors book verified slots, receive reminders, and join published camps with capacity and attendance controls.",
  },
  {
    icon: Globe2,
    title: "English & Tamil assistant",
    body: "A reviewed knowledge assistant answers general donation questions. It never makes clinical eligibility decisions.",
  },
];

const roles = [
  { icon: UserRoundCheck, title: "Donors", body: "Control availability, consent, radius, invitations, appointments and donation history." },
  { icon: HeartPulse, title: "Patients & requesters", body: "Create verified requests, follow the timeline, and coordinate with donors and facilities." },
  { icon: Building2, title: "Hospital & blood bank staff", body: "Verify requests, run matching, reserve stock, manage appointments and record fulfilment." },
  { icon: UsersRound, title: "Volunteers", body: "Coordinate assigned requests and support camps without seeing unnecessary patient data." },
  { icon: BadgeCheck, title: "Regional & super admins", body: "Verify facilities, moderate risk signals, review audit logs and monitor live platform analytics." },
];

const steps = [
  { number: "01", title: "A request is created", body: "The requester selects a verified facility, component, blood group and urgency. Personal identifiers are blocked." },
  { number: "02", title: "Facility verification", body: "Staff confirm the request against their own records. Nothing is broadcast before verification." },
  { number: "03", title: "Consent-aware matching", body: "Eligible, available donors who granted matching consent are ranked with a readable explanation." },
  { number: "04", title: "Coordination & fulfilment", body: "Invitations, appointments, reservations and fulfilment are recorded with an auditable trail." },
];

export default function LandingPage() {
  const stats = usePublicStats();
  const items = [
    { label: "Verified facilities", value: stats.data?.verified_facilities, icon: Building2 },
    { label: "Consenting donors", value: stats.data?.consenting_donors, icon: UsersRound },
    { label: "Verified requests", value: stats.data?.verified_requests, icon: BadgeCheck },
    { label: "Fulfilled requests", value: stats.data?.fulfilled_requests, icon: HeartPulse },
    { label: "Upcoming camps", value: stats.data?.upcoming_camps, icon: Tent },
  ];

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 md:px-8">
          <Brand />
          <nav className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#how" className="hover:text-foreground">How it works</a>
            <a href="#features" className="hover:text-foreground">Platform</a>
            <a href="#safety" className="hover:text-foreground">Safety</a>
            <a href="#roles" className="hover:text-foreground">For your role</a>
          </nav>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => (window.location.href = "/login")}>
              Sign in
            </Button>
            <Link href="/register">
              <Button size="sm">
                Create account <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <section className="hero-glow relative overflow-hidden border-b">
        <div className="grid-pattern absolute inset-0 opacity-40" />
        <div className="relative mx-auto grid max-w-7xl gap-12 px-4 py-16 md:px-8 md:py-24 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
          <div className="animate-fade-up">
            <Badge tone="red" className="mb-5 gap-1.5 px-3 py-1 normal-case tracking-normal">
              <ShieldCheck className="h-3.5 w-3.5" /> Verified blood coordination
            </Badge>
            <h1 className="text-4xl font-black leading-[1.05] tracking-tight sm:text-5xl lg:text-6xl">
              Every drop
              <span className="gradient-text block">connects a life.</span>
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              LifeLink AI brings hospitals, blood banks, donors and volunteers into one verified coordination
              workspace — from emergency requests to appointments, camps and live inventory.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/register">
                <Button size="lg">
                  Join the network <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline">
                  I already have an account
                </Button>
              </Link>
            </div>
            <div className="mt-7 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" /> Facility-verified requests</span>
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" /> Consent-based matching</span>
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 text-[#16A34A]" /> Audited sensitive actions</span>
            </div>
          </div>

          <div className="relative animate-fade-up">
            <div className="absolute -inset-4 rounded-[2rem] bg-gradient-to-br from-[#DC2626]/20 via-transparent to-sky-400/10 blur-2xl" />
            <Card className="relative overflow-hidden border-white/40 bg-card/90 shadow-premium backdrop-blur">
              <div className="flex items-center justify-between border-b bg-navy px-5 py-4 text-white">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <span className="relative flex h-2.5 w-2.5">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                    <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500" />
                  </span>
                  Coordination console
                </div>
                <span className="rounded-full border border-white/20 px-2 py-0.5 text-[10px] uppercase tracking-wider text-white/70">
                  Demo-safe
                </span>
              </div>
              <CardContent className="space-y-4 p-5">
                <div className="rounded-xl border bg-gradient-to-br from-red-50 to-white p-4 dark:from-red-950/30 dark:to-card">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#B91C1C]">Critical request</p>
                      <p className="mt-1 text-lg font-bold">2 units · O− red cells</p>
                    </div>
                    <span className="rounded-full bg-[#DC2626] px-3 py-1 text-xs font-bold text-white">Urgent</span>
                  </div>
                  <div className="mt-4 space-y-2">
                    {[
                      ["Facility verified", "100%"],
                      ["Eligible consenting donors", "82%"],
                      ["Compatible inventory", "64%"],
                    ].map(([label, width]) => (
                      <div key={label}>
                        <div className="mb-1 flex justify-between text-[11px] text-muted-foreground">
                          <span>{label}</span>
                          <span>{width}</span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                          <div className="h-full rounded-full bg-gradient-to-r from-[#DC2626] to-[#991B1B]" style={{ width }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-xl border bg-muted/30 p-3">
                    <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Matching rule</p>
                    <p className="mt-1 text-sm font-semibold">Explainable weighted score</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">No LLM clinical decisions</p>
                  </div>
                  <div className="rounded-xl border bg-muted/30 p-3">
                    <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Privacy</p>
                    <p className="mt-1 text-sm font-semibold">Masked until consent</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">Approximate distance only</p>
                  </div>
                </div>
                <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
                  <Siren className="h-4 w-4 shrink-0" />
                  LifeLink AI is coordination software, not an emergency service.
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      <section className="border-b bg-card/40">
        <div className="mx-auto grid max-w-7xl grid-cols-2 gap-px overflow-hidden px-4 py-8 sm:grid-cols-3 md:px-8 lg:grid-cols-5">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.label} className="flex items-center gap-3 px-4 py-3">
                <span className="rounded-xl bg-[#DC2626]/10 p-2 text-[#DC2626]">
                  <Icon className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-xl font-bold leading-none">
                    {item.value === undefined ? "—" : formatNumber(item.value)}
                  </p>
                  <p className="mt-1 text-[11px] text-muted-foreground">{item.label}</p>
                </div>
              </div>
            );
          })}
        </div>
        <p className="mx-auto max-w-7xl px-4 pb-6 text-[11px] text-muted-foreground md:px-8">
          {stats.data?.note ?? "Counts are read live from this deployment. Demo records are explicitly labelled."}
        </p>
      </section>

      <section id="how" className="mx-auto max-w-7xl px-4 py-20 md:px-8">
        <div className="max-w-2xl">
          <p className="eyebrow">How it works</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight md:text-4xl">Verified from request to fulfilment.</h2>
          <p className="mt-3 text-muted-foreground">
            Every step is designed around facility verification, donor consent and an auditable record — not
            unverified broadcasts.
          </p>
        </div>
        <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {steps.map((step) => (
            <Card key={step.number} className="relative overflow-hidden">
              <CardContent className="p-6">
                <span className="text-4xl font-black text-[#DC2626]/15">{step.number}</span>
                <h3 className="mt-3 font-semibold">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{step.body}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <section id="features" className="border-y bg-card/40">
        <div className="mx-auto max-w-7xl px-4 py-20 md:px-8">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-2xl">
              <p className="eyebrow">The platform</p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight md:text-4xl">One network, built for trust.</h2>
            </div>
            <p className="max-w-md text-sm text-muted-foreground">
              Real APIs, real workflows and live data — with clinical decisions left to qualified professionals.
            </p>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {features.map((feature) => {
              const Icon = feature.icon;
              return (
                <Card key={feature.title} className="group transition hover:-translate-y-0.5 hover:shadow-premium">
                  <CardContent className="p-6">
                    <span className="inline-flex rounded-xl bg-[#DC2626]/10 p-2.5 text-[#DC2626]">
                      <Icon className="h-5 w-5" />
                    </span>
                    <h3 className="mt-4 font-semibold">{feature.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{feature.body}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      <section id="roles" className="mx-auto max-w-7xl px-4 py-20 md:px-8">
        <div className="max-w-2xl">
          <p className="eyebrow">Built for every role</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight md:text-4xl">The right view, with the right permissions.</h2>
        </div>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {roles.map((role) => {
            const Icon = role.icon;
            return (
              <Card key={role.title}>
                <CardContent className="p-5">
                  <span className="inline-flex rounded-xl bg-[#0F172A] p-2.5 text-white dark:bg-white/10">
                    <Icon className="h-4 w-4" />
                  </span>
                  <h3 className="mt-4 text-sm font-semibold">{role.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{role.body}</p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      <section id="safety" className="border-y bg-navy text-white">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 md:px-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
          <div>
            <Badge tone="red" className="mb-4 normal-case tracking-normal">Safety & clinical boundaries</Badge>
            <h2 className="text-3xl font-bold tracking-tight md:text-4xl">Designed to support clinicians — never replace them.</h2>
            <p className="mt-4 text-sm leading-relaxed text-slate-300">
              Eligibility, testing and transfusion decisions require qualified healthcare professionals. LifeLink AI
              does not determine clinical eligibility, interpret test results, or guarantee inventory availability.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {[
              ["Facility verification", "Every request is tied to a verified facility."],
              ["No fabricated metrics", "Dashboards read live records or show an explicit empty state."],
              ["Consent controls", "Matching, contact sharing and data processing are separate consents."],
              ["Audit trail", "Sensitive actions are recorded with actor and context."],
              ["Transactional inventory", "Row locks and reservations prevent double allocation."],
              ["Human escalation", "Clinical or emergency questions are routed to professionals."],
            ].map(([title, body]) => (
              <div key={title} className="rounded-xl border border-white/10 bg-white/5 p-4">
                <p className="flex items-center gap-2 text-sm font-semibold">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" /> {title}
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-20 md:px-8">
        <Card className="overflow-hidden border-0 bg-gradient-to-br from-[#991B1B] via-[#B91C1C] to-[#DC2626] text-white shadow-premium">
          <CardContent className="flex flex-col items-start gap-6 p-8 md:flex-row md:items-center md:justify-between md:p-12">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.2em] text-white/70">Ready to help?</p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight">Join a verified blood coordination network.</h2>
              <p className="mt-2 max-w-xl text-sm text-white/80">
                Register as a donor, patient, volunteer or facility staff member. Your role and facility scope are
                enforced by the API.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-3">
              <Link href="/register">
                <Button size="lg" variant="secondary" className="bg-white text-[#991B1B] hover:bg-white/90">
                  Create account <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline" className="border-white/40 bg-transparent text-white hover:bg-white/10">
                  Sign in
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </section>

      <footer className="border-t bg-card/40">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-8 text-xs text-muted-foreground md:flex-row md:items-center md:justify-between md:px-8">
          <div className="flex items-center gap-3">
            <Brand compact />
            <span>© {new Date().getFullYear()} LifeLink AI. Coordination platform, not a medical provider.</span>
          </div>
          <div className="flex flex-wrap gap-4">
            <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> Tamil Nadu-first rollout</span>
            <a href="#safety" className="hover:text-foreground">Safety</a>
            <Link href="/login" className="hover:text-foreground">Sign in</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
