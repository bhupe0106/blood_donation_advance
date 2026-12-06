# Product requirements document (PRD)

- **Product:** LifeLink AI — Every Drop Connects a Life
- **Version:** 1.0 (implementation baseline)
- **Status:** Reference implementation; clinical/legal review required
- **Last updated:** 2026-12-06

## 1. Problem

Blood coordination is fragmented across phone calls, spreadsheets and chat
groups. Requesters cannot easily find verified facilities, facilities cannot
reach consenting nearby donors quickly, and inventory status is often stale.
This creates delays and duplicate outreach while exposing sensitive data.

## 2. Vision

A trustworthy coordination layer that:

- connects requesters to **verified** hospitals and blood banks;
- lets consenting donors receive relevant, radius-bounded invitations;
- gives facility staff one place to verify requests, match donors and manage
  appointments and inventory;
- provides transparent trust, audit and privacy controls;
- is honest about what it does not know.

## 3. Safety boundary (non-negotiable)

LifeLink AI:

- does **not** determine donor eligibility or clinical suitability;
- does **not** diagnose, treat, prescribe or guarantee blood availability;
- does **not** replace cross-matching, testing or emergency services;
- **does** require facility verification before donor invitations;
- **does** label synthetic demo and forecast data;
- **does** escalate emergency language to local emergency services.

## 4. Roles

| Role | Primary capabilities |
| --- | --- |
| Donor | Profile, consent, availability, invitations, appointments, camps, assistant |
| Patient / requester | Create/track requests, respond to updates, message facility |
| Volunteer | Create requests, coordinate assigned requests, camps, assistant |
| Hospital staff | Facility-scoped request verification, matching, appointments, donor directory |
| Blood bank staff | Facility-scoped inventory, reservations, requests, donor directory |
| Regional admin | Facility verification, moderation, support, risk review, regional analytics |
| Super admin | All of the above plus user/role management, audit logs, login attempts, data-subject requests |

Permissions are enforced by the backend. Frontend role checks are advisory.

## 5. Jobs to be done

### Donor

- As a donor, I can register, verify email/phone, set my blood group, location,
  availability, radius and consent, so I only receive relevant invitations.
- As a donor, I can accept or decline an invitation, book an appointment, and
  withdraw consent at any time.
- As a donor, I can see my donation history and milestones without exposing
  clinical conclusions.

### Requester / patient

- As a requester, I can create a request against a verified facility with an
  opaque hospital reference and track verification, matching and fulfilment.
- As a requester, I can see only my requests and communicate within a
  request-scoped conversation.

### Facility staff

- As hospital staff, I can verify or reject requests for my facility only.
- As facility staff, I can run explainable matching on a verified request and
  invite consenting donors.
- As blood bank staff, I can register, test, reserve and issue units atomically,
  with an immutable movement ledger.

### Administrator

- As a regional admin, I can verify facilities, review abuse/risk signals,
  answer support tickets and view regional analytics.
- As a super admin, I can manage users and roles, inspect audit logs and login
  attempts, and process data-subject requests.

## 6. Functional requirements

### 6.1 Accounts and access (FR-A)

- FR-A1 Self-service registration for donor, patient, volunteer only.
- FR-A2 Email verification; phone OTP for contact verification.
- FR-A3 JWT login with optional TOTP MFA; refresh rotation and revocation.
- FR-A4 Session listing and revocation.
- FR-A5 Password reset invalidates all sessions.
- FR-A6 Backend RBAC and facility scoping on every sensitive action.
- FR-A7 Super-admin user management: roles, suspend/reactivate.

### 6.2 Requests (FR-R)

- FR-R1 Create request for a verified hospital/blood bank.
- FR-R2 Opaque patient reference only; reject descriptions containing personal
  identifiers.
- FR-R3 State machine with explicit allowed transitions.
- FR-R4 Facility staff verify/reject; requesters cannot self-verify.
- FR-R5 Emergency requests require verification before invitations.
- FR-R6 Duplicate-request protection within 12 hours.
- FR-R7 SOS limits and risk signals; no automatic bans.
- FR-R8 Timeline, donor responses, coordinator assignment, fulfilment.

### 6.3 Matching (FR-M)

- FR-M1 Only verified, open requests with a geocoded facility can be matched.
- FR-M2 Hard clinical-compatibility, consent, availability, interval and radius
  filters.
- FR-M3 Deterministic weighted score with per-factor explanation.
- FR-M4 Store run/candidate records and audit events.
- FR-M5 Invitations only by facility staff, deduplicated, max 50 per batch.

### 6.4 Inventory (FR-I)

- FR-I1 Register units with component-specific shelf life.
- FR-I2 Record testing/processing state; failed testing quarantines.
- FR-I3 Reserve units under row locks; never double-reserve.
- FR-I4 Release, issue, discard and expire reservations.
- FR-I5 Append-only movement ledger; updates/deletes blocked.
- FR-I6 Summary counts are operational, not clinical suitability.

### 6.5 Appointments and camps (FR-C)

- FR-C1 30-minute slots with facility capacity (4) and donor overlap checks.
- FR-C2 Accept invitation before booking a request-linked appointment.
- FR-C3 Enforce 90-day donation interval at booking.
- FR-C4 Facility completes appointment and records donation.
- FR-C5 Camps: draft, submit, verify, publish, register, attend, cancel.
- FR-C6 Camp certificates for attendance.

### 6.6 Coordination (FR-N)

- FR-N1 In-app notifications with dedupe and preferences.
- FR-N2 Email delivery; push/SMS/WhatsApp adapters are recorded as skipped.
- FR-N3 Request-scoped conversations and authenticated WebSockets.
- FR-N4 Realtime request/notification events.

### 6.7 Assistant (FR-AI)

- FR-AI1 Emergency, clinical and off-topic safety gates.
- FR-AI2 Retrieval only from reviewed articles.
- FR-AI3 Citations and escalation flags.
- FR-AI4 English/Tamil UI; unsupported reply languages fall back safely.
- FR-AI5 Optional local LLM cannot decide eligibility or compatibility.

### 6.8 Trust and administration (FR-T)

- FR-T1 Immutable audit log for sensitive actions.
- FR-T2 Abuse reports and explainable risk signals; human review only.
- FR-T3 Support tickets with internal notes.
- FR-T4 Facility verification workflow and history.
- FR-T5 Data export and deletion requests; super-admin processing.
- FR-T6 Admin analytics from live database counts.

### 6.9 Analytics (FR-AN)

- FR-AN1 Role-specific live analytics with `data_source: live`.
- FR-AN2 Public stats read from the deployment database.
- FR-AN3 Forecast is explicitly synthetic and never presented as live.

## 7. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Security | Backend RBAC, JWT rotation, throttling, audit, no secrets in code |
| Privacy | Data minimisation, consent, masked contact by default |
| Reliability | Transactional inventory, idempotency support, health endpoint |
| Accessibility | Keyboard navigation, labels, focus states, contrast, reduced motion |
| Performance | Paginated lists, bounded matching, indexed queries |
| Localisation | English/Tamil UI and assistant; Hindi language field supported |
| Observability | JSON logs, request IDs, audit trail |
| Portability | SQLite dev fallback; PostgreSQL + PostGIS in deployment |

## 8. Success metrics (operational, not clinical claims)

- Time from verified request to first donor invitation.
- Invitation acceptance rate and appointment show rate.
- Request fulfilment rate and time-to-fulfilment.
- Inventory expiry and reservation conflicts.
- Notification delivery success rate.
- Support ticket first-response time.
- Risk signals reviewed within target SLA.
- No unauthorised cross-facility access in audit review.

These are product metrics; they do not establish clinical effectiveness.

## 9. Out of scope

- Clinical eligibility engines or automated donor rejection.
- Diagnosis, treatment, dosing or transfusion recommendations.
- Ambulance dispatch or emergency response.
- Real-time integration with hospital EHR/LIS or national registries.
- Payments, insurance or billing.
- Native mobile apps (PWA only).
- Production SMS/WhatsApp/push providers.
- Real demand forecasting.
- Regulatory certification.

## 10. Acceptance criteria

The baseline is acceptable when:

1. Backend checks, migrations and tests pass.
2. Frontend typecheck, lint, tests and production build pass.
3. A synthetic demo dataset can be seeded and all roles can sign in.
4. A request can move from draft → verification → matching → invitation →
   acceptance → appointment → fulfilment using real services.
5. Inventory reservation is atomic and double-reservation is rejected.
6. Unauthorised facility/role access is rejected server-side.
7. Emergency language in the assistant escalates with emergency numbers.
8. OpenAPI contract regenerates without drift.
9. No fake statistics, dead buttons or hardcoded production credentials.
10. Documentation clearly states clinical/legal review requirements.

## 11. Open questions / decisions needed

- Which jurisdiction's blood-safety rules and retention periods apply?
- Who is the named clinical safety officer and data protection officer?
- Which SMS/WhatsApp/push providers and DPA terms are approved?
- What facility identity-proofing standard is required for verification?
- What is the real inventory integration contract?
- Which languages are officially supported beyond English/Tamil?
