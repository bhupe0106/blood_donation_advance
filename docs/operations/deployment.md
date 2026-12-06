# Deployment

> The container stack in `infrastructure/` is a **reference**. It was authored
> without a local Docker engine and has not been executed here. Validate every
> step in your own environment before trusting it.

## 1. Topology

```
Internet
  │
  ▼
nginx (TLS in real deployments)
  ├── /            → Next.js (web:3000)
  ├── /api/        → uvicorn (api:8000)
  ├── /admin/      → Django admin (api:8000)
  ├── /static/     → collected static volume
  └── /ws/         → channels (api:8000)
                       │
        ┌──────────────┼───────────────┐
        ▼              ▼               ▼
   PostgreSQL+PostGIS  Redis      Celery worker + beat
```

## 2. Prerequisites

- A host with Docker Engine + Compose (for the reference stack) or equivalent
  managed services.
- A domain and TLS certificate (or an upstream TLS-terminating load balancer).
- A PostgreSQL 16 instance with PostGIS 3.4 (the compose image is
  `postgis/postgis:16-3.4`).
- Redis 7.
- Object storage for media (the reference stack uses a local volume).
- Real SMTP/OTP providers if you enable outbound notifications.

## 3. Environment

Copy the example and replace every `CHANGE_ME`:

```powershell
Copy-Item infrastructure\env\api.env.example infrastructure\env\api.env
```

Generate secrets:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Critical values:

| Variable | Production value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `DJANGO_SECRET_KEY` | 48+ random bytes, unique per environment |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | your public host(s) |
| `DB_ENGINE` | `postgres` |
| `POSTGRES_*` | real credentials, not defaults |
| `REDIS_URL` | `redis://redis:6379/0` |
| `CELERY_TASK_ALWAYS_EAGER` | `false` |
| `SECURE_SSL_REDIRECT` | `true` (when TLS is terminated) |
| `SESSION_COOKIE_SECURE` | `true` |
| `CSRF_COOKIE_SECURE` | `true` |
| `REFRESH_COOKIE_SECURE` | `true` |
| `CORS_ALLOWED_ORIGINS` | `https://your-domain` |
| `CSRF_TRUSTED_ORIGINS` | `https://your-domain` |
| `FRONTEND_BASE_URL` | `https://your-domain` |

`prod.py` fails fast if `DJANGO_ALLOWED_HOSTS` is empty, the secret is the dev
default, or the secret is shorter than 32 characters.

The `infrastructure/env/api.env.example` ships with the secure flags set to
`false` only because its bundled nginx listener is plain HTTP on `:8080` for
evaluation. Turn them on for real TLS deployments.

## 4. Build and start

```powershell
docker compose -f infrastructure/docker-compose.yml up --build -d
docker compose -f infrastructure/docker-compose.yml ps
```

The API container runs `migrate` and `collectstatic` on start. For multiple
replicas, run migrations as a separate one-off job instead.

Create the first administrator manually:

```powershell
docker compose -f infrastructure/docker-compose.yml exec api python manage.py createsuperuser
```

Do **not** run `seed_demo` against a deployment you care about.

Open the site (evaluation): `http://localhost:8080`.

## 5. Frontend build arguments

The web image bakes `NEXT_PUBLIC_*` values at build time:

```
NEXT_PUBLIC_API_URL=/api/v1
NEXT_PUBLIC_WS_URL=wss://your-domain/ws
```

A relative API URL keeps the browser on one origin and avoids CORS. WebSockets
must use `wss://` when the site is HTTPS.

## 6. TLS

Terminate TLS at nginx or an upstream load balancer:

- Redirect HTTP → HTTPS.
- Set `SECURE_SSL_REDIRECT=true`, secure cookies and HSTS (already default in
  `prod.py`).
- Forward `X-Forwarded-Proto`; `SECURE_PROXY_SSL_HEADER` is configured.
- Keep `/ws/` upgraded and with a long read timeout (the reference uses 3600s).

## 7. Database

- Use a managed PostgreSQL with automated backups and PITR.
- Enable PostGIS.
- Run migrations as a controlled release step.
- Restrict network access to the API/worker.
- Size connections for worker concurrency plus API replicas (`CONN_MAX_AGE=60`).

## 8. Background jobs

Run both a worker and beat when `CELERY_TASK_ALWAYS_EAGER=false`:

```powershell
celery -A config worker --loglevel=info --concurrency=2
celery -A config beat --loglevel=info
```

Beat schedules (from settings): expire requests (5 min), expire reservations
(2 min), appointment reminders (hourly), inventory expiry alerts (daily 08:00).

## 9. Static and media

- `collectstatic` populates the shared static volume served by nginx.
- Media currently uses local filesystem storage. Replace with S3-compatible
  object storage for multi-host deployments.
- Back up media and test restore.

## 10. Health and monitoring

- Liveness/readiness: `GET /api/health/`.
- Container health checks use this endpoint.
- Ship JSON logs to a collector; alert on 5xx rate, latency, failed logins,
  worker queue depth and audit write failures.
- Add uptime checks for the web and API origins.

## 11. Scaling

- API and worker are stateless; scale horizontally behind the load balancer.
- Redis backs channels/cache; use a managed instance.
- Use a read replica for analytics if needed.
- Keep matching bounded; it is the most expensive synchronous path.

## 12. Release checklist

- [ ] Secrets generated and stored in a manager, not the repo.
- [ ] `DJANGO_DEBUG=false`, real hosts/origins configured.
- [ ] TLS active; secure cookies and HSTS on.
- [ ] Migrations applied and backup taken before release.
- [ ] Static collected; frontend built with correct public URLs.
- [ ] Worker and beat running; queue draining.
- [ ] Health checks green; logs visible.
- [ ] First admin created; demo seeder not run.
- [ ] Rollback plan and previous image tagged.

## 13. Known gaps

- No TLS automation or certificate management in the repo.
- No secrets manager, image scanning or SBOM.
- No object storage adapter.
- No SMS/WhatsApp/push provider adapters.
- No autoscaling, CDN or WAF configuration.
- Multi-region and multi-tenant isolation are not implemented.
