# LifeLink AI developer scripts (Windows PowerShell)

These scripts assume the repository layout used in this project:

- Python virtual environment: `.venv\Scripts\python.exe`
- Django project: `apps\api`
- Next.js app: `apps\web`

Run from any directory; each script resolves the repository root itself.

| Script | Purpose |
| --- | --- |
| `dev.ps1` | Start the Django ASGI/HTTP server and Next.js dev server. |
| `check.ps1` | Run backend lint/checks/tests and frontend typecheck/lint/tests/build. |
| `seed-demo.ps1` | Apply migrations and seed the labelled synthetic demo dataset. |
| `openapi.ps1` | Regenerate `packages/api-contracts/openapi.json`. |

For macOS/Linux equivalents, see `docs/operations/setup.md`.
