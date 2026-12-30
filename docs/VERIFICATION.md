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

## Phase 1: pipeline and verification

Local checks on 31 December 2026, 02:03 IST, at commit `30879ac`.

| Check | Command | Result |
|---|---|---|
| All backend tests, with the private workbook present | `uv run pytest` | 153 passed |
| Backend tests in a fresh clone, without private files | `uv run pytest -rs` | 148 passed, 5 skipped |
| Independent check of the private workbook | `python scripts/verify_totals.py` | 210 figures compared, 0 different |
| Independent check of the fictional workbook | `python scripts/verify_totals.py <file> <expected>` | 154 figures compared, 0 different |
| The check notices one paisa | same, with one expected value changed | Failed and named the figure |
| Private workbook: jobs and all 12 issue counts | `python -m app.cli import-file` | All match the reference |
| A repeated import reuses the batch | same command again | Reused |
| Fictional files are the same on every run | `scripts/make_fixtures.py` twice | Identical |
| Frontend unit tests, types and browser login flow | `vitest`, `tsc`, `playwright` | 17 passed, no errors, 1 passed |
| Workbook SHA-256 | `shasum -a 256` | Unchanged |

The 5 skipped tests need the private workbook. They ran and passed where it is present.

## Phase 2: Data Hub

Local checks on 31 December 2026, 02:37 IST, at commit `f49ecca`.

| Check | Command | Result |
|---|---|---|
| All backend tests, with the private workbook present | `uv run pytest` | 180 passed |
| Unauthorized-access tests, which include every new endpoint automatically | `tests/test_access.py` | 8 passed, part of the 180 |
| Frontend unit tests, types and build | `vitest`, `tsc`, `vite build` | 27 passed, no errors |
| Browser flows with fictional files | `npx playwright test` | 6 passed |
| B1 to B4 and U1 on screen with the private workbook, signed in through the login page | private script, throwaway account and database | 28 of 28 checks passed |
| Independent check of the private workbook | `python scripts/verify_totals.py` | 210 figures compared, 0 different |
| Private words in files and history | private search script | 0 matches |
| Workbook SHA-256 | `shasum -a 256` | Unchanged |

**Deferred, not passed**, in addition to the Phase 0 list:

- Import the SAR workbook into the live database, only after every deferred login check has passed.
- On the live URL, a signed-out request for its records, quality report and CSV returns 401.
- Upload a file through the hosted app.
