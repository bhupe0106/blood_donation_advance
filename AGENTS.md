# AGENTS.md — working conventions

Guidance for humans and AI agents contributing to LifeLink AI. Read this before
changing code or docs.

## 1. Non-negotiable safety invariants

1. **Never fabricate clinical decisions, eligibility, inventory, statistics,
   test results or availability.** If data is unknown, say so.
2. **Clinical decisions belong to licensed staff.** The platform coordinates; it
   does not clear a donor, approve a transfusion or diagnose.
3. **Label synthetic data.** Demo records and forecasts must carry
   `is_synthetic` / visible warnings. Never present synthetic data as live.
4. **Backend authorization is authoritative.** Frontend role checks are
   cosmetic. Every sensitive action needs a server-side permission or
   service-level check.
5. **Audit sensitive actions.** Use `common.audit.log_audit` for auth, roles,
   verification, matching, invitations, inventory and admin actions.
6. **Inventory writes are transactional.** Use row locks and the existing
   reservation constraints; never bypass the ledger.
7. **No hardcoded production credentials.** Secrets come from environment
   variables; `.env.example` contains placeholders only.
8. **No fake buttons or dead features.** If an endpoint does not exist, do not
   render a control that implies it does. Document the gap instead.
9. **Emergencies escalate.** Assistant and UI copy must direct users to local
   emergency services; never give medical advice.
10. **Do not claim certification.** State that expert clinical/legal review is
    required.

## 2. Repository conventions

- Monorepo root: `D:\blood`.
- Backend project: `apps/api` (Django settings in `config/settings/`).
- Frontend: `apps/web` (Next.js App Router in `src/app/`).
- Python virtual environment: `.venv` at the repository root.
- Docs: `docs/`; AI notes: `ai/`; deployment: `infrastructure/`; scripts:
  `scripts/`.
- No git repository is initialised in the reference environment. If you
  initialise one, keep build artefacts and secrets out (see `.gitignore`).

## 3. Commands

### Backend (from `apps/api`)

```powershell
..\..\.venv\Scripts\ruff.exe check .
..\..\.venv\Scripts\python.exe manage.py check
..\..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\..\.venv\Scripts\python.exe -m pytest
```

### Frontend (from `apps/web`)

```powershell
npm run typecheck
npm run lint
npm test
npm run build
```

### Contracts

```powershell
# From apps/api
..\..\.venv\Scripts\python.exe manage.py spectacular `
  --file ../../packages/api-contracts/openapi.json --format openapi-json
```

Regenerate after any serializer/view change. CI fails on drift.

### All checks

```powershell
.\scripts\check.ps1            # full, including build
.\scripts\check.ps1 -SkipBuild # faster loop
```

## 4. Backend style

- Python 3.13, 4-space indentation, type hints on public functions where
  practical, `from __future__ import annotations` at the top.
- Keep business logic in `services.py`; views orchestrate and validate.
- Raise `DomainError` / `ConflictError` / `NotFoundError` from
  `common/exceptions.py` with a stable `code`.
- Use `transaction.atomic()` and `select_for_update()` for inventory and other
  concurrent writes.
- Prefer queryset filtering for access control, plus explicit object checks in
  services.
- Add a migration for every model change; never edit applied migrations.
- Keep raw SQL vendor-guarded (see the PostGIS migration).
- Log via the standard logger; do not log secrets or personal data.

## 5. Frontend style

- TypeScript strict; no `any` unless justified.
- Server state via TanStack Query; auth/session in Zustand (access token in
  memory only).
- Use existing primitives (`components/ui/primitives.tsx`) instead of new
  one-off widgets.
- Every data view needs loading, empty and error states.
- Use the design tokens (`bg-primary`, `text-muted-foreground`, etc.), not raw
  hex values, except where the token cannot express the intent.
- Keep pages accessible: labels, focus states, keyboard support, colour plus
  text.
- Do not store tokens in `localStorage` or render secrets.

## 6. Testing expectations

- Add a regression test for every bug fix.
- New endpoint: cover unauthenticated, wrong role, wrong facility, happy path
  and a conflict.
- New matching factor: update the exact breakdown assertion and bump
  `MATCHING_ALGORITHM_VERSION`.
- New assistant behavior: add a safety test before changing copy.
- Keep `ruff`, typecheck and lint clean with zero warnings.

## 7. Documentation

- Update the relevant doc when behavior changes. At minimum:
  - API change → `docs/architecture/api.md` + regenerate OpenAPI.
  - Schema change → `docs/architecture/database-schema.md` + migration.
  - Auth/permission change → `docs/architecture/auth.md` +
    `docs/security/threat-model.md`.
  - Matching change → `docs/architecture/matching.md` +
    `ai/matching-explainability.md`.
  - New limitation → `docs/operations/limitations.md`.
- Record verification results in `docs/operations/progress.md`.
- Keep the "not certified" language intact.

## 8. Security rules

- Never commit `.env`, secrets, tokens or real personal data.
- Validate and bound all user input (including radius, page size, file types).
- Do not add raw SQL, `eval`, shell calls or dynamic imports of user input.
- Treat the optional LLM and external providers as untrusted.
- Add or update audit logging for new privileged operations.

## 9. When something is incomplete

1. Do not fake it. Leave the feature out or clearly disabled.
2. Document the gap in `docs/operations/limitations.md` or
   `docs/operations/progress.md`.
3. State the next executable task and its verification command.
4. Prefer finishing a vertical slice safely over adding shallow breadth.

## 10. Definition of done

A change is done when:

- It works end to end through real services (no mocks in the product path).
- Authorization is enforced server-side.
- Sensitive actions are audited.
- Tests cover the new behavior.
- Backend and frontend checks pass.
- OpenAPI is regenerated if the API changed.
- Docs reflect reality, including limitations.
