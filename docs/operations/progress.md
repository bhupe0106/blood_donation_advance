# Progress

- **Last verified:** 2026-12-06
- **Environment:** Windows, Python 3.13 (`D:\blood\.venv`), Node 22,
  SQLite development database, no Docker/PostgreSQL/Redis locally.
- **Overall:** implementation complete for the baseline; documentation complete;
  clinical/legal review and infrastructure validation remain.

## Status vocabulary

- **Verified locally** — the command was run and passed in this environment.
- **Implemented** — code exists but was not exercised by the full check here.
- **Authored, unverified** — written but not executable here (Docker, PostGIS,
  TLS).
- **Blocked** — needs an external decision, provider or environment.

## Milestones

| Milestone | Status |
| --- | --- |
| Backend domain modules and migrations | Implemented, verified |
| Auth, RBAC, facility scoping | Implemented, verified |
| Requests, matching, inventory, appointments, camps | Implemented, verified |
| Notifications, messaging, WebSockets | Implemented, verified |
| Assistant safety gates + English/Tamil | Implemented, verified |
| Analytics + synthetic forecasting | Implemented, verified |
| Security/support/admin flows | Implemented, verified |
| Frontend pages and design system | Implemented, verified build |
| PWA manifest/service worker | Implemented |
| OpenAPI contract | Verified (deterministic) |
| CI workflow | Authored |
| Docker Compose + nginx reference | Authored, unverified |
| Documentation set | Complete |
| Clinical/legal/privacy review | Blocked |

## Verification results

### Backend (from `apps/api`)

| Check | Command | Result |
| --- | --- | --- |
| Lint | `ruff check .` | **Passed** — "All checks passed!" |
| Django check | `manage.py check` | **Passed** — 0 issues |
| Migration drift | `manage.py makemigrations --check --dry-run` | **Passed** — no changes detected |
| Tests | `python -m pytest` | **Passed** — **76 passed in 8.12s** |

Test modules include auth, donors, facilities, requests, matching, inventory,
appointments, camps, notifications, messaging, assistant, analytics, security,
support and WebSockets. The suite covers the new assistant
unsupported-language fallback.

### Frontend (from `apps/web`)

| Check | Command | Result |
| --- | --- | --- |
| Typecheck | `npm run typecheck` | **Passed** |
| Lint | `npm run lint` | **Passed** — no ESLint warnings or errors |
| Unit tests | `npm test` (Vitest) | **Passed** — 12 tests |
| Production build | `npm run build` | **Passed** — 29 routes compiled |

The build emits 26 prerendered static pages plus dynamic routes. Leaflet and
Recharts are code-split; the largest route is the dashboard (~294 kB first load).

### Contract

| Check | Result |
| --- | --- |
| `spectacular --format openapi-json` | **0 errors, 11 warnings** (shared-serializer collisions) |
| Determinism | Re-generation produced a byte-identical file (SHA-256 match) |
| Artifact | `packages/api-contracts/openapi.json` |

### Lint note

`next lint` prints a deprecation notice for Next.js 16 but exits successfully.
Migrating to the ESLint CLI is a future maintenance task, not a failure.

## Functional coverage (implemented)

### Roles

Donor, patient/requester, hospital staff, blood bank staff, volunteer, regional
admin, super admin. All seeded on migrate via `post_migrate`.

### Donor

Profile, consent (matching + contact), availability, radius, location,
self-screen (records flags only), donation history, milestones, nearby
facilities, data export, deletion request, invitations, appointments.

### Requests

Draft → submit → verify → match → invite → respond → fulfil, plus reject,
cancel, expire, SOS limits, duplicate protection, timeline, coordinator
assignment.

### Matching

Verified/open gating, consent/availability/interval/radius/compatibility
filters, deterministic weighted score (`rules-1.1.0`), persisted runs and
explanations, invitation dedupe and caps, audit events.

### Inventory

Register, test/process updates, atomic reserve/release/issue/discard, expiry,
append-only movements, summary, alerts. Failed testing quarantines a unit.

### Appointments and camps

30-minute slots, capacity 4, overlap rejection, 90-day horizon, interval
enforcement, check-in/complete; camp lifecycle, registration, attendance,
certificates, analytics.

### Coordination

In-app notifications with dedupe and quiet hours, delivery records, preferences,
push subscription storage, request-scoped conversations, authenticated
WebSockets for requests and notifications.

### Assistant

Emergency escalation, clinical refusal, off-topic refusal, reviewed-article
retrieval with citations, English/Tamil replies, safe English fallback for other
accepted language codes, optional local LLM (disabled).

### Analytics

Role-specific live dashboards, public deployment stats, synthetic-labelled
forecast snapshots and a training command/endpoint.

### Administration

Facility verification, moderation queue, abuse reports, risk signals, support
tickets, user/role/suspend management (super admin), audit logs and login
attempts (super admin), data-subject requests (super admin).

## Documentation delivered

Root: `README.md`, `AGENTS.md`, `.env.example`, `.gitignore`, `.editorconfig`,
`.dockerignore`, `.github/workflows/ci.yml`.

`docs/`: index, PRD, clinical checklist, roadmap.

`docs/architecture/`: overview, database schema, API, auth, matching, UI/UX.

`docs/security/`: threat model, privacy.

`docs/operations/`: setup, deployment, testing, troubleshooting, progress,
limitations, production readiness.

`ai/`: README, forecasting, matching explainability, assistant review workflow.

`infrastructure/`: Compose, API/web Dockerfiles, nginx config, env templates,
README.

`scripts/`: dev, check, seed-demo, openapi, README.

## Known gaps carried forward

- Docker Compose/nginx/TLS unverified (no Docker engine locally).
- PostgreSQL + PostGIS spatial path unverified locally.
- No browser E2E or load test.
- Real email/SMS/push/WhatsApp providers not wired.
- No object storage, secrets manager, SBOM or image scanning.
- Clinical, privacy and legal sign-off outstanding.
- `next lint` deprecation to address before Next.js 16.

See `docs/operations/limitations.md` and
`docs/operations/production-readiness.md` for the full list.

## Next executable tasks

Ordered; each is independently verifiable.

1. **Verify the container stack** in an environment with Docker:
   `docker compose -f infrastructure/docker-compose.yml up --build`, run
   migrations, create an admin, complete a login and health check. Record the
   result here and close the Docker gap.
2. **Exercise PostgreSQL + PostGIS** (`DB_ENGINE=postgres`), confirm the
   donor geography migration and `ST_DWithin` matching, and add a
   PostgreSQL-only test job.
3. **Add Playwright E2E** for the core journey: request → verify → match →
   invite → accept → appointment → inventory issue.
4. **External security review** and remediation; enable CSP.
5. **Wire real providers** (SMTP, SMS/OTP) and verify delivery receipts.
6. **Clinical review** of compatibility tables, questionnaire and assistant
   articles; record sign-off in `docs/product/clinical-checklist.md`.

## Reproduce this report

```powershell
# From repository root
.\scripts\check.ps1

# Or individually
cd apps\api
..\..\.venv\Scripts\ruff.exe check .
..\..\.venv\Scripts\python.exe manage.py check
..\..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\..\.venv\Scripts\python.exe -m pytest

cd ..\web
npm run typecheck
npm run lint
npm test
npm run build
```
