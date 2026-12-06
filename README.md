# LifeLink AI

**Every Drop Connects a Life.**

LifeLink AI is a full-stack blood donation and emergency blood management
platform: a Django/DRF API with real-time channels, a Next.js App Router
frontend, explainable donor matching, role-aware operations, and a
safety-bounded assistant.

> **Important:** This is a reference implementation and engineering baseline.
> It is **not** clinically, regulatorily or legally certified. It does not
> determine donor eligibility, diagnose or treat, guarantee blood availability,
> or replace emergency services. Clinical use requires expert review and local
> approvals. In an emergency, call local emergency services (India: 108 / 112).

---

## What it does

- **Requesters** create blood requests against verified facilities and track
  verification, matching and fulfilment.
- **Facility staff** verify requests, run explainable donor matching, invite
  consenting donors, and manage appointments.
- **Blood banks** register, test, reserve and issue units with a transactional,
  append-only ledger.
- **Donors** control their profile, consent, availability and radius, respond to
  invitations, and book appointments.
- **Volunteers** coordinate requests and camps.
- **Admins** verify facilities, moderate abuse and risk signals, answer support
  tickets, manage users and inspect audit logs.
- **Everyone** gets role-aware dashboards, notifications, messaging, and an
  English/Tamil assistant that refuses clinical advice and escalates
  emergencies.

## Stack

| Layer | Technology |
| --- | --- |
| Backend | Django 5.2, DRF 3.16, SimpleJWT, Channels, Celery |
| AI | scikit-learn (synthetic forecasting), deterministic matching, retrieval assistant |
| Data | PostgreSQL + PostGIS (prod), SQLite (dev/test), Redis (cache/broker/channels) |
| Frontend | Next.js 15 App Router, React 19, TypeScript, Tailwind 3.4 |
| UI | TanStack Query, Zustand, Recharts, Leaflet, custom shadcn-style primitives |
| Realtime | WebSockets (Channels) with JWT query auth |
| Deployment | uvicorn, nginx, Docker Compose reference stack |
| CI | GitHub Actions: lint, checks, migrations, tests, contract drift, build |

## Repository layout

```
apps/api/                 Django project (config/) and domain modules/
apps/web/                 Next.js App Router frontend
packages/api-contracts/   Generated OpenAPI document
infrastructure/           Docker Compose, Dockerfiles, nginx, env templates
scripts/                  PowerShell dev/check/seed/openapi helpers
ai/                       AI boundaries and review workflow
docs/                     Product, architecture, security and operations docs
```

## Quickstart

### Prerequisites

Python 3.13, Node.js 22, npm. PostgreSQL/PostGIS and Redis are optional locally.

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-dev.txt
Copy-Item .env.example .env
cd apps\api
..\..\.venv\Scripts\python.exe manage.py migrate
..\..\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

- API: `http://localhost:8000/api/v1/`
- Swagger: `http://localhost:8000/api/docs/`
- Health: `http://localhost:8000/api/health/`

### Frontend

```powershell
cd apps\web
npm install
npm run dev
```

Open `http://localhost:3000`.

### Demo data (synthetic)

```powershell
.\scripts\seed-demo.ps1
```

Demo accounts (password `LifeLinkDemo#2026` unless overridden):

| Email | Role |
| --- | --- |
| `admin@demo.lifelink.local` | super admin |
| `hospital@demo.lifelink.local` | hospital staff |
| `bloodbank@demo.lifelink.local` | blood bank staff |
| `patient@demo.lifelink.local` | patient |
| `volunteer@demo.lifelink.local` | volunteer |
| `donor1..6@demo.lifelink.local` | donors |

All seeded records are synthetic and labelled as such. Never seed a production
database.

## Verification

```powershell
# From the repository root
.\scripts\check.ps1
```

Runs:

- Backend: ruff, Django check, migration drift, pytest.
- Frontend: typecheck, lint, Vitest, production build.
- OpenAPI drift is enforced in CI.

See `docs/operations/progress.md` for the latest verified results.

## Key design decisions

- **Safety first.** Clinical decisions stay with licensed staff. The platform
  coordinates; it never certifies eligibility.
- **Explainable matching.** A deterministic weighted sum (`rules-1.1.0`) with a
  per-factor breakdown, not a black-box model.
- **Labelled synthetic AI.** Forecasting is trained on generated data and
  labelled; the assistant only cites reviewed articles.
- **Backend authority.** RBAC and facility scoping are enforced server-side;
  frontend checks are advisory.
- **Transactional inventory.** Row locks, a partial unique reservation
  constraint and an immutable movement ledger.
- **Refresh tokens in httpOnly cookies**, access tokens in memory, rotation and
  blacklist.

## Documentation

Start at [`docs/README.md`](docs/README.md). Highlights:

| Document | Purpose |
| --- | --- |
| [PRD](docs/product/PRD.md) | Scope, roles, requirements |
| [Clinical checklist](docs/product/clinical-checklist.md) | What must be reviewed before clinical use |
| [Architecture](docs/architecture/overview.md) | System design and data flows |
| [Database schema](docs/architecture/database-schema.md) | Tables and relationships |
| [API](docs/architecture/api.md) | Endpoints, errors, WebSockets |
| [Auth](docs/architecture/auth.md) | JWT, MFA, RBAC |
| [Matching](docs/architecture/matching.md) | Ranking rules and safeguards |
| [UI/UX](docs/architecture/ui-ux.md) | Design system and accessibility |
| [Threat model](docs/security/threat-model.md) | Threats and controls |
| [Privacy](docs/security/privacy.md) | Data categories, consent, retention |
| [Setup](docs/operations/setup.md) | Local installation |
| [Deployment](docs/operations/deployment.md) | Containers, TLS, runtime |
| [Testing](docs/operations/testing.md) | Test strategy |
| [Troubleshooting](docs/operations/troubleshooting.md) | Common failures |
| [Roadmap](docs/product/roadmap.md) | Sequenced future work |
| [Limitations](docs/operations/limitations.md) | Honest boundaries |
| [Production readiness](docs/operations/production-readiness.md) | Go-live gates |

## Status

- Backend, frontend, AI modules, tests and documentation are implemented.
- Backend and frontend checks pass locally (see progress).
- Docker/PostGIS integration is authored but **unverified** in this environment.
- Clinical, privacy and legal review is **required** before any real use.

## License

No license has been declared. Treat the code as an internal reference until a
license and contribution policy are agreed.
