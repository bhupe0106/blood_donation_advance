# Privacy and data protection

> This document describes how the reference implementation handles personal
> data. It is not legal advice and does not establish compliance with any
> specific regulation (for example GDPR, India's DPDP Act, HIPAA). A qualified
> privacy officer and local counsel must review the deployed system.

## 1. Data categories

| Category | Examples | Sensitivity | Where stored |
| --- | --- | --- | --- |
| Account | Email, full name, phone, roles, language | Personal | `accounts_user` |
| Authentication | Password hash, MFA secret, session metadata | Secret | `accounts_user`, `accounts_usersession` |
| Donor profile | Blood group, DOB, address, city, coordinates, availability, radius | Personal + location | `donors_donorprofile` |
| Consent | Consent type, version, grant/revoke timestamps, IP | Personal | `donors_donorconsent` |
| Screening | Questionnaire answers, flag outcome, private notes | Health | `donors_screeningrecord` |
| Donations | Facility, component, date, status | Health-adjacent | `donors_donationrecord` |
| Requests | Opaque patient reference, component, units, urgency, description | Health-adjacent | `blood_requests_bloodrequest` |
| Matching | Candidate scores, distance, explanation | Personal | `matching_*` |
| Inventory | Unit status, traceability | Operational | `inventory_*` |
| Coordination | Messages, notifications, delivery metadata | Personal | `messaging_*`, `notifications_*` |
| Security | Audit logs, risk signals, abuse reports, login attempts | Sensitive | `security_*`, `accounts_loginattempt` |
| Support | Tickets and internal notes | Personal | `support_*` |
| Assistant | Questions answered, citations, escalation flag | Personal | `ai_assistant_*` |

## 2. Lawful basis and consent (to be confirmed)

The product assumes:

- **Contract / service delivery** for account and request handling.
- **Explicit consent** for donor matching and contact sharing, captured
  separately and versioned.
- **Legitimate interest / safety** for abuse prevention and audit.
- **Legal obligation** for records that must be retained.

Before launch, map each data category to a lawful basis in the target
jurisdiction and update consent copy accordingly.

## 3. Consent model

- `matching_consent` — required for a donor to be matched and invited.
- `contact_sharing_consent` — separate; controls whether contact details may be
  shared with a facility.
- `DonorConsent` rows record type, version, granted/revoked timestamps and IP.
- Withdrawing consent takes effect immediately for future matching; it does not
  rewrite historical audit records.
- Consent text changes require a new version string and re-consent where
  required.

## 4. Data minimisation

- Requesters supply an **opaque patient reference**, not a name; the API rejects
  descriptions that look like personal identifiers.
- Donor contact details are masked in staff-facing lists by default.
- Screening notes are private to clinical staff.
- Matching returns only ranking data and explanation, not raw clinical data.
- The assistant is not sent patient records; it retrieves public reviewed
  articles.

## 5. Access control

- Donors see their own profile and invitations.
- Requesters see their own requests and conversations.
- Facility staff see only their facilities' data.
- Admins see platform data but actions are audited.
- Super-admin access to audit logs, login attempts and data-subject requests is
  restricted and logged.

## 6. Retention (recommended baseline)

| Data | Suggested retention | Notes |
| --- | --- | --- |
| Active account | While active | Delete/anonymise on verified request |
| Donor profile | Until withdrawal + legal retention | Some donation records may be retained |
| Screening/clinical notes | Per local medical-record law | Often multi-year |
| Requests | Operational period + audit retention | Anonymise patient reference |
| Audit logs | 1–3 years (or legal minimum) | Immutable; ship externally |
| Login attempts | 90 days | Security monitoring |
| Notifications | 90–180 days | Purge job provided |
| Sessions | Until expiry/revocation | Short-lived |
| Assistant sessions | 90 days | Contains user questions |
| Support tickets | 1–2 years | May contain personal data |

`manage.py purge_expired` is available for scheduled cleanup; extend it to match
your retention policy. Consult counsel before deleting records that may be
subject to mandatory retention.

## 7. Data-subject rights

Implemented flows:

- **Access/portability:** `GET /donors/me/export/` returns the donor's own data.
- **Erasure:** `POST /donors/me/deletion-request/` creates a
  `DataSubjectRequest`; a super admin processes it with resolution notes.
- **Rectification:** `PATCH /donors/me/` and `PATCH /auth/me/`.
- **Consent withdrawal:** `POST /donors/me/consent/`.
- **Objection/restriction:** handled operationally via support tickets.

Deletion is **not** an immediate hard delete: legal retention, audit integrity
and safety obligations may require retaining some records. The processing
workflow records the decision and rationale.

## 8. Security measures relevant to privacy

- TLS in production; secure cookies; HSTS.
- Password hashing (Django default PBKDF2) and optional TOTP MFA.
- Role-based access and facility scoping.
- Append-only audit logging with request correlation.
- Rate limiting and login lockout.
- No sensitive data in logs by design; review logging before enabling verbose
  modes.

## 9. Third parties

| Integration | Data shared | Status |
| --- | --- | --- |
| Email (SMTP) | Email address, message content | Console backend by default; configure real relay |
| SMS/OTP | Phone number, code | Mock provider by default |
| WhatsApp | Phone number, message | Disabled; no adapter |
| Push | Subscription endpoint/keys | Disabled; no VAPID adapter |
| Optional LLM | Retrieved public passages + question | Disabled by default; never send patient data |

Each third party requires a data-processing agreement, a security review and a
documented transfer mechanism before production use.

## 10. Breach response (outline)

1. Contain: revoke sessions, rotate secrets, disable affected integration.
2. Assess: scope, data categories, affected users, legal thresholds.
3. Notify: follow jurisdictional timelines; involve counsel and the DPO.
4. Remediate: fix root cause, add tests, update threat model.
5. Record: preserve audit logs and an incident report.

## 11. Open items

- Confirm the applicable legal regime(s) and retention periods.
- Draft jurisdiction-specific privacy notice and consent text.
- Appoint a data protection officer and define the request SLA.
- Confirm cross-border transfer mechanisms for any cloud provider.
- Decide whether screening data is "health data" under local law and apply the
  corresponding controls.
- Encrypt sensitive columns at rest or rely on disk encryption (currently the
  latter is assumed).
