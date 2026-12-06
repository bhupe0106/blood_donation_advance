import { type ClassValue, clsx } from "clsx";
import { format, formatDistanceToNow, parseISO } from "date-fns";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

type ListEnvelope<T> = { results?: T[] | null; count?: number };
type CountEnvelope<T> = { count?: number; results?: T[] | null };

export function unwrapList<T>(data: T[] | ListEnvelope<T> | null | undefined): T[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  return data.results ?? [];
}

export function unwrapCount<T>(data: T[] | CountEnvelope<T> | null | undefined): number {
  if (!data) return 0;
  if (Array.isArray(data)) return data.length;
  return data.count ?? data.results?.length ?? 0;
}

export function uniquify<T>(values: T[]): T[] {
  return Array.from(new Set(values));
}

export function parseDate(value?: string | null): Date | null {
  if (!value) return null;
  try {
    return parseISO(value);
  } catch {
    return null;
  }
}

export function formatDate(value?: string | null, fallback = "—"): string {
  const date = parseDate(value);
  return date ? format(date, "dd MMM yyyy") : fallback;
}

export function formatDateTime(value?: string | null, fallback = "—"): string {
  const date = parseDate(value);
  return date ? format(date, "dd MMM yyyy, HH:mm") : fallback;
}

export function timeAgo(value?: string | null): string {
  const date = parseDate(value);
  return date ? formatDistanceToNow(date, { addSuffix: true }) : "—";
}

export function initials(name?: string | null): string {
  if (!name) return "LL";
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

export function titleCase(value?: string | null): string {
  if (!value) return "";
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function formatNumber(value?: number | null): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-IN").format(value);
}

export function todayISO(): string {
  return format(new Date(), "yyyy-MM-dd");
}

export function addDaysISO(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return format(date, "yyyy-MM-dd");
}

export const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export const COMPONENTS = [
  { value: "rbc", label: "Red blood cells" },
  { value: "plasma", label: "Plasma" },
  { value: "platelets", label: "Platelets" },
  { value: "whole_blood", label: "Whole blood" },
] as const;

export function componentLabel(value?: string | null): string {
  return COMPONENTS.find((item) => item.value === value)?.label ?? titleCase(value);
}

export const REQUEST_STATUSES = [
  "draft",
  "submitted",
  "pending_verification",
  "verified",
  "donors_contacted",
  "partial",
  "fulfilled",
  "cancelled",
  "expired",
  "rejected",
] as const;

export function statusTone(status?: string | null): "red" | "amber" | "green" | "blue" | "slate" | "violet" {
  switch (status) {
    case "critical":
    case "rejected":
    case "expired":
    case "failed":
    case "cancelled":
      return "red";
    case "urgent":
    case "pending":
    case "pending_verification":
    case "submitted":
    case "quarantined":
      return "amber";
    case "verified":
    case "fulfilled":
    case "completed":
    case "published":
    case "passed":
    case "sent":
      return "green";
    case "donors_contacted":
    case "partial":
    case "scheduled":
    case "confirmed":
    case "issued":
      return "blue";
    case "reserved":
    case "checked_in":
      return "violet";
    default:
      return "slate";
  }
}

export function urgencyLabel(urgency: string): string {
  if (urgency === "critical") return "Critical";
  if (urgency === "urgent") return "Urgent";
  return "Routine";
}
