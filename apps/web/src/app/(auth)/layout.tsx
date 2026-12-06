"use client";

import { ArrowLeft, CheckCircle2, ShieldCheck } from "lucide-react";
import Link from "next/link";

import { Brand } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[0.95fr_1.05fr]">
      <aside className="relative hidden overflow-hidden bg-navy p-10 text-white lg:flex lg:flex-col">
        <div className="hero-glow absolute inset-0" />
        <div className="relative">
          <Brand />
        </div>
        <div className="relative mt-auto max-w-md">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-white/60">Every drop connects a life</p>
          <h1 className="mt-4 text-4xl font-bold leading-tight tracking-tight">
            Verified blood coordination, built around consent.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-300">
            Request verification, explainable matching, live inventory, appointments, camps and a bilingual assistant —
            in one accountable workspace.
          </p>
          <div className="mt-8 space-y-3">
            {[
              "Facility-verified emergency workflows",
              "Donor contact details protected until consent",
              "Sensitive actions written to an audit trail",
            ].map((item) => (
              <p key={item} className="flex items-start gap-2 text-sm text-slate-200">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" /> {item}
              </p>
            ))}
          </div>
          <div className="mt-10 flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 p-3 text-xs text-slate-300">
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
            LifeLink AI supports coordination only. It does not provide medical advice or emergency services.
          </div>
        </div>
      </aside>

      <main className="relative flex min-h-screen flex-col bg-background">
        <div className="flex items-center justify-between p-5">
          <div className="lg:hidden">
            <Brand />
          </div>
          <Link href="/" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-4 w-4" /> Home
          </Link>
          <ThemeToggle />
        </div>
        <div className="flex flex-1 items-center justify-center px-5 pb-12">
          <div className="w-full max-w-md animate-fade-up">{children}</div>
        </div>
      </main>
    </div>
  );
}
