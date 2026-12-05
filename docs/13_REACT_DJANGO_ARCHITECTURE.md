# React + Django architecture transition

## Source of truth

The application in this repository is FNET Susu Enterprise in Ghana. `studio_app/trd.md` is used as a technical architecture reference for React + TypeScript, Django REST Framework, PostgreSQL, versioned APIs, server-side permissions, and modular domain apps. Its Just Smile Empire product requirements, Liberia location, LRD/USD accounting rules, inventory and department-order workflows do not apply to FNET. FNET's Ghanaian susu rules and GHS ledger remain authoritative (`CLAUDE.md` and `docs/`).

## Current structure

- Django backend: `backend/` (`manage.py`, `config/`, `apps/`, `templates/`, `static/`, `tools/`). Django's current template/PWA workflows stay in place during the UI transition. The root `manage.py` forwards existing commands into this folder.
- Domain modules: `backend/apps/staff`, `backend/apps/banking`, `backend/apps/field`, `backend/apps/cashup`, `backend/apps/dashboard`, and `backend/apps/notifications`.
- React + TypeScript client: `frontend/` (Vite). Its dev server proxies `/api`, `/admin`, and `/static` to Django.
- Existing TRD reference application: `studio_app/`. It remains separate and must not be copied into the FNET runtime; it contains unrelated Just Smile business logic.

## Local setup

Backend (from repository root; the root launcher remains available for compatibility):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
python manage.py migrate
python manage.py runserver
```

Frontend (from `frontend/`):

```powershell
npm install
npm run dev
```

Set `DATABASE_URL` to a PostgreSQL connection string to use PostgreSQL. If unset, local development uses `backend/db.sqlite3` (the existing FNET demo database was moved there). A production deployment should use PostgreSQL, a managed secrets source, HTTPS, backups, and separate environments before launch.

For local PostgreSQL, start the included database and set the connection string in the same PowerShell session before running migrations:

```powershell
docker compose up -d db
$env:DATABASE_URL = "postgresql://fnet:local-dev-change-me@127.0.0.1:5432/fnet"
python manage.py migrate
```

## API transition

- New API routes are versioned under `/api/v1/`.
- `/api/v1/health/` is an unauthenticated liveness endpoint.
- `/api/v1/auth/me/` returns the authenticated staff member's display name, FNET role/rank, team, and role capabilities. The React workspace uses these server-provided capabilities to show relevant links.
- `/api/v1/field/accounts/` only returns customer accounts assigned to the signed-in field banker. `POST /api/v1/field/collections/` validates the input then calls FNET's existing `record_collection` service, preserving ledger, date-lock, method, and idempotency rules.
- The React field flow carries the CSRF token returned by the authenticated profile endpoint for session-authenticated payment posts. Existing Django field routes remain available for receipts and the current PWA.
- `/api/v1/cashups/` is cashier/manager scoped and uses the existing cash-up service. `/api/v1/day-close/` is manager scoped and uses the existing close service, including pending-approval and missing-cash-up blockers.
- `/api/v1/dashboard/overview/` and `/api/v1/reports/daily/` are management-only. The dashboard API and existing Django dashboard share `dashboard_summary`; daily reports aggregate the same collection ledger, include reversals, and cap date ranges at 90 days.
- `/api/v1/teller/` routes are cashier/manager scoped for account search, account history, counter deposits, withdrawals, and reversal requests. The write operations reuse FNET's existing banking services and protect duplicate client references.
- `/api/v1/approvals/` is management-only; decisions call the existing maker-checker service, which prevents a maker from checking their own request.
- `/api/v1/registrations/` supports officer-submitted customer onboarding and manager decisions; approvals create FNET customers and accounts through existing registration services.
- `/api/v1/loan-applications/` supports cashier-submitted requests and manager decisions. Approval records the decision only; it does not disburse funds.
- `/api/v1/complaints/` supports field-scoped complaint logging and cashier assignment/status updates.
- DRF defaults to authenticated session requests and page-number pagination. Add domain serializers, permission classes, and service-backed endpoints as each FNET module is migrated.
- Financial posting APIs must reuse FNET services and preserve immutable transactions, idempotency, maker-checker, field-officer scoping, and day-close locks. Do not expose generic CRUD for money records.
- Continue serving the current Django workflows until equivalent React screens and API operations are available.

## Next module sequence

1. Migrate customer onboarding, loans, complaints, and staff management.
2. Add report exports and finish React parity, then decide whether the legacy template UI can be retired.

Before production, choose and pin supported Django/PostgreSQL versions, finalize deployment and backup automation, add API/authentication rate limits and monitoring, and exercise the FNET-specific money workflow and permission tests against PostgreSQL.
