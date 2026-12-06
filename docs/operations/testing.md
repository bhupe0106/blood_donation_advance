# Testing

## 1. Goals

- Protect transactional invariants (inventory, matching, appointments).
- Prove backend authorization and facility scoping.
- Prove assistant safety gates and language handling.
- Keep the OpenAPI contract from drifting.
- Keep the frontend type-safe, lint-clean, testable and buildable.

Tests are not a clinical validation. They show the code behaves as described;
they do not prove clinical correctness.

## 2. Backend

Stack: pytest + pytest-django, `config.settings.test`.

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe -m pytest
```

Focused suites:

```powershell
..\..\.venv\Scripts\python.exe -m pytest tests\test_matching.py tests\test_assistant.py -v
```

Static checks:

```powershell
..\..\.venv\Scripts\ruff.exe check .
..\..\.venv\Scripts\python.exe manage.py check
..\..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

### What is covered

| Area | Examples |
| --- | --- |
| Auth | register, login, MFA requirement, refresh rotation, session revoke, password reset |
| RBAC | role gates, super-admin-only endpoints, cross-facility denial |
| Requests | state transitions, verification gating, duplicate protection, SOS limits |
| Matching | hard filters, score breakdown, deterministic ordering, invitation guards |
| Inventory | reservation atomicity, double-reserve rejection, failed-test quarantine, immutable ledger |
| Appointments | slot capacity, overlap, interval enforcement |
| Assistant | emergency escalation, clinical refusal, citations, unreviewed exclusion, Tamil, unsupported-language fallback |
| Privacy | masked contact, own-data export, deletion request flow |
| Admin | moderation, risk signals, audit logs, data-subject processing |

The suite uses SQLite. The PostGIS path is not exercised locally; the vendor
guard makes the migration a no-op on SQLite.

### Fixtures

`tests/conftest.py` provides user/facility/donor/request factories and a
`login` helper that returns an authenticated API client. Demo seeding is not
required for tests.

## 3. Frontend

```powershell
cd apps\web
npm run typecheck
npm run lint
npm test
npm run build
```

- **typecheck:** `tsc --noEmit`.
- **lint:** `next lint` (zero warnings expected).
- **test:** Vitest (`vitest run`); current suites cover utilities and helpers.
- **build:** production Next.js build; fails on type or route errors.

There is no browser E2E suite yet. A Playwright suite covering the critical
journey is a Phase 1 item in the roadmap.

## 4. OpenAPI contract

```powershell
cd apps\api
..\..\.venv\Scripts\python.exe manage.py spectacular `
  --file ../../packages/api-contracts/openapi.json --format openapi-json
```

- Expected: `Errors: 0`.
- Warnings are accepted collisions from shared serializers; review new ones.
- CI regenerates into the workspace and fails if the checked-in file differs.
- The output is deterministic; regenerate after any serializer/view change.

## 5. One-command verification

```powershell
# From repository root
.\scripts\check.ps1
```

Runs backend ruff/check/migration-drift/pytest and frontend
typecheck/lint/test/build. Use `-SkipBuild` for a faster loop.

## 6. CI

`.github/workflows/ci.yml` runs three jobs:

1. **backend** — ruff, Django check, migration drift, pytest.
2. **contracts** — regenerate OpenAPI and fail on `git diff`.
3. **frontend** — typecheck, lint, tests, production build.

CI uses Python 3.13, Node 22, and test settings with a CI-only secret.

## 7. Manual smoke test

1. Seed demo data (`seed-demo.ps1`).
2. Sign in as each role; confirm navigation and access.
3. As requester: create a request, submit it, watch status.
4. As hospital staff: verify, run matching, invite a donor.
5. As donor: accept the invitation, book an appointment.
6. As blood-bank staff: register a unit, reserve it, issue it.
7. Open messages and the assistant; send an emergency phrase and confirm
   escalation.
8. Toggle dark mode; resize to mobile; keyboard-navigate the shell.

## 8. What tests intentionally do not do

- Call real external providers.
- Validate clinical compatibility against a medical authority.
- Exercise Docker/nginx/TLS.
- Run against PostgreSQL/PostGIS (locally).
- Guarantee accessibility or GDPR compliance.

## 9. Adding tests

- Add a regression test for every bug fix.
- For a new endpoint, cover: unauthenticated, wrong role, wrong facility,
  happy path, and a conflicting state.
- For a new score factor, update the exact breakdown assertion.
- For an assistant behavior, add a safety test before changing copy.
