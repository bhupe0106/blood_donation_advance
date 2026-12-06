import { Badge } from "@/components/ui/primitives";
import { statusTone, titleCase } from "@/lib/utils";

export function StatusBadge({ status }: { status?: string | null }) {
  if (!status) return <Badge tone="slate">Unknown</Badge>;
  return <Badge tone={statusTone(status)}>{titleCase(status)}</Badge>;
}

export function UrgencyBadge({ urgency }: { urgency?: string | null }) {
  if (!urgency) return null;
  const tone = urgency === "critical" ? "red" : urgency === "urgent" ? "amber" : "slate";
  return <Badge tone={tone}>{titleCase(urgency)}</Badge>;
}

export function VerificationBadge({ status }: { status?: string | null }) {
  if (!status) return null;
  const tone = status === "verified" ? "green" : status === "rejected" ? "red" : "amber";
  return <Badge tone={tone}>{titleCase(status)}</Badge>;
}

export function BloodGroupBadge({ group }: { group: string }) {
  return (
    <span className="inline-flex h-8 min-w-8 items-center justify-center rounded-lg bg-[#DC2626]/10 px-1.5 text-sm font-bold text-[#B91C1C] dark:text-red-300">
      {group}
    </span>
  );
}

export function EmergencyBadge() {
  return <Badge tone="red">Emergency</Badge>;
}
