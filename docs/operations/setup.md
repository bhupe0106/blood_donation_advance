# Local setup

This guide sets up LifeLink AI on a developer machine. The repository was
developed on Windows with PowerShell; equivalents for macOS/Linux are noted.

## 1. Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Python | 3.13 | 3.11+ likely works; 3.13 is what was tested |
| Node.js | 22 | 20+ likely works |
| npm | bundled with Node | |
| Git | any recent | optional; the repo is not initialised here |
| PostgreSQL + PostGIS | optional | only needed to exercise the PostGIS path |
| Redis | optional | only needed for non-eager Celery/Channels |

No Docker is required for local development. SQLite, in-memory channels and
eager Celery are the defaults.

## 2. Clone / open

The project root is `D:\blood` in the reference environment. Adjust paths if
yours differs.

```powershell
cd D:\blood
```

## 3. Backend

### Create the virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-dev.txt
```

On macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r apps/api/requirements-dev.txt
```

### Environment

```powershell
Copy-Item .env.example .env
```

Defaults are safe for development: SQLite, console email, mock OTP, eager
Celery, in-memory cache/channels, insecure dev secret. **Do not reuse them in
production.**

### Migrate and check

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py migrate
..\..\.venv\Scripts\python.exe manage.py check
```

Roles are seeded automatically on migrate via a `post_migrate` signal.

### Run the API

```powershell
..\..\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

- API root: `http://localhost:8000/api/v1/`
- Health: `http://localhost:8000/api/health/`
- Swagger: `http://localhost:8000/api/docs/`
- OpenAPI JSON: `http://localhost:8000/api/schema/`
- Django admin: `http://localhost:8000/admin/`

## 4. Frontend

```powershell
cd apps\web
npm install
```

Create `apps\web\.env.local` if the defaults do not match:

```
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
```

Run:

```powershell
npm run dev
```

Open `http://localhost:3000`.

`next.config.ts` also rewrites `/backend/*` to the API, which is useful when the
browser must share an origin.

## 5. Demo data (optional, synthetic)

The seeder is idempotent and refuses to run when `DEBUG=false` unless `--force`.

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py seed_demo --password "LifeLinkDemo#2026"
```

Or from the repository root:

```powershell
.\scripts\seed-demo.ps1
```

Demo accounts (all synthetic):

| Email | Role |
| --- | --- |
| `admin@demo.lifelink.local` | super admin |
| `hospital@demo.lifelink.local` | hospital staff |
| `bloodbank@demo.lifelink.local` | blood bank staff |
| `patient@demo.lifelink.local` | patient |
| `volunteer@demo.lifelink.local` | volunteer |
| `donor1..6@demo.lifelink.local` | donors |

Password: `LifeLinkDemo#2026` (unless you override it).

Seed includes facilities, donors, requests, inventory, camps, knowledge
articles and a labelled synthetic forecast. Every record is synthetic.

## 6. Helper scripts

| Script | Purpose |
| --- | --- |
| `scripts\dev.ps1` | Start API and web dev servers |
| `scripts\check.ps1` | Run all backend/frontend checks |
| `scripts\seed-demo.ps1` | Migrate + seed demo data |
| `scripts\openapi.ps1` | Regenerate the OpenAPI contract |

## 7. Optional: PostgreSQL + PostGIS

Set in `.env`:

```
DB_ENGINE=postgres
POSTGRES_DB=lifelink
POSTGRES_USER=lifelink
POSTGRES_PASSWORD=<password>
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

Create the database with PostGIS available, then:

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py migrate
```

The donor PostGIS migration adds the geography column/index on PostgreSQL and is
a no-op on SQLite.

## 8. Optional: Redis, Celery, Channels

```
REDIS_URL=redis://localhost:6379/0
CELERY_TASK_ALWAYS_EAGER=false
```

Run a worker and beat (from `apps/api`):

```powershell
..\..\.venv\Scripts\python.exe -m celery -A config worker --loglevel=info --pool=solo
..\..\.venv\Scripts\python.exe -m celery -A config beat --loglevel=info
```

Channels automatically uses the Redis channel layer when `REDIS_URL` is set.

## 9. Verify the installation

```powershell
# from repository root
.\scripts\check.ps1 -SkipBuild
```

Expected: ruff clean, Django check clean, no migration drift, pytest passing,
frontend typecheck/lint/tests passing. Add a production build with
`.\scripts\check.ps1`.

## 10. Common setup problems

See `docs/operations/troubleshooting.md`. The most common issues are a missing
virtual environment, running Django from the wrong directory, or leaving
`NEXT_PUBLIC_API_URL` pointing at the wrong host.
