# Threat model

> This is a working threat model for a blood-coordination platform handling
> personal and health-adjacent data. It is not a completed security assessment.
> A professional penetration test and privacy review are required before
> production use.

## 1. Assets

| Asset | Why it matters |
| --- | --- |
| Donor identity and contact data | Personal data; enables harassment or doxxing if leaked |
| Donor location | Sensitive; could reveal home/work patterns |
| Screening answers and clinical notes | Health data; high sensitivity |
| Blood request details | Can identify patients indirectly |
| Inventory records | Operational integrity; mis-issue is safety-critical |
| Credentials, tokens, MFA secrets | Account takeover |
| Audit logs | Non-repudiation and incident response |
| Matching results | Could be abused to pressure donors |

## 2. Actors

- Anonymous internet users.
- Registered donors, patients/requesters, volunteers.
- Facility staff (hospital, blood bank) with facility scope.
- Regional/super administrators.
- Malicious or compromised insiders.
- Automated scanners and credential stuffers.
- (Out of scope) nation-state adversaries and physical attacks.

## 3. Trust boundaries

1. Browser ↔ API (TLS in production).
2. API ↔ database/cache/broker.
3. API ↔ external providers (email, SMS, push, optional LLM).
4. Facility staff ↔ facility data (enforced by membership).
5. Authenticated WebSocket ↔ channel groups.

## 4. Key threats and controls

### T1 — Account takeover

- **Threat:** credential stuffing, password spraying, stolen tokens.
- **Controls:** scoped login throttle, per-email/IP failure counting with
  temporary lockout, 10-character password policy, optional TOTP MFA, short
  access tokens, refresh rotation + blacklist, session revocation, audit logs.
- **Residual:** no WebAuthn; no breach-password check beyond Django's common
  list; users may reuse passwords.

### T2 — Token theft (XSS / device compromise)

- **Threat:** attacker reads tokens and impersonates the user.
- **Controls:** access token kept in memory (not `localStorage`); refresh token
  httpOnly and path-scoped; rotation makes replay detectable; short access
  lifetime; strict `nosniff`, `X-Frame-Options: DENY`, referrer policy.
- **Residual:** XSS in the SPA remains the primary risk; CSP is not yet enforced
  in Next.js, and a compromised device can still act as the user.

### T3 — Broken access control / IDOR

- **Threat:** a user reads another user's request, donor profile or inventory.
- **Controls:** backend permission classes, service-level ownership checks,
  facility membership scoping, query filtering, object lookups scoped by user.
- **Tests:** cross-facility denial and owner-only access are covered by pytest.
- **Residual:** new endpoints must consistently apply the same checks; code
  review is required.

### T4 — Privilege escalation

- **Threat:** self-assigning admin or staff roles.
- **Controls:** only three roles are self-selectable; role changes are
  super-admin only; `is_superuser` is not user-writable via the API; facility
  staff management requires a manager; all changes audited.
- **Residual:** a compromised super-admin account is catastrophic; require MFA
  and least-privilege operationally.

### T5 — Data exfiltration via directory or matching

- **Threat:** scraping donor contact data.
- **Controls:** contact details masked by default; donors listed only to staff;
  matching requires consent and a verified request; results are radius-bounded
  and limited; access is audited.
- **Residual:** a malicious staff account could still harvest data over time;
  monitor access patterns and enforce organisational policy.

### T6 — Clinical misinformation

- **Threat:** the assistant or UI implies eligibility or treatment advice.
- **Controls:** safety gates (emergency/clinical/off-topic), retrieval only from
  reviewed articles, no LLM for decisions, explicit disclaimers, synthetic-data
  labels, tests for refusal and escalation.
- **Residual:** reviewed content can still be wrong; clinical governance is
  required.

### T7 — Inventory integrity

- **Threat:** double reservation, issue of untested/expired units, ledger
  tampering.
- **Controls:** row locks, transactional reservation, partial unique constraint,
  availability requires passed testing and in-storage and unexpired status,
  append-only movements, audit.
- **Residual:** staff can still record incorrect source data; reconciliation is
  an operational control.

### T8 — Notification abuse / spam

- **Threat:** mass invitations or messages harass donors.
- **Controls:** invitation caps, dedupe keys, SOS limits, risk signals, abuse
  reports, consent, quiet hours.
- **Residual:** no hard rate limit per donor across requests beyond the
  invitation window and signal review; monitor.

### T9 — Injection and unsafe input

- **Threat:** SQL/command/template injection.
- **Controls:** Django ORM parameterization; no raw SQL except the vendor-guarded
  PostGIS migration; DRF serializers validate input; patient identifiers
  screened in request descriptions.
- **Residual:** future raw SQL or file handling must be reviewed.

### T10 — CSRF

- **Threat:** cross-site requests using cookies.
- **Controls:** refresh cookie is httpOnly, `SameSite=Lax`, path-scoped to auth,
  and only used for refresh/rotation. Session auth (Django admin) uses CSRF
  tokens. CORS allowlist with credentials.
- **Residual:** `SameSite=Lax` permits top-level GET navigation; keep state
  changes on POST.

### T11 — SSRF and unsafe outbound calls

- **Threat:** the optional LLM or provider URLs used to reach internal services.
- **Controls:** LLM disabled by default, operator-configured base URL, short
  timeout, no user-supplied URLs fetched.
- **Residual:** misconfigured base URL could reach internal hosts; restrict
  egress.

### T12 — Denial of service

- **Threat:** expensive matching/forecast/assistant calls.
- **Controls:** throttles, bounded candidate count, bounded radius, pagination,
  request time limits, no unbounded list endpoints.
- **Residual:** no WAF or CDN-level protection in the reference stack.

### T13 — Supply chain

- **Threat:** malicious dependency.
- **Controls:** pinned major/minor ranges, lockfile for npm, CI installs from
  lockfiles.
- **Residual:** no SBOM, image scanning or automated dependency alerts yet.

### T14 — Insider and audit gaps

- **Threat:** staff misuse or repudiation.
- **Controls:** append-only audit log, request IDs, IP capture, admin action
  logging, login attempts.
- **Residual:** audit logs are in the same database; ship them to immutable
  storage in production.

### T15 — Secret leakage

- **Threat:** secrets in code or images.
- **Controls:** `.env` ignored, `.env.example` placeholders only, production
  refuses default secret, no credentials in source.
- **Residual:** env-file secrets are visible to the host; use a secrets manager.

## 5. Abuse and risk signals

- SOS frequency, duplicate requests and report volume generate explainable
  `RiskSignal` rows.
- Signals require human review; there is **no automatic ban**.
- Abuse reports are triaged by admins; outcomes are recorded.

## 6. Logging and detection

- JSON logs in production; request ID middleware.
- Login successes/failures, admin actions, verification, matching, inventory and
  data-subject actions are audited.
- Recommended alerts: spikes in failed logins, cross-facility 403s, mass
  invitations, unusual data exports, audit write failures.

## 7. Residual risks (accepted for the reference build)

- No enforced Content-Security-Policy in the Next.js app.
- Audit data stored with application data.
- No WebAuthn or hardware-key MFA.
- No automated secret scanning or SBOM in CI.
- Optional local LLM is trusted infrastructure when enabled.
- Compose stack and TLS termination are unverified here.

## 8. Review cadence

Revisit this model before each phase in `docs/product/roadmap.md`, after any
security incident, and whenever a new external integration or data category is
added.
