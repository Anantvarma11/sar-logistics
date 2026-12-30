# Project rules

SAR Logistics: a dashboard, data quality report and enquiry tracker behind one login.

1. **Order:** correctness, then mandatory scope, then usability, then extras. Nothing optional until the
   submission is confirmed ready.
2. **Gates:** at the end of each phase, run its gate, show the real commands and output, and stop until told
   to continue. Never start a phase with a failing gate. Record evidence in `docs/VERIFICATION.md`.
3. **Honest reporting:** never say a test, deployment or check passed unless it ran in this session. Say what
   was skipped or failed.
4. **Never invent data:** no made-up dates, statuses, branches, modes, currencies, exchange rates, margin
   limits or business rules. A metric without its source columns is "Unavailable", never 0.
5. **Private data:** the source workbook, the assignment, real customer and salesperson names and real totals
   must not appear in Git, fixtures, screenshots, docs, logs, the login page or the JavaScript bundle.
   Passwords, hashes, session tokens and database addresses are secrets and follow the same rule.
   Before every commit, run `git status` and check the staged files.
6. **Original file:** never modify the workbook. Compare its SHA-256 before and after.
7. **Ask first** before creating the GitHub repo, the first push, creating or connecting a cloud service, the
   first production deployment, and anything that costs money. Never send email.
8. **Git:** small commits as each behaviour works, with its tests. Never squash, rewrite or backdate history.
9. **AI log:** update `AI_LOG.md` when something happens, not at the end. Never invent an entry.
10. **Atlas Hotels** is a read-only reference for pipeline and API structure. Never modify it.
11. **Keep it simple:** no queues, microservices, state libraries or abstractions that no requirement needs.
    Every file must be explainable on a 45-minute call.

## Conventions

- Money is integer paise in the database and API. Use `Decimal` for parsing, never float arithmetic.
- Every row received ends up accepted, excluded or held. No row disappears silently.
- Never edit expected values to make a test pass. Find the cause.
- API routes are protected by default. Only health and login are public.
- Routers check input, call a service and return a schema. Business rules live outside routers.
- "Today" is the date in `Asia/Kolkata`, from the injectable clock.
- Tests use `TEST_DATABASE_URL`, which must differ from `DATABASE_URL`.
