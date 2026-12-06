# Roadmap

This roadmap separates what is implemented today from what a real deployment
would need. It is sequenced by risk, not by feature excitement. Dates are
intentionally omitted; each phase ends with an explicit exit criterion.

## Phase 0 — Baseline (implemented)

Delivered in this repository:

- Django/DRF API with 15 domain modules, JWT + refresh-cookie auth, TOTP MFA,
  session management, RBAC and facility scoping.
- Donor, facility, request, matching, inventory, appointment, camp, messaging,
  notification, assistant, analytics, security and support domains.
- Next.js App Router frontend with role-aware navigation, dark mode, PWA shell,
  Leaflet maps, charts, and all listed pages.
- Explainable matching (`rules-1.1.0`), synthetic-labelled forecasting,
  retrieval assistant with safety gates.
- Seed/demo tooling, OpenAPI contract, CI workflow, reference container stack.
- This documentation set.

**Exit criterion:** backend and frontend checks pass; demo journey works; no
fabricated clinical claims. (See `docs/operations/progress.md`.)

## Phase 1 — Hardening for a pilot (next)

Goal: make a single-region, single-tenant pilot safe to operate with real staff.

1. **Clinical sign-off** — close every item in
   `docs/product/clinical-checklist.md`.
2. **Identity and facility proofing** — documented verification standard,
   evidence storage, reviewer checklist.
3. **Real providers** — SMTP, SMS/OTP and (optionally) WhatsApp adapters with
   delivery receipts and retry/backoff.
4. **Observability** — structured logs shipped to a collector, request-ID
   tracing, error tracking, uptime and latency alerts, audit-log monitoring.
5. **Backups and DR** — automated PostgreSQL backups, tested restore, media
   backup, documented RPO/RTO.
6. **Security review** — external penetration test, dependency scanning, secret
   scanning, rate-limit tuning.
7. **Accessibility audit** — WCAG 2.1 AA review with real assistive technology.
8. **Operations runbooks** — incident, abuse, data-subject request and
   break-glass procedures.
9. **Pilot metrics** — instrument the success metrics from the PRD.

**Exit criterion:** signed clinical review, passing external security test,
verified restore drill, and a staffed on-call rota.

## Phase 2 — Production integrations

1. **Inventory integration** — read/write contract with hospital blood-bank
   systems (HL7 v2 / FHIR where available); idempotent sync; reconciliation.
2. **Identity** — organisation SSO for staff, verified facility domains.
3. **Notifications** — production push (VAPID), SMS and WhatsApp with templated,
   consented messages and opt-out handling.
4. **Object storage** — S3-compatible storage for documents/media with
   encryption and lifecycle rules.
5. **Secrets management** — vault/KMS, rotation, no secrets in env files.
6. **Horizontal scale** — stateless API replicas, Redis-backed channels/cache,
   read replica for analytics, background worker autoscaling.

**Exit criterion:** integration tests against a staging hospital sandbox and a
load test at expected peak.

## Phase 3 — Real analytics and forecasting

1. Governed historical demand dataset with data-quality controls.
2. Time-series cross-validation, baseline comparison, drift monitoring.
3. Human-in-the-loop review of forecasts before operational use.
4. Replace the synthetic label only when the validated model is in production.
5. Regional dashboards with export and role-scoped access.

**Exit criterion:** model validated and approved by medical operations; the
synthetic warning is removed only for the validated model.

## Phase 4 — Scale and ecosystem

1. Multi-region / multi-tenant isolation review.
2. Public API and partner onboarding with scoped credentials.
3. Native mobile apps if PWA limits are reached.
4. Additional languages with clinical translation review.
5. Interoperability with national blood registries where legally permitted.

## Explicitly deferred

- Clinical eligibility engine or automated donor rejection.
- Ambulance dispatch or emergency response.
- Payments, insurance or billing.
- Diagnostic or treatment recommendations.
- Claims of regulatory certification.

## How to pick the next task

Prefer, in order:

1. A go-live blocker in the clinical checklist.
2. A security or data-loss risk.
3. A correctness bug in a transactional workflow (inventory, matching,
   appointments).
4. Observability or operability gaps.
5. New features.

Record the chosen task and its verification in `docs/operations/progress.md`.
