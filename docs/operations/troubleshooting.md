# Troubleshooting

## Backend

### `ModuleNotFoundError: No module named 'config'`

Run Django from `apps/api` (where `manage.py` lives), not from the repository
root:

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py check
```

### `python` is not recognized / wrong interpreter

Use the explicit virtual-environment path:

```powershell
D:\blood\.venv\Scripts\python.exe --version
```

Create it if missing:

```powershell
python -m venv D:\blood\.venv
D:\blood\.venv\Scripts\python.exe -m pip install -r D:\blood\apps\api\requirements-dev.txt
```

### `DJANGO_ALLOWED_HOSTS must be set in production`

`config.settings.prod` fails closed. Set `DJANGO_ALLOWED_HOSTS` (comma
separated) or use `config.settings.dev` locally.

### `DJANGO_SECRET_KEY must be set in production`

The default dev secret is rejected in prod. Generate a real one:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

It must be at least 32 characters.

### `no such table` / migration errors

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py migrate
```

If switching between SQLite and PostgreSQL, recreate the development database.

### Migration drift in CI

A model changed without a migration. Generate and commit it:

```powershell
..\..\.venv\Scripts\python.exe manage.py makemigrations
```

### PostGIS / geography errors on SQLite

Expected. The PostGIS migration is a no-op on SQLite and matching uses
Haversine. Use `DB_ENGINE=postgres` with PostGIS to exercise the spatial path.

### Email/OTP not arriving

Defaults use the console email backend and `OTP_PROVIDER=mock`, which log
instead of sending. Check the server console. Configure a real provider and
`DEFAULT_FROM_EMAIL` for delivery.

### 401 on every request after login

- The access token is held in memory; a full page reload requires the refresh
  cookie to work.
- Confirm the browser stores the `lifelink_refresh` cookie and sends it to
  `/api/v1/auth/`.
- If the frontend and API are on different sites, the cookie `SameSite=Lax`
  may block it. Serve both on one origin behind nginx, or adjust settings
  deliberately.
- Check CORS allows the frontend origin with credentials.

### Refresh always fails (cookie not set)

- In production, `REFRESH_COOKIE_SECURE=true` requires HTTPS. On plain HTTP the
  browser drops the cookie. For a local TLS-terminated evaluation stack only,
  set `REFRESH_COOKIE_SECURE=false`.
- Confirm `REFRESH_COOKIE_PATH` is `/api/v1/auth/`.

### Login says "mfa_required"

The account has MFA enabled. Submit the `otp` field with the authenticator code
in the same login request.

### `login_throttled`

Too many failures from the email/IP in 15 minutes, or the `login` throttle was
hit. Wait, or clear `accounts_loginattempt` rows in development.

### 429 on assistant or SOS

Scoped throttles (`THROTTLE_ASSISTANT`, `THROTTLE_SOS`) were exceeded. Tune the
environment variable for the deployment.

### Matching returns no candidates

- Request must be `verified` and open.
- Facility must have coordinates.
- Donors need `matching_consent`, availability, compatibility, interval met and
  to be within radius.
- Rural/low-density areas can legitimately produce zero candidates. Do not
  fabricate results.

### `facility_access_denied`

The user is not an active `FacilityStaff` member of that facility, or is not a
manager for a manager-only action. Add membership or use an admin account.

### Inventory reservation conflicts

A unit already has an active reservation. Release or fulfil it first. The
partial unique constraint is intentional.

### Celery tasks never run

With `CELERY_TASK_ALWAYS_EAGER=true` they run inline. For real workers set
`REDIS_URL` and `CELERY_TASK_ALWAYS_EAGER=false`, then start both `worker` and
`beat`. Without beat, scheduled jobs will not fire.

### WebSocket immediately closes

- Pass a valid access token as `?token=`.
- Reverse proxies must forward `Upgrade`/`Connection` headers and allow long
  reads.
- The token may have expired; reconnect after refresh.

## Frontend

### `npm run dev` starts but API calls fail

Set `apps/web/.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
```

Restart the dev server after changing env values (they are build-time).

### CORS error

Add the frontend origin to `CORS_ALLOWED_ORIGINS` and
`CSRF_TRUSTED_ORIGINS`, including scheme and port. Use `http://localhost:3000`
and `http://127.0.0.1:3000` if you switch between them.

### Build fails on `NEXT_PUBLIC_*`

Public env values are inlined at build time. Rebuild after changing them. In
Docker they are build args, not runtime env.

### Hydration mismatch

Usually caused by `Date`/`window`/theme access during render. Guard with
`useEffect` or render theme-dependent UI only after mount.

### Leaflet map blank

Leaflet is imported dynamically and needs a sized container with a real height.
Check the container CSS and that coordinates are non-null. In strict mode,
ensure the map instance is cleaned up on unmount.

### Charts empty

Analytics endpoints return live counts; an empty deployment legitimately shows
zeros. Forecast data is synthetic and labelled; it is not a bug.

### `unwrapList` returns empty

List endpoints use `{count,next,previous,results}`. If a custom endpoint returns
a bare array, `unwrapList` still handles it; if it returns another envelope,
check the response shape.

## Docker / deployment

### Compose stack fails to start

The stack is unverified in this repository. Check:

- `infrastructure/env/api.env` exists and has real secrets.
- The database healthcheck passes (`pg_isready`).
- `DB_ENGINE=postgres` and `POSTGRES_HOST=db`.
- Port 8080 is free.

### Login works but cookies are dropped behind nginx

Plain HTTP plus secure cookies. Either terminate TLS and keep secure cookies, or
for evaluation only set the `*_COOKIE_SECURE=false` values and
`SECURE_SSL_REDIRECT=false`.

### Static files 404

Run `collectstatic` and ensure nginx mounts the same `static_data` volume at
`/srv/static/`.

### Admin CSS missing

Django admin static is served under `/admin/` and `/static/`. Confirm both
locations proxy/serve correctly and that the trailing slash is preserved.

## Data and privacy

### Demo data in the wrong environment

`seed_demo` refuses when `DEBUG=false` unless `--force`. If it was forced into an
environment, isolate and rebuild that database; never reuse demo data in
production.

### Need to remove a user's data

Use the data-subject request flow (`/donors/me/deletion-request/`) and process it
as a super admin. Retain records required by law; record the rationale.

## Getting help

Collect: the failing command, full traceback or HTTP status/code, request ID from
logs, environment (`dev`/`prod`), and whether the database is SQLite or
PostgreSQL. Then check `docs/operations/limitations.md` before assuming a bug.
