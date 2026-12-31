# SAR Logistics

A dashboard, a data quality report and an enquiry tracker for SAR's weekly sales and operations review.

**Live link:** https://sar-logistics.vercel.app

**Status:** live since 31 December 2026, with SAR's workbook loaded. The sign-in details are in the submission email, not here.

| Home | Dashboard |
|---|---|
| ![Home: key figures and what needs attention](docs/screenshots/home.png) | ![Dashboard: zone ranking and exceptions](docs/screenshots/dashboard.png) |
| **Data Hub** | **CRM** |
| ![Data Hub: every data issue with its count](docs/screenshots/data-hub.png) | ![CRM: enquiries and follow-ups](docs/screenshots/crm.png) |

The screenshots show the fictional test file and sample enquiries, not SAR's data.

## Run it from a fresh clone

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 22.12 or newer.

```bash
docker compose up -d --wait              # local Postgres on port 5433
cp .env.example backend/.env

cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-user --username reviewer --role reviewer --shared   # asks for a password of 8 or more
uv run python -m app.cli create-user --username admin --role administrator --display-name "SAR Administrator"
uv run python -m app.cli import-file ../data/fixtures/workbook_fixture.xlsx
uv run uvicorn main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev                              # http://localhost:5173
```

Then sign in at http://localhost:5173 with the reviewer or admin account made above.

- The first two accounts can open the shared dataset. A user added later in the app needs access under **Settings, Project
  Access** as well as a role.
- `uv run python -m app.cli seed-sample-org` adds fictional people and teams, all labelled "Sample", to try out the settings
  pages. `remove-sample-org` takes them away again and leaves real records alone.

The real workbook is private and isn't in this repository. The files in `data/fixtures` are fictional, with the same
layouts and the same kinds of problems.

## What was asked, and what the file could support

SAR asked for three things: a dashboard for the weekly review, a data quality report, and a tracker for new enquiries.

The supplied workbook has 11 columns: job number, date, zone, customer, salesperson, trade lane, shipment type, containers,
revenue, cost and gross profit. It has no branch, mode, direction, currency, invoice date, payment date or status. So:

| Works with the supplied file | Built and tested, but waits for the columns |
|---|---|
| Revenue, cost, gross profit, GP % and jobs, by zone, month, salesperson and trade lane | The same by branch, mode and direction |
| Negative margin, missing salesperson, missing customer, missing amounts | Unpaid for more than 60 days, delivered with no invoice, days from invoice to payment |

The app shows the second column as "Unavailable" or "Cannot be checked", never as 0. A file with those columns can be uploaded
in the Data Hub without a code change. Tests do that with a fictional CSV.

## Part A: Dashboard

Every figure comes from one list of cleaned jobs. One function applies the filters to it and one function adds it up, so the
cards, rankings, charts and job lists can't disagree. Clicking a zone, salesperson, trade lane, month or exception lists the
jobs behind it.

- **GP %** is total gross profit divided by total revenue. It is never an average of percentages.
- **Jobs without a salesperson** are counted in the totals and shown apart. They are not ranked.
- **"Checked" and "Cannot be checked"** are separate. A check that ran and found nothing shows 0. A check whose columns are
  missing names them and shows no number.
- **A filter whose column is missing** is disabled with the reason, and the API refuses it instead of ignoring it.

## Part B: Data quality

The full report is a page in the app: **Data Hub**. It shows every issue with example rows, what was done and why, how each
step changes revenue and gross profit, and what to send back to branches. The rules are in
[backend/app/validation/rules.py](backend/app/validation/rules.py).

- Every row is saved exactly as it was in the file before anything is cleaned.
- Every row ends up **counted**, **excluded** (an exact copy of another row) or **on hold** (a question needs an answer).
  The three always add up to the rows received.
- Rows left out of the totals are listed with the reason.
- A value that can't be read is left empty. It is never replaced with 0 or a guess.
- A column the file doesn't have is shown as "Unavailable", never 0.

### Assumptions

SAR should confirm these. The first three don't change any figure in the supplied workbook.

1. **Blank currency.** If a file has a currency column and a row leaves it empty, the job is put on hold. It is not
   assumed to be INR.
2. **Blank required values.** An empty zone, job number, job date, revenue or cost is reported under rule R15. The job still
   counts wherever its other values allow.
3. **Gaps in job numbers.** Missing numbers are reported only when at most one is missing for every ten present.
   Otherwise the numbers probably don't run in sequence, and a gap means nothing.
4. **Text dates.** A date that could be read two ways follows the order proven by other dates written the same way in the same
   file. It is also flagged for confirmation. Without proof it stays empty.
5. **Gross profit** is always revenue minus cost. The file's own figure is only used for comparison.
6. **Other currencies** are put on hold, because SAR hasn't given exchange rates.
7. **Cancelled jobs**, when a file has a status column, are included in the totals and counted separately as a question.
8. **Direction and mode.** The supplied workbook has neither column. Its FCL and LCL types and its Indian ports of origin
   suggest sea exports, but that is only an inference, so it isn't written into the data.
9. **Unpaid for more than 60 days** is counted to the latest date in the file, not to today, because the file is a snapshot.
   The Dashboard shows that date under "Needs attention". A job with an invoice or payment date that can't be read is not judged, and the page
   says how many there are.
10. **Origin and destination** inside one trade lane column are shown as "Combined", and the codes are not split or corrected.

## Part C: CRM

An enquiry has a customer, contact, mode, origin, destination, expected volume, follow-up date and owner. It is saved in
Postgres.

- **Moves:** New to Quoted, then Quoted to Won or Lost. The server refuses anything else, and every move is kept in the
  enquiry's history. If two people move the same enquiry at once, the first move counts and the second person is told.
- **Follow-ups:** overdue, due today and upcoming use the date in India, wherever the server or the visitor is. Won and lost
  enquiries never appear there.
- **Samples** are fictional and carry a "Sample" label.

### Who can see an enquiry today

Each enquiry stores the account that created it, and every query filters by the signed-in account. So each person with their
own account sees only their own enquiries, and gets "not found" for anyone else's. That is tested.

SAR's reviewers share one account, so they see the same enquiries. "Owner" is only a text field. **It doesn't control who
can see anything.**

### What I would use in production

**Storage:** a managed Postgres database, as here, with automatic backups and point-in-time recovery, encrypted storage, and
separate databases for testing and production. Enquiries are small, related records with rules about how they change, which
suits a relational database. A spreadsheet or the browser's own storage could not enforce those rules or be shared safely.

**Each salesperson sees only their own enquiries:**

1. **Built:** each person has their own account and roles, and the server filters enquiries by the account that added them.
2. **Not built:** accounts come from SAR's company sign-in, so joining and leaving is handled in one place. The app has a
   page to note down what that needs, but it connects to nothing.
3. **Not built:** "Owner" becomes a link to that person's account instead of text, so an enquiry can be handed over.
4. **Not built:** a zonal head reads their zone's enquiries, and a sales director reads all of them. Today nobody can read
   someone else's, not even an administrator.
5. **Not built:** Postgres row-level security repeats the same rule inside the database, so a mistake in one query can't
   show someone else's enquiries.

## Architecture

| Part | Choice | Why |
|---|---|---|
| Website | React, TypeScript, Tailwind | A single-page app with typed answers from the API |
| API | Python, FastAPI | The same language as the data cleaning |
| Cleaning | Pandas and openpyxl to read, plain functions for the rules | Each rule can be read and tested alone |
| Database | PostgreSQL | Raw rows, clean rows, issues and enquiries are related, and must be saved together or not at all |

One uploaded file goes through named steps in one transaction: read, save the raw rows, clean, check the rules, save the
result. The same file with the same choices is recognized and not processed twice. Money is stored as whole paise, so nothing is
rounded on the way. There are no background jobs, queues or caches, because nothing here needs them.

**Taken from my earlier project [Atlas Hotels](https://github.com/Anantvarma11/atlas-hotels):** one entry point with named steps,
raw records kept beside clean ones, most queries kept out of the routes, and a request ID on every answer. **Changed for finance:** raw
rows are saved before cleaning and not after, no row is dropped silently, amounts are never decimals with rounding errors, and
two records that disagree are put on hold where Atlas would pick one. Its matching by similarity isn't used at all.

## Login, sessions and private data

- **Every page and API route needs a login**, except the login page and a health check. Tests call every route signed out and as
  every role.
- **The browser holds only a random session token**, in a cookie that scripts can't read. The database keeps its hash. Passwords are
  stored as Argon2id hashes.
- **Wrong passwords:** after 5 in 15 minutes, the next try has to wait. Every failure shows the same message.
- **Sessions** end after 2 hours without use and after 12 hours in any case. An administrator can only make that stricter.
- **Uploads** can be opened only by the account that uploaded them.
- **SAR's workbook, names and totals are not in this repository**, its history, its logs or the website's code.
- **In production, every database connection checks the server's certificate and name.** The app, the migrations and the command line
  refuse to run without that check, whatever the database address says.
- **When something fails, only the kind of error and the line of code are logged.** The error's own text is left out, because Postgres
  quotes whole rows in it.

**Why the reviewer login is shared and mostly view-only.** SAR's reviewers get one login, so nobody has to wait for an account. They
can use the Dashboard, Data Hub and CRM in full, and look at every settings page about the organization and access. They can't
change those settings, because one visitor could then lock the others out.

## Beyond the brief

SAR didn't ask for this. It is here because the enquiry tracker needs individual accounts sooner or later. Every permission is
checked by the API, and hiding a button is only for convenience.

- **Users, roles and permissions.** Administrator, Manager, Analyst, Salesperson, Reviewer and custom roles. Permissions are read from
  Postgres on each request, so a change applies at once. Nobody can change their own roles, give a permission they don't have, or
  control the account of someone who can do more. One active Administrator always remains. A shared account can never hold an
  administrative permission.
- **Projects.** A shared dataset belongs to a project. A user opens it only when they, or a team they are in, have access. For anyone
  else it doesn't exist.
- **Requests and reviews.** People can ask for a role or project, and someone else decides. An access review lists who has what, shows
  exactly what will change, and then removes it all together or not at all.
- **Organization, business units and teams**, typed in by hand. The workbook's zones were not turned into business units.
- **Security.** Session limits, and an audit history whose entries the database refuses to change or delete.
- **Help, support requests and notices**, all inside the app.

**Not connected:** company sign-in, email, SMS, an HR system or an outside help desk. No page claims otherwise, and nothing in the app
contacts one of them.

## Tests

```bash
cd backend && uv run pytest                                   # real Postgres, separate test database
cd frontend && npm test                                       # units
cd frontend && npx playwright install chromium && npm run test:e2e    # complete flows in a browser
```

Tests that need the private workbook are reported as skipped when it isn't there. The certificate tests start their own Postgres
container for a few seconds, and are skipped without Docker, OpenSSL or the `postgres:16` image.
`scripts/verify_totals.py` recalculates every total without using any of the app's code. With `--api <url>` it also signs
in and compares what the running app answers.
[docs/VERIFICATION.md](docs/VERIFICATION.md) records what was checked and when.

## Deployment

GitHub holds the code. Vercel builds `main` and runs the website and the API as two services under one address, as
[vercel.json](vercel.json) describes. [.vercelignore](.vercelignore) lists the files they need. The database is Postgres on Neon. The
API's functions run in Singapore (`sin1`), which is a setting in Vercel and not in this repository.

The live database is changed only by hand, from a trusted machine. `python -m app.preflight` looks at it in a read-only
transaction and ends with `CLEAR TO MIGRATE` or `STOP`, and the migrations run only after the first. What was checked on
the live site, and what wasn't, is in [docs/VERIFICATION.md](docs/VERIFICATION.md#live-checks).

## Limitations

- **Some checks haven't run on the live site.** They are listed in [docs/VERIFICATION.md](docs/VERIFICATION.md#live-checks).
- **No company sign-in, row-level security, email or HR sync.** Users are added by hand, and a temporary password has to be passed on
  by hand.
- **"Owner" of an enquiry is text.** Enquiries can't be handed over, and nobody can read someone else's.
- **Reminders** appear only when someone opens the app. There are no scheduled jobs.
- **Uploads** are limited to 2 MB, 5,000 rows and 100 columns.
- **Rupees only.** Jobs in another currency are put on hold.
- **The branch, mode, invoice and payment views** have only been tested with fictional data, because the supplied file has none.

## Open questions for SAR

1. What is the correct code for each port that is flagged?
2. What does the containers column count on LCL jobs?
3. Are zone codes that share a city separate offices, or repeats of the same one?
4. Were the jobs with missing numbers cancelled, never used, or lost?
5. Is the date in the file the shipment date or the booking date? The file calls it the shipment date.
6. Can branches export invoice dates, payment dates and the status of a job? Those unlock the unpaid and uninvoiced checks.
7. Which exchange rates should be used if a file has other currencies?

## With another week

1. Finish the remaining live checks, and watch a zonal head read the Dashboard.
2. Get the answers above, and a file with the missing columns.
3. Connect SAR's company sign-in, and retire the shared login.
4. Link each enquiry to its owner's account, let zonal heads read their zone, and add row-level security in Postgres.
5. Compare two weekly files, so that the review starts with what changed.

## AI use

[AI_LOG.md](AI_LOG.md) has real prompts, and the mistakes the AI made with how each was found.
