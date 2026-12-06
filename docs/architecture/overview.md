# Architecture overview

LifeLink AI is a monorepo with a Django/DRF API and a Next.js App Router
frontend. It is designed to run on SQLite for local development and on
PostgreSQL + PostGIS with Redis, Celery and Channels in deployment.

## 1. Repository layout

```
D:\blood
├── apps/
│   ├── api/                  Django project (config/) + modules/
│   └── web/                  Next.js App Router frontend
├── packages/
│   └── api-contracts/        Generated OpenAPI document
├── infrastructure/           Reference Docker stack + nginx
├── scripts/                  PowerShell dev/check/seed/openapi helpers
├── ai/                       AI boundaries and review workflow
├── docs/                     This documentation set
├── .github/workflows/ci.yml  CI pipeline
├── .env.example
├── README.md
└── AGENTS.md
```

## 2. Backend structure

`apps/api/config/` contains settings (`base`, `dev`, `prod`, `test`), URL
routing, ASGI/WSGI, Celery and Channels routing.

`apps/api/modules/` holds one Django app per domain:

| Module | Responsibility |
| --- | --- |
| `accounts` | Users, roles, auth, sessions, MFA, verification, OTP |
| `donors` | Donor profiles, consent, screening, donations, data-subject requests |
| `facilities` | Facilities, staff membership, verification history |
| `blood_requests` | Request lifecycle, timeline, donor responses |
| `matching` | Candidate discovery, scoring, runs, invitations |
| `inventory` | Units, movements, reservations, alerts |
| `appointments` | Slots, booking, check-in, completion |
| `donation_camps` | Camps, registration, attendance, certificates |
| `notifications` | In-app notifications, delivery, preferences, push subscriptions |
| `messaging` | Request-scoped conversations and messages |
| `ai_assistant` | Knowledge base, safety gates, retrieval |
| `analytics` | Role dashboards + synthetic forecasting |
| `security` | Audit logs, risk signals, abuse reports, login attempts |
| `support` | Support tickets and internal notes |

`apps/api/common/` contains shared infrastructure: UUID/time-stamped base
models, geo helpers and compatibility tables, audit logging, permissions,
exceptions, pagination, idempotency, middleware, health, realtime helpers,
schema customization and management commands.

## 3. Request lifecycle

```
draft → submitted → pending_verification → verified → matching_in_progress
      → donors_contacted → partial → fulfilled
                  ↘ rejected / cancelled / expired
```

- A requester (patient/volunteer/staff) creates a request against a verified
  facility.
- Facility staff verify or reject it. Requesters cannot self-verify.
- A verified, open request can be matched. Only consenting, compatible,
  available donors within radius are scored.
- Staff invite donors; donors respond; appointments may be booked.
- Blood-bank staff reserve/issue inventory; the request is fulfilled when enough
  units are recorded.

## 4. Data flow (matching)

```
Request (verified, geocoded facility)
   → candidate query (PostGIS ST_DWithin | SQLite bounding box + Haversine)
   → hard filters (compatibility, consent, availability, interval, radius)
   → deterministic score per candidate (explainable factors)
   → MatchingRun + MatchingCandidate persisted
   → staff invites → DonorResponse + Notification
```

## 5. Data flow (inventory)

```
register unit → movement(registered)
reserve      → SELECT ... FOR UPDATE → reservation(active) → movement(reserved)
release/issue/discard → status transitions → movement row
```

All reservation writes run inside a transaction; a partial unique constraint
guarantees at most one active reservation per unit.

## 6. Authentication and realtime

- Access token: JWT in the JSON response, held in memory by the SPA.
- Refresh token: httpOnly cookie scoped to `/api/v1/auth/`, rotated on refresh
  and blacklisted after rotation.
- WebSockets authenticate with the access token as `?token=`; the server decodes
  it and loads the user.
- Notifications and request events are broadcast to per-user and per-request
  channel groups.

## 7. Frontend structure

```
apps/web/src/
├── app/                 App Router routes ((auth), (app), offline, 404)
├── components/          UI primitives, layout shell, charts, maps, feedback
├── lib/                 api client, auth store, hooks, websocket, types, utils
└── providers/           query, theme, app providers
```

- TanStack Query for server state, Zustand for the in-memory auth/session store.
- Tailwind with CSS variables for light/dark, custom shadcn-style primitives.
- Raw Leaflet loaded dynamically for maps; Recharts for analytics.
- PWA manifest and service worker for installability and offline fallback.

## 8. Runtime topology

| Concern | Development | Deployment |
| --- | --- | --- |
| Database | SQLite file | PostgreSQL + PostGIS |
| Cache | LocMem | Redis |
| Channels | In-memory layer | Redis channel layer |
| Celery | Eager (inline) | Worker + beat on Redis |
| HTTP/WS | `runserver` (ASGI) | uvicorn behind nginx |
| Static/media | Django dev server | nginx + volume/object storage |

The compose stack in `infrastructure/` wires these together. It is a reference
and **has not been executed locally**; validate it in your environment.

## 9. Cross-cutting concerns

- **RBAC** — `common/permissions.py` plus service-level facility checks.
- **Audit** — `common/audit.py` writes append-only `AuditLog` rows for sensitive
  actions; failures never break the business flow.
- **Idempotency** — `common/idempotency.py` stores replayable responses keyed by
  user + endpoint + key for sensitive POSTs.
- **Errors** — `common/exceptions.py` normalizes errors to
  `{"error": {"code", "message", "fields"}}` and extracts codes from DRF
  validation envelopes.
- **Health** — `/api/health/` reports service and dependency status.
- **Observability** — request IDs via middleware; JSON logs in production.

## 10. Design constraints

1. Clinical decisions always belong to licensed staff.
2. Synthetic data is always labelled.
3. Backend authorization is authoritative; frontend checks are advisory.
4. Sensitive operations are audited.
5. Inventory writes are transactional.
6. No hardcoded production credentials.
7. Failure is explicit; the app never invents data.
