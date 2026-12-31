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

**Deferred here, and run since.** These were planned for the first deployment, before any SAR data was loaded online. See [Live checks](#live-checks).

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

**Deferred here, and run since:** the import into the live database, the signed-out requests for its records, quality report and
CSV, and an upload through the hosted app. See [Live checks](#live-checks).

## Phase 3: Dashboard

Local checks on 31 December 2026, 03:07 IST, at commit `4688719`.

| Check | Command | Result |
|---|---|---|
| All backend tests, with the private workbook present | `uv run pytest` | 210 passed |
| Filter consistency: 25 random filter sets for each of 3 files, where cards, zones, zone codes, salespeople, months, branches, trade lanes and the job list must agree | `tests/test_dashboard.py` | Passed, part of the 210 |
| Unauthorized-access tests, which include `/dashboard` and `/shipments` automatically | `tests/test_access.py` | 8 passed, part of the 210 |
| Frontend unit tests, types and build | `vitest`, `tsc`, `vite build` | 38 passed, no errors |
| Browser flows with fictional files, including sidebar and Dashboard contrast in both themes | `npx playwright test` | 16 passed |
| A1 to A9 on screen with the private workbook, signed in through the login page | private script, throwaway account and database | 58 of 58 checks passed, 29 in each theme |
| Phase 2 on-screen checks again | private script | All passed |
| Independent check of the running local API | `python scripts/verify_totals.py --api` | 413 figures compared, 0 different |
| The same check after adding one paisa to one job in the throwaway database | same command | Failed, 14 figures named |
| Fresh clone, without private files: backend | `uv run pytest` | 199 passed, 11 skipped |
| Fresh clone: unit tests, build and browser flows | `vitest`, `vite build`, `playwright` | 38 passed, built, 16 passed |
| Private words in files and history | private search script | 0 matches |
| Workbook SHA-256 | `shasum -a 256` | Unchanged |

The 11 skipped tests need the private workbook. They ran and passed where it is present. The fresh clone includes the Phase 2
code, which had not been checked that way before.

**Deferred here, and run since:** `verify_totals.py --api` against the live URL, and the signed-out requests for `/api/dashboard`
and `/api/shipments`. See [Live checks](#live-checks).

## Phase 4: CRM, and Home

Local checks on 31 December 2026, 03:31 IST, on the code at commit `d6ec9ee`.

| Check | Command | Result |
|---|---|---|
| All backend tests, with the private workbook present | `uv run pytest` | 273 passed |
| Every pair of stages: 3 moves accepted, 13 rejected | `tests/test_crm.py` | Passed, part of the 273 |
| Two people moving the same enquiry at once: one succeeds and the other is told it changed | `tests/test_crm.py` | Passed, part of the 273 |
| Follow-ups at 23:59 and 00:01 India time | `tests/test_crm.py` | Passed, part of the 273 |
| Unauthorized-access tests, which include every CRM and Home endpoint automatically | `tests/test_access.py` | 8 passed, part of the 273 |
| Frontend unit tests, types and build | `vitest`, `tsc`, `vite build` | 38 passed, no errors |
| Browser flows with fictional files, in both themes and at phone width | `npx playwright test` | 23 passed |
| C1 to C4 on screen, including after closing and reopening the browser, and Home against the Data Hub, Dashboard and CRM | private script, throwaway account and database | 34 of 34 checks passed |
| Phase 2 and Phase 3 on-screen checks again | private scripts | All passed, 58 of 58 for the Dashboard |
| Independent check of the running local API | `python scripts/verify_totals.py --api` | 413 figures compared, 0 different |
| Fresh clone, without private files: backend | `uv run pytest` | 261 passed, 12 skipped |
| Fresh clone: unit tests, build and browser flows | `vitest`, `vite build`, `playwright` | 38 passed, built, 23 passed |
| Private words in files and history | private search script | 0 matches |
| Workbook SHA-256 | `shasum -a 256` | Unchanged |

The 12 skipped tests need the private workbook. They ran and passed where it is present.

**Deferred, not passed**, in addition to the lists above. Items that have run since are under [Live checks](#live-checks).

- C1 to C4 on the live URL, apart from the samples and the one stage change that were tried there.
- Home figures on the live URL match its Data Hub and CRM pages. The Dashboard has been compared.

# Enterprise extension

Work on the branch `enterprise`. Nothing was deployed when this section was written, so every live check was **deferred, not
passed**. What has run since is under [Live checks](#live-checks).

## E0: safe point

31 December 2026, 04:10 IST, at the tag `phase4-accepted` (commit `f5ff00a`). These counts are the baseline.

| Check | Result |
|---|---|
| Deployment state | None started: no project folder, no live settings file, no Git remote, nothing uploaded |
| Local database backup | Saved outside Git, restored into a scratch database, and every table's row count matches |
| Backend tests | 273 passed |
| Frontend unit tests and types | 38 passed, no errors |
| Browser tests | 23 passed |

## E1: new Home

31 December 2026, 04:12 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 278 passed |
| Each section, its empty state, one failing section, and exact agreement with the Dashboard, Data Hub and CRM services | Passed, part of the 278 |
| Frontend unit tests and types | 38 passed, no errors |
| Browser tests, including every "Needs attention" line opening a page with the same count, and 1440 × 900, 1024 and phone width in both themes | 28 passed |
| Home, CRM and C1 to C4 on screen with the private workbook | 36 of 36 checks passed |

**Older tests changed, and why.** Home was redesigned, so its address and rules stayed but its answer has a new shape.

- `tests/test_home.py` and `tests/e2e/home.spec.ts`: the three large blocks are gone. The tests now compare each new section
  with the same source pages.
- `tests/test_crm.py`: one line reads the CRM counts from their new place in the Home answer. What it checks is the same.

## E2: roles, permissions, audit history and passwords

31 December 2026, 04:23 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 320 passed |
| Every route as every role and as a signed-out visitor, from tables written by hand | Passed, part of the 320 |
| The six rules, two administrators removing each other at once (6 rounds each for roles and deactivation), audit rollback in both directions, the trigger, the password rule, and a permission removed during a session | Passed, part of the 320 |
| Migration up, down and up again on a copy of the local database | No lost rows. The existing account became Reviewer |
| Frontend unit tests and types | 39 passed, no errors |
| Browser tests | 30 passed |

**Older tests changed, and why**

- `tests/test_login.py`: the signed-in answer now includes roles and permissions, and the shortest password is 8 characters
  instead of 16. The specification changed both.
- `tests/conftest.py`, `tests/e2e_server.py`: test accounts now have a role. The browser tests' accounts are shared reviewer
  accounts, like the real one.
- `tests/unit/auth.test.tsx`: the pretend account has the new fields.

## E3: Settings, users and roles

31 December 2026, 04:36 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 333 passed |
| Frontend unit tests and types | 39 passed, no errors |
| Browser tests | 40 passed |
| One account from its first day to its last: password shown once, forced change, new role without signing in again, sign out everywhere, reset, deactivation | Passed, part of the 40 |
| Settings menu with the keyboard, Back, a refresh, direct links, remembered groups and phone width | Passed, part of the 40 |
| Text contrast on every settings page and the user panel, light and dark | At least 4.5 to 1 |

The browser tests found one real fault: a job title or email left blank was refused, because a form sends an empty text.
The server now saves it as "Not set", and a backend test covers it.

**Older tests changed:** none in what they check. `tests/e2e/access.spec.ts` takes one helper from the shared file.

## E4: My Profile and access requests

31 December 2026, 04:44 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 348 passed |
| Every allowed and refused move, two people deciding at once, one's own request, an approval that would break a rule, access right after approval, and limits on shared accounts | Passed, part of the 348 |
| Migration up, down and up again on a copy of the local database | No lost rows |
| Frontend unit tests and types | 39 passed, no errors |
| Browser tests, including a salesperson who asks for Analyst and opens the Data Hub without signing in again | 45 passed |
| Text contrast in both themes, and phone width, on every new page | At least 4.5 to 1, and nothing scrolls sideways |

**One addition to the specified table:** `target_name` keeps the name of the role that was asked for, so an old request still
makes sense after a custom role is deleted. A role with an open request can't be deleted.

**Older tests changed:** none in what they check.

## E5: Help Center and Support

31 December 2026, 04:51 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 362 passed |
| Who sees a support request, every move from every status, replies, refused forms, and no message text in the audit history | Passed, part of the 362 |
| The rule texts in the Help Center are the same as in `rules.py`, for R01 to R16 | Passed, part of the 362 |
| Migration up, down and up again on a copy of the local database | No lost rows |
| Frontend unit tests and types | 39 passed, no errors |
| Browser tests: one request from both sides with HTML shown as plain text, all five profile menu items, every guide's link, search, and steps marked when the account can't do them | 48 passed |

**Older tests changed:** none in what they check. The browser tests found that the profile menu stayed open over the page
after a link was chosen. It now closes.

## E6: Organization, Business Units, Teams and Project Access

31 December 2026, 05:08 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 372 passed |
| Every dataset route for direct access, access through a team, a deactivated team, removed access and no access | Passed, part of the 372 |
| Sample records added and removed, with the real rows counted before and after | Same counts, part of the 372 |
| Migration up, down and up again on a copy of the local database | No lost rows |
| Independent check of the private workbook, `python scripts/verify_totals.py` | 210 figures compared, 0 different |
| Independent check of the running local API as a shared reviewer, `--api` | 413 figures compared, 0 different |
| Private screen checks with the workbook: Dashboard, CRM and Home, Data Hub | 58, 36 and 28 passed |
| The workbook's SHA-256 | Unchanged |
| Frontend unit tests and types | 39 passed, no errors |
| Browser tests: a new user with no dataset asks for a project and gets it, loses it, and gets it through a team; a dataset moved between projects; the profile form; a reviewer who can change nothing; contrast and phone width | 54 passed |

**Older tests changed:**

- `test_requests.py`: the list of roles to ask for now comes with the projects, at `/access/requests/options`. What the
  test expects of each role is the same.
- `conftest.py` and `e2e_server.py`: test accounts get access to the project, as the migration does for existing users.
  Without it they would rightly see no dataset.
- `users.spec.ts`: three helpers moved to `helpers.ts`. No check changed.

Two browser tests change what every account sees, so they run after the others, in `projects.alone.spec.ts`.

## E7: Access Reviews, Company Sign-in, SSO & Security and Notifications

31 December 2026, 05:24 IST.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 399 passed |
| A full review, lines that are blocked or already gone, my own access, and a list that changed after it was shown | Passed, part of the 399 |
| Stricter session limits end a session that already exists, also a busy one | Passed, part of the 399 |
| Saving the SSO draft with every other network address blocked | Passed, part of the 399 |
| Each notice reaches only the right people, switches are respected, and a refused change leaves no notice | Passed, part of the 399 |
| Every route as every role and signed out, with 17 new routes | Passed, part of the 399 |
| Migration 0009 up, down and up again on a copy of the local database | No lost rows |
| Frontend unit tests and types | 40 passed, no errors |
| Browser tests: a review from start to CSV, limits, draft and history, notices from both sides, a reviewer who can change nothing, contrast and phone width | 61 passed |

**Older tests changed:**

- `settings.spec.ts`: it expected SSO & Security to say "This page isn't built yet". The page exists now, so the test
  expects its title.
- `test_data_hub.py`: the function against spreadsheet formulas moved to `app/core/spreadsheet.py`, because reviews use
  it too. Only the import changed.
- `conftest.py`: puts back the single rows for session limits and the SSO draft, as the migration does.

Nothing from the "cut first" list was cut, and no page is left as "Planned".

## E8: regression and handover

31 December 2026, 05:37 IST. The app's code is the same as at the end of E7. E8 added a browser test, screenshots and documents.

| Check | Result | At E0 |
|---|---|---|
| Backend tests, with the private workbook present | 399 passed | 273 |
| Frontend unit tests and types | 40 passed, no errors | 38 |
| Browser tests, run in a fresh clone | 65 passed | 23 |
| Every route as every role and signed out | Passed, part of the 399 | |
| Every page in `sweep.spec.ts`, as Administrator and as shared reviewer: keyboard, contrast and console errors in both themes at 1440 × 900, and phone width | Passed, part of the 65 | |
| A1 to A9 on screen with the private workbook, as a shared reviewer | 58 of 58 checks passed | |
| C1 to C4 and Home, in the same way | 36 of 36 checks passed | |
| B1 to B4 and U1, in the same way | 28 of 28 checks passed | |
| C5 | Read again in the README | |
| `python scripts/verify_totals.py` | 210 figures compared, 0 different | |
| The same with `--api`, as a shared reviewer | 413 figures compared, 0 different | |
| The workbook's SHA-256 | Unchanged | |
| A copy of the E0 backup upgraded to the newest version, signed in as the reviewer account already in it | 413 figures compared, 0 different | |
| Empty database: all migrations, then `alembic check` | No differences between the models and the database | |
| Fresh clone, following the README: both accounts, the fictional file, sample records added and removed, `npm ci`, build | Passed | |
| Backend tests in the clone | 386 passed, 13 skipped because they need the private workbook | |
| Mentions of connected, sync, email and test in the pages | Each one says it doesn't exist | |
| Private data in all files and the full history | 0 matches | |

**Different from the README in the clone:** it used the Postgres container that was already running, with a database of its
own, because two containers can't share port 5433. `docker compose up` wasn't run again.

**Found by the search:** three bytes inside a compressed screenshot happened to spell a private code. The picture showed only
fictional data. It was compressed again without changing a pixel, and the search itself was left as it was.

**Older tests changed since E0:** `conftest.py`, `e2e_server.py`, `test_crm.py`, `test_data_hub.py`, `test_home.py`,
`test_login.py`, `helpers.ts`, `home.spec.ts` and `auth.test.tsx`. The reasons are under the stage that changed each one.
One test was replaced: the browser test for the old Home blocks, by tests for the new sections. None is skipped.

**Not checked:** anything on a live address. Those checks are still **deferred, not passed**.

## Audit before the first deployment

31 December 2026, 06:45 IST, on the code at commit `fe7e502`. The audit started from `454b13d` and used fresh clones, scratch
databases and throwaway accounts.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 404 passed |
| Backend tests in a fresh clone at `454b13d`, without private files | 386 passed, 13 skipped |
| Frontend unit tests, types and production build | 43 passed, no errors |
| Browser tests | 67 passed |
| A second, separate script from the raw workbook, against the running API with 30 filter combinations | 417 comparisons, 0 different. After a change of one paisa, 34 were different |
| Every route signed out, with a made-up token and as five roles | 614 calls. One differs from the plain table, as the rule for shared accounts asks |
| Attempts to get past the access rules, unsafe input, and unusable files | 200 checks. One failed because of the local test server, and held in production mode |
| Nine rules broken on purpose in scratch copies | A test failed each time |
| The production build under the headers of `vercel.json`, on 10 pages | No console errors |
| Private data in all files and the full history | 0 matches |
| The workbook's SHA-256 | Unchanged |

**Found and fixed:** a Help Center sentence that wasn't true, a character the database refuses, two equal saves at the same
moment, a very wide sheet that kept the server busy, a double click that saved twice, the empty card on Home, the focus ring
after a mouse click, and two lines in the README. Each change in the app has a test that failed before it.

**Older tests changed:** one check was added to the layout test in `home.spec.ts`. Nothing was removed or weakened.

**Not checked:** anything on a live address. Those checks are still **deferred, not passed**.

## Preparing the deployment

31 December 2026. The tests and totals ran between 08:22 and 08:26 IST on commit `c85ae68`. The rehearsal and the interruptions ran at 07:50 in a
scratch clone, with fictional data and the same app code, before `uv.lock` was updated. All of it used throwaway Postgres
containers on this computer.

| Check | Result |
|---|---|
| Backend tests, with the private workbook present | 450 passed |
| Frontend unit tests, types and production build | 43 passed, no errors |
| Browser tests | 67 passed |
| `python scripts/verify_totals.py` | 210 figures compared, 0 different |
| The same with `--api`, as a shared reviewer, on a copy of the local database | 413 figures compared, 0 different |
| `uv lock --check` | Passed. `certifi` is now a direct dependency, and no version changed |
| Production settings against a Postgres with TLS | A trusted certificate with the right name connects. A wrong name, an unknown authority and no TLS are refused |
| The full order on one empty database: check, migrations, two accounts, fictional import, samples, website | Passed. `verify_totals.py --api`: 301 figures compared, 0 different |
| The same order on a database with one forgotten schema | Stopped at the check. No table was created |
| Migration killed, and its connection cut, inside 0008 | No table left. The check was clear again and the repeat reached 0009 |
| Import killed, stopped with Ctrl-C, and its connection cut, at the 50th of 100 jobs | No row left. The repeat loaded 100 jobs once, and another repeat reused them |
| Row values, passwords and addresses in the output of failed imports, uploads, migrations and logins | None |
| Files `.vercelignore` lets through, by Git's reading of the rules | 237, all from the repository. None of 17 planted private-looking files |

**Found and fixed:** a failed import or migration printed the database's error, with the values of the rows being saved. The
website didn't.

**First rehearsal not counted:** its script went on after the check had said STOP. It was repeated with a script that stops at
the first failure.

**A test that passed by luck:** the one for a missing setting failed on a computer with a local `.env`, because that file supplied
the setting. The test now ignores it. The app didn't change.

**Not checked when this was written:** anything on Neon or Vercel.

**A fault in the tests, found later:** in a fresh clone that follows the README, `TEST_DATABASE_URL` is only in `backend/.env`. Two
test files looked for it in the environment. The runs above had exported it, so they didn't show the fault. The app wasn't affected.

| `uv run pytest` in a fresh clone, with the variable not exported and no private files | Time (IST) | Result |
|---|---|---|
| Commit `5925c30`, only `test_failures.py` and `test_tls.py` | 10:01 | 11 failed, 1 error, 17 passed |
| Commit `1276510`, with the fix, the whole suite | 10:04 to 10:06 | 437 passed, 13 skipped because they need the private workbook |

These two runs used the README's steps, except that the test database was on a throwaway Postgres container.

## Live checks

31 December 2026, on https://sar-logistics.vercel.app, built by Vercel from `main` at `852b3d5`. The earlier sections describe what
was known when they were written, so some still say that nothing is deployed.

**Reported by Anant,** who did these on the live site:

| Check | Time (IST) | Result |
|---|---|---|
| Neon migrated, the reviewer and Administrator accounts created, and the SAR workbook imported | before 09:17 | Done |
| `python scripts/verify_totals.py --api` against the live site | 09:17 | 413 figures compared, 0 different |
| `live_check.py`, a private script, signed in as the shared reviewer: one cookie, named `__Host-`, `Secure`, `HttpOnly`, `SameSite`, with `Path=/` and no `Domain` | 09:38 | Passed |
| The same script: `/api/auth/me` is 200 signed in. After logout it is 401, with the old cookie and without one | 09:38 | Passed |
| The same script: Home's key figures, rows, quality score, months, zones and problem counts equal the Dashboard's | 09:38 | Passed |
| CRM samples added, one moved to Quoted, and still there after the browser was reopened | reported at 09:48 | Works |
| The fictional `shipments_fixture.csv` uploaded as Administrator | reported at 09:48 | 162 rows, 155 usable jobs, revenue ₹3,33,38,875.64 and gross profit ₹75,84,571.90. All four equal `expected_shipments.json` |

**Corrected:** the version of this record before this one listed the last two at 09:39, before they had really been done.

**Run by script, signed out:**

| Check | Time (IST) | Result |
|---|---|---|
| `/api/health` | 09:36 | 200 |
| The other 34 GET routes, including records, the quality report, the CSV files, enquiries and Home | 09:36 | 401 from each |
| `/`, `/login`, `/dashboard` and `/settings/users`, opened directly | 09:36 | The website, with the three security headers of `vercel.json` |
| `/`, `/dashboard` and `/settings/users` in a signed-out browser | 09:40 | Each one ends at the login page |
| A login sent from a foreign origin | 09:36 | 403 |
| Six wrong logins for the made-up name `limit-check` | 09:36 | 401 five times, then refused with 429 |
| The same with forged `x-forwarded-for`, `x-vercel-forwarded-for` and `x-real-ip` headers | 09:36 | Still 429 |
| Where the API runs | 09:32 | Singapore (`sin1`) |
| `/api/health`, ten times, one after another | 09:32 | Typical 262 ms, slowest 352 ms, none without an answer |

**Failed at first, and fixed:** at 09:19 the API ran in Washington, D.C. (`iad1`), far from the database, and `/api/health` took 2.4 and
then 2.1 seconds. The region was changed to Singapore in Vercel's settings and the site was deployed again. The code didn't change.

**Not explained:** in that first run, one login attempt with a forged `x-forwarded-for` header got no answer within 60 seconds. The same
request was refused in 2.7 seconds at 09:21, and it was refused again after the move to Singapore. The cause isn't known.

**Not as planned:** the workbook was imported before the login checks, and not after them.

**Still unchecked on the live site:**

- Home's figures against the Data Hub and CRM pages.
- The rest of C1 to C4, apart from the samples and the one stage change above.
- The settings pages, roles, requests, reviews, support and notices, as any account.
- Phone width, keyboard use and contrast. These passed locally only.
- How the app behaves with several people at once, or when Neon has been idle for a long time.
