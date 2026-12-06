export type Role =
  | "donor"
  | "patient"
  | "hospital_staff"
  | "blood_bank_staff"
  | "volunteer"
  | "regional_admin"
  | "super_admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  roles: Role[];
  primary_role: Role;
  is_email_verified: boolean;
  is_phone_verified: boolean;
  is_suspended: boolean;
  preferred_language: "en" | "ta" | "hi";
  mfa_enabled: boolean;
  date_joined: string;
}

export interface PublicUser {
  id: string;
  full_name: string;
  primary_role: Role;
}

export interface Facility {
  id: string;
  name: string;
  registration_number?: string;
  facility_type: "hospital" | "blood_bank" | "camp_organiser" | "diagnostic_centre";
  description?: string;
  address_line: string;
  city: string;
  state: string;
  pincode: string;
  latitude: string;
  longitude: string;
  phone: string;
  email?: string;
  website?: string;
  operating_hours: string;
  verification_status: "pending" | "verified" | "rejected" | "suspended";
  is_verified?: boolean;
  is_active?: boolean;
  staff_count?: number;
  created_at?: string;
}

export type RequestStatus =
  | "draft"
  | "submitted"
  | "pending_verification"
  | "verified"
  | "donors_contacted"
  | "partial"
  | "fulfilled"
  | "cancelled"
  | "expired"
  | "rejected";

export type Component = "rbc" | "plasma" | "platelets" | "whole_blood";
export type Urgency = "routine" | "urgent" | "critical";

export interface BloodRequest {
  id: string;
  request_code: string;
  requester?: PublicUser;
  facility: Facility;
  facility_name?: string;
  facility_city?: string;
  patient_reference: string;
  component: Component;
  blood_group: string;
  units_required: number;
  units_fulfilled: number;
  units_remaining: number;
  required_by: string;
  urgency: Urgency;
  status: RequestStatus;
  description: string;
  is_emergency: boolean;
  verification_status: "pending" | "verified" | "rejected";
  verified_by?: PublicUser | null;
  verified_at?: string | null;
  rejection_reason?: string;
  assigned_coordinator?: PublicUser | null;
  expires_at?: string;
  last_broadcast_at?: string;
  broadcast_count?: number;
  is_open?: boolean;
  can_verify?: boolean;
  events?: RequestEvent[];
  responses?: DonorResponse[];
  created_at: string;
  updated_at: string;
}

export interface RequestEvent {
  id: string;
  event_type: string;
  actor: PublicUser | null;
  message: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DonorResponse {
  id: string;
  donor?: { id: string; display_name: string; blood_group: string; city: string };
  donor_name?: string;
  status: string;
  note?: string;
  created_at: string;
}

export interface MatchingCandidate {
  id: string;
  donor_id: string;
  display_name: string;
  blood_group: string;
  city: string;
  distance_km: number | null;
  score: number;
  rank: number;
  explanation: Record<string, unknown> | string;
  contact_verified: boolean;
  available: boolean;
  notified_at: string | null;
}

export interface MatchingRun {
  id: string;
  request: string;
  algorithm: string;
  status: string;
  radius_km: number;
  candidate_count: number;
  parameters: Record<string, unknown>;
  created_at: string;
  candidates: MatchingCandidate[];
}

export interface DonorProfile {
  id: string;
  user: User;
  display_name: string;
  date_of_birth: string | null;
  age: number | null;
  blood_group: string;
  gender: string;
  address_line: string;
  city: string;
  state: string;
  pincode: string;
  latitude: string | null;
  longitude: string | null;
  donation_radius_km: number;
  is_available: boolean;
  last_donation_date: string | null;
  total_donations: number;
  matching_consent: boolean;
  contact_sharing_consent: boolean;
  verification_status: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  is_profile_complete: boolean;
  completion_score: number;
  current_consents: Record<string, boolean>;
  created_at: string;
}

export interface Appointment {
  id: string;
  donor_id: string;
  donor_name: string;
  donor_blood_group: string;
  facility: Facility;
  request: string | null;
  request_code: string | null;
  scheduled_at: string;
  duration_minutes: number;
  timezone_name: string;
  status: "scheduled" | "confirmed" | "checked_in" | "completed" | "cancelled" | "rescheduled" | "no_show";
  cancellation_reason: string;
  reminder_sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Slot {
  scheduled_at?: string;
  start: string;
  end?: string;
  available?: boolean;
  remaining?: number;
  capacity?: number;
}

export interface BloodUnit {
  id: string;
  unit_code: string;
  facility: string;
  component: Component;
  blood_group: string;
  collection_date: string;
  expiry_date: string;
  processing_status: string;
  testing_status: string;
  storage_status: string;
  reservation_status: string;
  current_location: string;
  traceability_reference: string;
  notes: string;
  is_expired: boolean;
  days_to_expiry: number;
  is_operationally_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface StockReservation {
  id: string;
  unit: BloodUnit;
  request: string;
  request_code: string;
  status: string;
  expires_at: string;
  released_at: string | null;
  note: string;
  created_at: string;
}

export interface Camp {
  id: string;
  organizer: string;
  organizer_name: string;
  name: string;
  description: string;
  address_line: string;
  city: string;
  state: string;
  pincode: string;
  latitude: string;
  longitude: string;
  starts_at: string;
  ends_at: string;
  capacity: number;
  status: string;
  registered_count: number;
  remaining_capacity: number;
  my_registration: { id: string; status: string; certificate_code: string } | null;
  created_at: string;
}

export interface Notification {
  id: string;
  notification_type: string;
  title: string;
  body: string;
  data: Record<string, unknown>;
  priority: "low" | "normal" | "high" | "critical";
  is_read: boolean;
  created_at: string;
}

export interface Conversation {
  id: string;
  request: string;
  request_code: string;
  facility_name: string;
  request_status: string;
  unread_count: number;
  last_message: { id: string; body: string; sender: string; created_at: string } | null;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation: string;
  sender: PublicUser;
  body: string;
  is_read: boolean;
  created_at: string;
}

export interface AssistantMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Array<{ title?: string; source_title?: string; url?: string; source_url?: string }> | null;
  escalation: boolean | null;
  created_at: string;
}

export interface AssistantSession {
  id: string;
  language: string;
  created_at: string;
  updated_at: string;
}

export interface FAQ {
  id: string;
  slug: string;
  language: string;
  title: string;
  category: string;
  summary: string;
  content: string;
  source_title: string;
  source_url: string;
  reviewed: boolean;
}

export interface SupportTicket {
  id: string;
  code: string;
  user_email: string;
  subject: string;
  category: string;
  description: string;
  status: string;
  priority: string;
  created_at: string;
  updated_at: string;
  events: Array<{ id: string; actor_name: string; message: string; is_internal: boolean; created_at: string }>;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface PublicStats {
  verified_facilities: number;
  consenting_donors: number;
  verified_requests: number;
  fulfilled_requests: number;
  upcoming_camps: number;
  data_source: string;
  note: string;
  generated_at: string;
}

export interface ForecastSnapshot {
  available: boolean;
  message?: string;
  id?: string;
  region?: string;
  component?: string;
  horizon_days?: number;
  model_version?: string;
  trained_until?: string;
  generated_at?: string;
  metrics?: Record<string, number>;
  series?: Array<Record<string, string | number>>;
  summary?: Record<string, unknown>;
  is_synthetic?: boolean;
  notes?: string;
  disclaimer?: string;
}
