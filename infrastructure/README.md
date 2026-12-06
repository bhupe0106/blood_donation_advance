# Deployment assets

This directory contains a reference container stack. It was authored in an
environment without Docker, so it has **not** been executed or validated here.
Treat it as a starting point and test every step in your target environment.

## Contents

| File | Purpose |
| --- | --- |
| `docker-compose.yml` | PostgreSQL + PostGIS, Redis, API (uvicorn), Celery worker/beat, Next.js, nginx |
| `api.Dockerfile` | Python 3.13 API/worker image |
| `web.Dockerfile` | Node 22 multi-stage Next.js image |
| `nginx/lifelink.conf` | HTTP evaluation listener, API/WS/static/admin proxying |
| `env/api.env.example` | API + database environment template |
| `env/web.env.example` | Frontend build/runtime template |

## Evaluation stack (plain HTTP)

```powershell
Copy-Item infrastructure\env\api.env.example infrastructure\env\api.env
# Edit infrastructure\env\api.env:
#   - replace DJANGO_SECRET_KEY and POSTGRES_PASSWORD
#   - keep DB_ENGINE=postgres and POSTGRES_HOST=db
#   - keep the *_COOKIE_SECURE=false / SECURE_SSL_REDIRECT=false values only
#     for this plain-HTTP evaluation listener
docker compose -f infrastructure/docker-compose.yml up --build
```

Then open `http://localhost:8080`.

Create the first administrator manually; do **not** run the demo seeder in a
deployment you care about:

```powershell
docker compose -f infrastructure/docker-compose.yml exec api python manage.py createsuperuser
```

## Real deployment

1. Terminate TLS at nginx or an upstream load balancer.
2. Set:
   - `SECURE_SSL_REDIRECT=true`
   - `SESSION_COOKIE_SECURE=true`
   - `CSRF_COOKIE_SECURE=true`
   - `REFRESH_COOKIE_SECURE=true`
   - `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`
     and `FRONTEND_BASE_URL` to the public HTTPS origin.
3. Rebuild the frontend with:
   - `NEXT_PUBLIC_API_URL=/api/v1`
   - `NEXT_PUBLIC_WS_URL=wss://<your-domain>/ws`
4. Run migrations as a one-off job rather than on every API replica start.
5. Configure a real SMTP relay, OTP provider, push provider and object storage
   as required.
6. Back up PostgreSQL and media; test restore.
7. Add monitoring, log aggregation and alerting.

## Known gaps

- No TLS certificate automation.
- No object storage for media.
- No external secrets manager.
- No VAPID web-push adapter (deliveries are recorded as skipped).
- No SMS/WhatsApp provider adapter.
- No container image scanning or SBOM step.
- No horizontal autoscaling or database read replicas.

See `docs/operations/deployment.md` and
`docs/operations/production-readiness.md` for the full checklist.
