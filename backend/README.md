# FNET Django backend

This folder contains the Django project, FNET domain apps, server-rendered templates/PWA assets, and local SQLite demo database. The React client is in `../frontend/`.

Run from the repository root with `python manage.py <command>` or from this folder with `python manage.py <command>`. Install dependencies with `pip install -r backend/requirements.txt`. Configure PostgreSQL with `DATABASE_URL`; if it is unset, development uses the ignored `backend/db.sqlite3` database.

Business logic belongs in domain `services.py` modules. Financial writes must keep the immutable-ledger, idempotency, maker-checker, field scope, and day-close rules in `../CLAUDE.md` and the FNET requirements docs. API routes are versioned under `/api/v1/`. `/api/v1/auth/me/` returns the authenticated staff member's own role and team context; `/api/v1/field/accounts/` lists only their assigned customer accounts; `POST /api/v1/field/collections/` delegates posting to `apps.banking.services.record_collection`; `/api/v1/cashups/` delegates denomination reconciliation to `apps.cashup.services.save_cashup`; `/api/v1/day-close/` delegates ledger locking to `apps.banking.services.close_day`; `/api/v1/dashboard/overview/` shares calculations with the server-rendered dashboard; `/api/v1/reports/daily/` returns ledger-based daily collections for a maximum 90-day range; teller endpoints reuse deposit, withdrawal, and reversal services; and `/api/v1/approvals/` uses the maker-checker decision service.

New React back-office API flows include customer registrations, loan applications, and complaints. Registrations and loans use FNET's existing submit/decision services; complaint updates use the customer service module. Loan approval does not disburse funds.
