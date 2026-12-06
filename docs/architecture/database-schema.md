# Database schema

The schema is defined by Django models under `apps/api/modules/*/models.py`.
Primary keys are UUIDs for domain tables; `LoginAttempt` intentionally uses a
big integer because it is high-volume and non-relational. All timestamps are
timezone-aware (`USE_TZ=True`, default `Asia/Kolkata`).

> This is a reference schema. Review it against your local retention and
> clinical-record requirements before production use.

## Entity relationship (textual)

```
Role ──< UserRole >── User ──< UserSession
                        │        └──< VerificationToken
                        │        └──< PhoneOTP
                        │        └──< Notification ──< NotificationDelivery
                        │        └──< NotificationPreference
                        │        └──< PushSubscription
                        │        └──< AuditLog
                        │        └──< SupportTicket ──< TicketEvent
                        │        └──< DonorProfile
                        │                 ├──< DonorConsent
                        │                 ├──< ScreeningRecord
                        │                 ├──< DonationRecord
                        │                 ├──< Appointment
                        │                 └──< CampRegistration
                        └──< BloodRequest ──< RequestEvent
                                          ├──< DonorResponse
                                          ├──< MatchingRun ──< MatchingCandidate
                                          ├──< StockReservation
                                          ├──< Appointment
                                          └──1 Conversation ──< Message

Facility ──< FacilityStaff >── User
Facility ──< FacilityVerification
Facility ──< BloodUnit ──< InventoryMovement
Facility ──< DonationCamp ──< CampRegistration

RiskSignal / AbuseReport ──> User, BloodRequest
ForecastSnapshot (standalone)
KnowledgeArticle, AssistantSession ──< AssistantMessage
IdempotencyKey (standalone, per user)
```

## Tables

### accounts

| Table | Purpose | Key fields / constraints |
| --- | --- | --- |
| `accounts_role` | Role catalog | `slug` unique; `is_privileged` |
| `accounts_user` | Custom user | `email` unique, `is_suspended`, `mfa_secret`, `preferred_language`, M2M `roles` |
| `accounts_userrole` | Explicit role assignment | unique per user+role |
| `accounts_verificationtoken` | Email/password-reset tokens | `token_hash`, `purpose`, `expires_at`, `used_at` |
| `accounts_phoneotp` | Phone OTP | `code_hash`, `attempts`, `expires_at`, `consumed_at` |
| `accounts_usersession` | Refresh sessions | `jti` unique, `revoked_at`, `expires_at` |
| `accounts_loginattempt` | Login audit | `email`, `ip_address`, `successful`, indexed time |

Roles seeded on migrate: `donor`, `patient`, `volunteer`, `hospital_staff`,
`blood_bank_staff`, `regional_admin`, `super_admin`.

### donors

| Table | Purpose | Key fields / constraints |
| --- | --- | --- |
| `donors_donorprofile` | Donor record | one per user; `blood_group`, `latitude/longitude`, `donation_radius_km`, `matching_consent`, `contact_sharing_consent`, `is_available`, `last_donation_date`, `verification_status`, `deactivated_at` |
| `donors_donorconsent` | Consent history | `consent_type`, `version`, `granted`, `granted_at`, `revoked_at`, `ip_address` |
| `donors_screeningrecord` | Self-screen | `answers` JSON, `outcome` (`no_flags_reported`/`flags_reported`), private notes, recorder |
| `donors_donationrecord` | Donation history | facility, optional appointment/request, component, units, `donated_at`, status |
| `donors_datasubjectrequest` | Export/deletion | `request_type`, `status`, `resolution_notes`, processor |

On PostgreSQL the optional migration `donors/0002_postgis_location.py` adds a
`geography(Point,4326)` column and GIST index kept in sync by a trigger. On
SQLite this migration is a no-op and matching uses Haversine.

### facilities

| Table | Purpose | Key fields |
| --- | --- | --- |
| `facilities_facility` | Hospital / blood bank | `registration_number` unique, type, address, coordinates, `verification_status`, `verified_by`, `is_active` |
| `facilities_facilitystaff` | Membership | unique facility+user; `staff_role` (`manager`/`technician`/`donor_coordinator`/`volunteer_lead`), `is_active` |
| `facilities_facilityverification` | Verification history | `status`, `notes`, `documents_reference`, reviewer |

### blood_requests

| Table | Purpose | Key fields / constraints |
| --- | --- | --- |
| `blood_requests_bloodrequest` | Request | `request_code` unique, requester, facility, `patient_reference`, component, blood group, units required/fulfilled, urgency, status, `verification_status`, `verified_by`, `expires_at` |
| `blood_requests_requestevent` | Immutable timeline | `event_type`, actor, message, metadata |
| `blood_requests_donorresponse` | Donor reply | unique per request+donor; status, optional match, note |

Status values: `draft`, `submitted`, `pending_verification`, `verified`,
`matching_in_progress`, `donors_contacted`, `partial`, `fulfilled`, `cancelled`,
`expired`, `rejected`.

### matching

| Table | Purpose | Key fields |
| --- | --- | --- |
| `matching_matchingrun` | One scoring run | `algorithm_version`, radius, candidate count, parameters JSON, status |
| `matching_matchingcandidate` | Scored candidate | unique per run+donor; distance, score, rank, explanation JSON, `notified_at` |

### inventory

| Table | Purpose | Key fields / constraints |
| --- | --- | --- |
| `inventory_bloodunit` | Unit | `unit_code` unique; component, group, collection/expiry dates; processing/testing/storage/reservation status; traceability |
| `inventory_inventorymovement` | Append-only ledger | movement type, from/to status, actor, reason, metadata; updates/deletes blocked |
| `inventory_stockreservation` | Reservation | partial unique constraint: one `active` reservation per unit; expiry |

Constraints: `expiry_date >= collection_date`; active reservation uniqueness.

Component shelf life defaults: whole blood 35, RBC 42, platelets 5, plasma 365
days.

### appointments and camps

| Table | Purpose | Key fields / constraints |
| --- | --- | --- |
| `appointments_appointment` | Donation slot | donor, facility, optional request, `scheduled_at`, duration, status, `rescheduled_from` |
| `donation_camps_donationcamp` | Camp | organizer facility, location, start/end, capacity, status, verification |
| `donation_camps_campregistration` | Registration | unique camp+donor; status; `certificate_code` unique |

Appointment states: `scheduled`, `confirmed`, `checked_in`, `completed`,
`cancelled`, `no_show`, `rescheduled`. Slot capacity is 4 per 30-minute slot.

### coordination

| Table | Purpose | Key fields |
| --- | --- | --- |
| `notifications_notification` | In-app notification | type, title, body, data JSON, priority, `is_read`, `dedupe_key` |
| `notifications_notificationdelivery` | Per-channel delivery | channel, status, attempts, provider, error |
| `notifications_notificationpreference` | Per-type/channel prefs | enabled, quiet hours |
| `notifications_pushsubscription` | Web push subscription | endpoint, keys, active |
| `messaging_conversation` | One per request | request, participants M2M |
| `messaging_message` | Message | sender, body, read_by M2M |

### assistant and analytics

| Table | Purpose | Key fields |
| --- | --- | --- |
| `ai_assistant_knowledgearticle` | Reviewed content | unique slug+language, category, sources, `reviewed`, `reviewed_by` |
| `ai_assistant_assistantsession` | Conversation | user, language |
| `ai_assistant_assistantmessage` | Turn | role, content, sources JSON, `escalation` |
| `analytics_forecastsnapshot` | Forecast output | region, component, horizon, model version, metrics/series/summary JSON, `is_synthetic` |

### security and support

| Table | Purpose | Key fields |
| --- | --- | --- |
| `security_auditlog` | Append-only audit | actor, action, entity, metadata, IP, request ID |
| `security_risksignal` | Explainable risk | type, severity, score, status, explanation JSON, reviewer |
| `security_abusereport` | Abuse report | reporter, reported user, request, category, status |
| `support_supportticket` | Ticket | `code` unique, subject, category, status, priority, assignee |
| `support_ticketevent` | Thread | actor, message, `is_internal` |

### idempotency

| Table | Purpose | Key fields |
| --- | --- | --- |
| `common_idempotencykey` | Replayable responses | user, endpoint, key, request hash, response status/body, expiry |

## Indexing notes

- Inventory: composite index on facility/component/group/storage status and
  facility/expiry; reservations indexed by status/expiry.
- Requests: status and expiry indexed; donor responses unique per request+donor.
- Donor geo: bounding-box query on lat/long in SQLite; GIST geography index on
  PostgreSQL.
- Audit: ordered by creation; request ID stored for correlation.

## Migrations

- Standard Django migrations per app.
- `donors/0002_postgis_location.py` is vendor-aware (no-op on SQLite).
- Run `python manage.py makemigrations --check --dry-run` in CI to prevent drift.
