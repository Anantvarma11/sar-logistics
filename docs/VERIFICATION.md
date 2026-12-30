# Verification record

Evidence for each phase gate. Private figures are left out.

## Phase 0: foundation and login

Local checks on 31 December 2026, 01:38 IST, at commit `70a5f78`.

| Check | Command | Result |
|---|---|---|
| Backend tests, including every login and unauthorized-access test | `uv run pytest -q` | 25 passed |
| Tests refuse to run on the app's own database | `TEST_DATABASE_URL=<app database> uv run pytest` | Refused |
| Frontend unit tests | `npx vitest run` | 17 passed |
| Login flow in a browser | `npx playwright test` | 1 passed |
| Types and production build | `npx tsc --noEmit`, `npx vite build` | No errors |
| Local health check | `curl localhost:8000/api/health` | 200 |
| Private files are ignored | `git check-ignore` | All printed |
| Private words in tracked files and history | search for names, totals and addresses | 0 matches |
| Workbook SHA-256 | `shasum -a 256` | Unchanged |

Phase 0 closed on these local checks.

**Deferred, not passed.** Nothing is deployed. These run at the first deployment, planned after Phase 2, before any
SAR data is loaded online:

- `/api/health` returns 200 on the live URL.
- A private window sent to `/dashboard` reaches login.
- The reviewer can sign in and out on the live URL.
- `/api/auth/me` returns 401 after logout on the live URL.
- The hosted client-address header can't be set by a visitor, so the login limit holds.
