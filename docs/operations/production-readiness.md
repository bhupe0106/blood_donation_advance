# Production readiness

> **Verdict: not production-ready for clinical use.** This is an engineering
> baseline and demonstration. The gates below must be closed, with evidence,
> before handling real patient or donor data at scale.

Each gate is marked:

- **Ready** — implemented and verified in this repository.
- **Partial** — implemented but untested or incomplete.
- **Blocked** — requires external work (review, provider, infrastructure).

## 1. Clinical and legal

| Gate | Status | Evidence needed |
| --- | --- | --- |
| Medical director sign-off on compatibility/eligibility | Blocked | Signed review of `docs/product/clinical-checklist.md` |
| Validated donor questionnaire and SOPs | Blocked | Approved instrument + staff SOP |
| Facility identity-proofing standard | Blocked | Documented process + evidence storage |
| Privacy notice and consent text | Blocked | DPO/legal approval |
| Retention schedule configured | Blocked | Policy wired into `purge_expired` |
| Emergency wording and numbers per region | Partial | Reviewed copy per deployment |
| Tamil clinical translation review | Blocked | Named fluent reviewer |

## 2. Security

| Gate | Status | Notes |
| --- | --- | --- |
| Backend RBAC + facility scoping | Ready | Covered by tests |
| JWT rotation, blacklist, session revoke | Ready | Implemented |
| TOTP MFA | Ready | Optional per user |
| Audit logging | Partial | Same-database; ship to immutable store |
| Rate limiting / login lockout | Ready | Configurable scopes |
| TLS, secure cookies, HSTS | Partial | Code defaults fail closed; stack unverified |
| Secrets management | Blocked | Use a vault; env files are placeholders |
| External penetration test | Blocked | Required before pilot |
| Dependency/SBOM scanning | Blocked | Add to CI |
| CSP | Blocked | Not enforced in Next.js yet |
| WebAuthn for admins | Blocked | Recommended |

## 3. Reliability and operations

| Gate | Status | Notes |
| --- | --- | --- |
| Automated DB backups + PITR | Blocked | Managed PostgreSQL recommended |
| Tested restore drill | Blocked | Required before go-live |
| Health endpoint | Ready | `/api/health/` |
| Worker + beat schedules | Ready (code) | Verify in deployment |
| Observability (logs/metrics/alerts) | Partial | JSON logs + request IDs; no collector |
| Incident/abuse/data-subject runbooks | Partial | Documented, not rehearsed |
| Load testing | Blocked | Required at expected peak |
| Rollback plan | Partial | Documented; images must be tagged |

## 4. Integrations

| Gate | Status | Notes |
| --- | --- | --- |
| SMTP delivery | Partial | Console by default |
| SMS/OTP provider | Partial | Mock provider |
| Push (VAPID) | Blocked | No adapter |
| WhatsApp | Blocked | Disabled |
| Object storage | Blocked | Local filesystem |
| EHR/LIS/inventory integration | Blocked | Out of scope for baseline |

## 5. Product correctness

| Gate | Status | Notes |
| --- | --- | --- |
| Request lifecycle + verification gating | Ready | Tested |
| Transactional inventory + ledger | Ready | Row locks, constraints |
| Deterministic explainable matching | Ready | `rules-1.1.0` |
| Appointment capacity/overlap/interval | Ready | Tested |
| Assistant safety gates | Ready | Tested, including language fallback |
| Synthetic data labelling | Ready | API + UI |
| No fake stats or dead admin tabs | Ready | Public/admin stats are live DB counts |
| Accessibility WCAG 2.1 AA | Partial | Designed for it; audit pending |
| Browser E2E coverage | Blocked | Add Playwright |

## 6. Verification snapshot

Update this table when you run the suite (`scripts/check.ps1`):

| Check | Command | Result (2026-12-06) |
| --- | --- | --- |
| Backend lint | `ruff check .` | Passed |
| Django check | `manage.py check` | Passed — 0 issues |
| Migration drift | `makemigrations --check --dry-run` | Passed — no changes |
| Backend tests | `pytest` | Passed — 76 passed |
| OpenAPI | `spectacular --format openapi-json` | 0 errors, 11 warnings; byte-identical regeneration |
| Frontend typecheck | `npm run typecheck` | Passed |
| Frontend lint | `npm run lint` | Passed — no warnings |
| Frontend tests | `npm test` | Passed — 12 tests |
| Frontend build | `npm run build` | Passed — 29 routes |

## 7. Minimal go-live gate (pilot)

A limited, supervised pilot may begin only when:

1. Clinical checklist signed by a named medical director.
2. External penetration test closed with no critical/high findings.
3. TLS + secrets manager + secure cookies verified in the target environment.
4. Backup and restore drill passed.
5. Real email/OTP providers verified with delivery receipts.
6. Monitoring and an on-call rota active.
7. Staff trained; support runbook live.
8. Privacy notice published and consent captured.
9. A rollback rehearsal completed.
10. Every "Blocked" item above either closed or explicitly accepted in writing
    with a mitigation.

## 8. Full production gate

Adds: load test at peak, HA database, object storage, multi-host scaling,
accessibility audit, dependency scanning, SBOM, incident response rehearsal,
and a validated (non-synthetic) forecast only if it is used operationally.

## 9. Sign-off

| Role | Name | Date | Scope |
| --- | --- | --- | --- |
| Medical director | | | Clinical rules, questionnaire, copy |
| Data protection officer | | | Privacy, consent, retention |
| Security lead | | | Threat model, pen test |
| Engineering lead | | | Reliability, release |
| Operations lead | | | Staffing, runbooks, on-call |

Until this table is filled, treat the system as **not approved for clinical or
production use**.
