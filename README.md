# SAR Logistics

A dashboard, a data quality report and an enquiry tracker for SAR's weekly sales and operations review.

**Status:** login, the data pipeline, Home, the Data Hub (data quality report), the Dashboard and the CRM (enquiry tracker)
work locally. Nothing is deployed yet.

## Run it from a fresh clone

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 22.12 or newer.

```bash
docker compose up -d --wait              # local Postgres on port 5433
cp .env.example backend/.env

cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-user --username reviewer --role reviewer --shared   # asks for a password
uv run python -m app.cli create-user --username admin --role administrator          # 8 characters or more
uv run python -m app.cli import-file ../data/fixtures/workbook_fixture.xlsx
uv run uvicorn main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev                              # http://localhost:5173
```

The real workbook is private and isn't in this repository. The files in `data/fixtures` are fictional, with the same
layouts and the same kinds of problems.

## Tests

```bash
cd backend && uv run pytest                                   # real Postgres, separate test database
cd frontend && npm test                                       # units
cd frontend && npx playwright install chromium && npm run test:e2e    # complete flows in a browser
```

Tests that need the private workbook are reported as skipped when it isn't there.
`scripts/verify_totals.py` recalculates every total without using any of the app's code. With `--api <url>` it also signs
in and compares what the running app answers.
[docs/VERIFICATION.md](docs/VERIFICATION.md) records what was checked and when.

## Dashboard

Every figure comes from one list of cleaned jobs. One function applies the filters to it and one function adds it up, so the
cards, rankings, charts and job lists can't disagree. Clicking a zone, salesperson, trade lane, month or exception lists the
jobs behind it.

- **GP %** is total gross profit divided by total revenue. It is never an average of percentages.
- **Jobs without a salesperson** are counted in the totals and shown apart. They are not ranked.
- **"Checked" and "Cannot be checked"** are separate. A check that ran and found nothing shows 0. A check whose columns are
  missing names them and shows no number.
- **A filter whose column is missing** is disabled with the reason, and the API refuses it instead of ignoring it.

## CRM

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
2. **Not built:** accounts come from SAR's company sign-in, so joining and leaving is handled in one place.
3. **Not built:** "Owner" becomes a link to that person's account instead of text, so an enquiry can be handed over.
4. **Not built:** a zonal head reads their zone's enquiries, and a sales director reads all of them. Today nobody can read
   someone else's, not even an administrator.
5. **Not built:** Postgres row-level security repeats the same rule inside the database, so a mistake in one query can't
   show someone else's enquiries.

## Accounts and permissions

This goes beyond the brief. Every API route declares the permission it needs, and the server reads the user's permissions
from Postgres on each request, so a change applies at once. A test calls every route as every role.

- **Roles:** Administrator, Manager, Analyst, Salesperson and Reviewer. Someone with several roles has all their permissions.
- **Shared accounts**, like the reviewer's, can never hold an administrative permission or change their own password, so one
  reviewer can't lock the others out.
- **Nobody can gain access by themselves:** you can't change your own roles, give a permission you don't have, or control the
  account of someone who can do more than you. One active Administrator always remains.
- **Audit history:** sign-ins and changes are saved in the same transaction as the change. A database trigger refuses to
  change or delete them.
- **Passwords** have at least 8 characters and can't be a very common one.

## Data quality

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
