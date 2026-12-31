# AI log

How AI was used to build this project, including where it was wrong. Claude Code wrote most of the code.
Entries are added when something happens.

Prompts 1 and 4 each point to a specification file. Claude drafted both files from my requirements and decisions.

## Prompts

### 1. Starting the build (31 December 2026)

> Read data/private/BUILD_PROMPT.md and follow section 17.

The file is the full specification for this project: scope, data rules, security rules, phases and gates. It stays
out of this repository because it contains figures from the source workbook.

### 2. Asking for a full read of the source files (planning stage)

> Read the entire assignment PDF and inspect every sheet in the Excel workbook, especially the raw-data sheet.

From the same message:

> Verify these observations yourself. Never fabricate missing data, KPIs or business rules. Explain how unavailable metrics will be
> represented.

The first look at the data had been a quick automatic pass. This prompt led to the second pass that found the issues
described in mistake 2.

### 3. Deciding how uncertain data is treated (31 December 2026)

> I accept your three choices (blank currency held, blank required fields under R15, the R12 gap limit). Record them in
> the README as assumptions, and show held jobs and the reason in the Data Hub, so nothing disappears silently.

Claude had listed three choices the specification left open instead of making them quietly. This answer turned them into
documented assumptions, and led to the "Left out of the totals" section of the Data Hub.

### 4. Extending the app without deploying it (31 December 2026)

> Read data/private/ENTERPRISE_PROMPT.md in full. Confirm Git ignores it, then follow it from section 12. My answers are in
> the table at the top.

The file is the specification for the work under "Beyond the brief" in the README. It also set the limits: nothing leaves this
computer, no page may pretend to be connected to something, and the main branch stays ready to submit after every stage.

### 5. An audit before the deployment (31 December 2026)

> I think we should first run an audit prompt. Then, if everything comes green, then we will proceed to The deployment process.

This led to the audit that found mistake 11.

## Mistakes the AI made

Mistakes 1 and 2 come from an automatic first pass that ran when the files were uploaded, before any prompt was written
by hand. Claude's project assistant wrote the instruction for that pass itself. The part about the data read:

> What the dataset contains: sheets, columns, size, and data problems that would affect the work.

### 1. Date misread (planning stage, before this repository existed)

- **What the AI produced:** Claude's first profiling script tried day first on every date written with slashes,
  so it read `01/08/2026` as 1 August 2026.
- **How it was noticed:** during the same pass, the monthly count showed a single job about four months after all the others.
- **Correction:** other slash dates in the same file, such as `03/20/2026`, can only be month first. Read the same
  way, the date is 8 January 2026. The pipeline now decides the order from proof within each file, and flags
  every date that could be read two ways.
- **Prompt:** the automatic instruction quoted above, written by Claude's project assistant.
- **Evidence:** `test_a_slash_date_follows_the_proof_in_its_file` in `backend/tests/test_normalization.py`.

### 2. Issues missed (planning stage, before this repository existed)

- **What the AI produced:** Claude's first summary of the data didn't report a six-letter port code, LCL jobs with
  several containers, or gaps in the shipment ID sequence.
- **How it was noticed:** a second pass, started by prompt 2, checked code lengths and ID gaps and found them.
- **Correction:** each became a named rule with its own count.
- **Prompt:** the automatic instruction quoted above, written by Claude's project assistant.
- **Evidence:** rules R09, R10 and R12, with `test_single_row_rules` and
  `test_r12_names_missing_numbers_and_a_duplicate_in_their_place` in `backend/tests/test_rules.py`.

### 3. Test safety guard tripped on its own setup (31 December 2026)

- **What the AI produced:** a test setup that refuses to run against the app's own database. The first login tests
  imported that setup file under a second name, so it ran twice. The second run saw the settings changed by the first,
  and stopped every test.
- **How it was noticed:** running the login tests for the first time gave two collection errors instead of results.
- **Correction:** `backend/tests` became a package, so the file loads once. The guard itself wasn't loosened, and was
  run again with the wrong database to confirm it still refuses.
- **Prompt:** the same one as prompt 1.
- **Evidence:** `backend/tests/__init__.py` and `backend/tests/conftest.py`.

### 4. A real total almost entered the public repository (31 December 2026)

- **What the AI produced:** tests for reading amounts that used the sample values listed in the specification. One was
  the real revenue total from the private workbook, and another was a real cell. All 57 tests passed.
- **How it was noticed:** the values were compared with the private totals before the commit. Passing tests said
  nothing about it.
- **Correction:** every sample amount and zone code was replaced with an invented one before committing. The privacy
  search that runs before each push now also covers real zone codes, shipment IDs and amounts typed as text.
- **Prompt:** the instruction to start Phase 1, given after Phase 0 was accepted: "If the local Phase 0 checks still
  pass, start Phase 1 (pipeline and verification) without waiting."
- **Evidence:** `backend/tests/test_normalization.py` has only invented amounts, in every commit.

### 5. A known currency shown as "Unavailable" (31 December 2026)

- **What the AI produced:** the Data Hub listed every optional column the file lacks as "Unavailable", including
  Currency. The supplied workbook has no currency column, but its headings say "(INR)", so its currency is known.
- **How it was noticed:** by looking at screenshots of the page. All tests passed, because none asked the question.
- **Correction:** the page now says where the currency comes from: a column, the headings, or the person who uploaded
  the file. The same look at the screens found that filtering records to an amount problem left the amount columns out of
  view, so they moved next to the date.
- **Prompt:** the request to check the Data Hub "in a real browser with the SAR workbook, signed in through the login
  page".
- **Evidence:** `currency_source` in `backend/app/reporting/batches.py`, checked in
  `test_a_rule_that_could_not_run_is_not_reported_as_finding_nothing` and `test_upload_problems_are_explained`.

### 6. All on-screen checks passed while a column was cut off (31 December 2026)

- **What the AI produced:** a Dashboard and a browser script that checked it with the private workbook. All 58 checks
  passed, including "KPIs, zone ranking and exception counts are visible without scrolling".
- **How it was noticed:** by looking at the screenshots afterwards. The last column of the zone ranking ran past the edge
  of its box. The check had only measured the box, not whether the table fitted inside it.
- **Correction:** the layout was changed so that the whole table fits, and the check now fails if any column is hidden.
- **Prompt:** "KPIs, zone ranking and exception counts must be visible at 1440 x 900 without scrolling."
- **Evidence:** the `scrollWidth` check in `frontend/tests/e2e/dashboard.spec.ts`.

### 7. Times in the verification record were written from memory (31 December 2026)

- **What the AI produced:** two gate records that said 04:32 and 05:05. The gates had really passed at about 04:12 and
  04:23. The results next to them were real, but the times were guesses.
- **How it was noticed:** the second time looked late, so the AI compared both with the clock and the commit times.
- **Correction:** both times now match the commits. The mistake stays visible in the history. Later times come from the
  clock when the record is written.
- **Prompt:** "Record gates in `docs/VERIFICATION.md` and real AI mistakes in `AI_LOG.md` as they happen."
- **Evidence:** the commit that adds this entry, compared with the two commits before it.

### 8. Two form faults that only a real browser showed (31 December 2026)

- **What the AI produced:** forms for adding a user and asking for access. The API refused a job title left blank, because a
  browser sends an empty text and not "nothing". After a request was sent, the page still asked "Leave without saving?",
  because the flag for unsaved changes was cleared a moment too late.
- **How it was noticed:** the backend tests passed, since they never sent a blank box. The browser tests for a whole visit
  failed on both.
- **Correction:** the API saves a blank optional box as "Not set". One shared hook now holds the flag and clears it at once.
- **Prompt:** "Add user: display name, username, job title, roles", and "Warn before leaving a form with unsaved changes."
- **Evidence:** `test_boxes_left_blank_are_saved_as_not_set`, `useUnsaved` in `frontend/src/components/form.tsx`, and
  `frontend/tests/e2e/requests.spec.ts`.

### 9. "30 Dec" for something made on 31 December (31 December 2026)

- **What the AI produced:** the Project Access page showed when access was given and when a dataset was loaded, using
  the function for plain calendar dates. The server stores moments in UTC, so before 05:30 in India the page showed the
  day before.
- **How it was noticed:** by looking at a screenshot taken at 05:04 on 31 December. It said 30 December. No test failed.
- **Correction:** both places now use the function for moments, which always shows India time, and a browser test
  expects the time as well as the date. The other pages were searched and were right.
- **Prompt:** "'Today' is the date in `Asia/Kolkata`."
- **Evidence:** `frontend/src/features/org/ProjectCard.tsx` and `frontend/tests/e2e/org.spec.ts`.

### 10. History lines that named a status as if it were a person (31 December 2026)

- **What the AI produced:** when team and project events were added to the activity lists, the wording took the person's
  name from a detail called "to". Request and enquiry events use the same word for a new status, so an approval would
  have read "Access request approved: approved, Analyst".
- **How it was noticed:** the AI saw it while reusing the function for the audit history, after it had been committed.
  No test covered the wording.
- **Correction:** only team and project events name a person, and a unit test now covers each kind of line.
- **Prompt:** "Audit history for `access.view`: filters by person, action and date."
- **Evidence:** `frontend/src/features/access/history.ts` and `frontend/tests/unit/history.test.ts`.

### 11. The Help Center told people to click things that can't be clicked (31 December 2026)

- **What the AI produced:** a guide that said "Select a job count, a month in the chart or a line under 'Needs attention' to
  see the jobs behind it". Job counts are plain text, and so are the bars of the chart. The names in the rankings and the
  months in the table are what opens a list.
- **How it was noticed:** an audit before the first deployment compared every sentence of the guides with the running app.
  The tests had passed, because they only checked that the guides open and that their links work.
- **Correction:** the guide names the three ways that work, and a browser test now uses each of them.
- **Prompt:** "You didn't build it, so trust nothing that says 'passed' … until you have checked it yourself. Try to prove the
  app wrong."
- **Evidence:** `frontend/src/features/help/guides.ts` and the last test in `frontend/tests/e2e/dashboard.spec.ts`.

### 12. A failed import printed the rows it was saving (31 December 2026)

- **What the AI produced:** a command line that caught only the errors it expected. When the database connection was cut during
  an import, Python printed the whole database error, including the values of the rows being saved. A failed migration did the
  same. The website already logged only the kind of error.
- **How it was noticed:** the AI cut the connection on purpose while rehearsing the deployment with fictional data. An existing test
  checked that logs hold no cell values, but only for an import that works.
- **Correction:** commands and migrations now name the kind of error and the line of code, and nothing else. New tests make
  imports, uploads, migrations and logins fail in real processes, and search everything they print.
- **Prompt:** "Then interrupt a migration and an import halfway. Confirm that each leaves a clean state or can be repeated safely."
- **Evidence:** `backend/app/core/errors.py`, `backend/migrations/env.py` and `backend/tests/test_failures.py`.

### 13. New tests failed for anyone who followed the README (31 December 2026)

- **What the AI produced:** two test files, written with the fix for mistake 12 and the certificate check, that read
  `TEST_DATABASE_URL` from the environment. The README puts it only in `backend/.env`. The test setup read that file but didn't pass
  the value on, so `uv run pytest` in a fresh clone gave 11 failures and 1 error.
- **How it was noticed:** Claude, in a separate planning chat, followed the README on a fresh clone.
- **Why earlier runs missed it:** to split the tests over several throwaway databases, Claude's scripts exported the variable for every
  run. The last run that followed the README in a fresh clone was made before these two files existed, and it wasn't repeated.
- **Correction:** the test setup now passes the value on. The whole suite was run again in a fresh clone, with the variable only in
  `backend/.env`.
- **Prompt:** "Test with a local Postgres that uses TLS: a trusted certificate with the right name connects, while the wrong name, an
  untrusted certificate and no TLS all fail."
- **Evidence:** `backend/tests/conftest.py`, and "Preparing the deployment" in `docs/VERIFICATION.md`.
