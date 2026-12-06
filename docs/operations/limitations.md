# Limitations

This is an honest list of what the reference implementation does **not** do.
Read it before describing the project to users, partners or reviewers.

## Clinical and regulatory

- **Not certified** for clinical, regulatory or legal use. A medical director
  and the operating facility must review and approve it.
- Does **not** determine donor eligibility or deferral; it only records declared
  data and flag outcomes.
- Does **not** perform or replace cross-matching, serology, NAT or other tests.
- Does **not** guarantee blood availability or transfusion suitability.
- Does **not** dispatch ambulances or provide emergency medical services.
- The compatibility tables cover ABO/Rh only; no extended antigen matching
  (Kell, Duffy, Kidd, etc.), irradiation, leucodepletion or special components.
- The donor questionnaire is a placeholder, not a validated instrument.
- No donor adverse-event reporting or haemovigilance workflow.
- No cold-chain, labelling, barcode/ISBT 128 or look-back traceability.
- The 90-day interval and 18–65 age gate are coordination defaults, not
  jurisdiction-specific clinical rules.

## AI

- Matching is a transparent weighted sum, not a validated clinical model.
- Forecasting is trained on **synthetic** data and must not drive supply
  decisions. It is not connected to live inventory.
- The assistant only retrieves reviewed articles; it can be wrong if the
  articles are wrong, and it is not a clinician.
- The optional local LLM is disabled by default and may only rephrase reviewed
  passages. It is untrusted infrastructure.
- Only English and Tamil have safety replies; other accepted language codes fall
  back to English. No broader localisation.
- No LLM-based eligibility, diagnosis or treatment, by design.

## Platform and integrations

- No real SMS, WhatsApp, push or SMTP provider adapters are wired; email uses
  the console backend, OTP uses a mock provider, and push/SMS/WhatsApp deliveries
  are recorded as skipped.
- No EHR/LIS, national registry or hospital inventory integration.
- No object storage; media uses local filesystem.
- No SSO/OIDC/WebAuthn for staff.
- No native mobile apps; PWA only.
- No payments, insurance or billing.
- No multi-tenancy or multi-region isolation.
- No autoscaling, CDN or WAF configuration.
- No camp verification screen in the admin UI because there is no admin list
  endpoint for pending camps; verification is API-only.

## Verification gaps

- Docker Compose, nginx and TLS termination are **unverified locally** (no
  Docker engine available).
- PostgreSQL + PostGIS queries are not exercised by the local SQLite test suite.
- No browser end-to-end (Playwright) suite.
- No load/performance testing.
- No external penetration test, accessibility audit or privacy/legal review.
- No SBOM, image scanning or automated dependency alerts.

## Data and privacy

- Audit logs live in the same database; they are not shipped to immutable
  storage.
- Deletion requests are processed manually and may retain records required by
  law.
- Sensitive columns rely on database/disk encryption at rest; no field-level
  encryption.
- Retention defaults are recommendations, not configured policy.
- Consent text is a draft and requires local legal review.

## Reliability and operations

- No formal SLOs, on-call rota or runbooks beyond this documentation.
- No automated backup/restore drill in the repo.
- No chaos/failure-injection testing.
- Rate limits are conservative defaults, not tuned for a real population.
- Matching is synchronous and can be slow on a large donor pool (bounded to 50
  scored candidates).

## Product scope

- No blood-type verification by a facility (donors self-declare).
- No donor ranking based on clinical history.
- No automated donor rejection or ban.
- No guarantee that notifications are read before an emergency.
- No scheduling optimisation beyond fixed 30-minute slots and capacity 4.

## How to use this list

- In a demo, state plainly that data is synthetic and the system is a
  coordination prototype.
- Before a pilot, close the relevant items in
  `docs/product/clinical-checklist.md` and `docs/operations/production-readiness.md`.
- Do not silently remove a limitation from user-facing copy without a review.
