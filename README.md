# FNET Susu Platform

A Django web app (PWA) for **FNET Susu Enterprise**, Lashibi, Accra. It replaces **Zigloi micro-banking software** and the daily Excel tracker with one system for field collections, the office counter (teller), cash counting and balancing, customer accounts, loans and reports. It is also meant to prepare the business for its planned upgrade to **Lashibi Community Bank**.

> **Goal:** make collection, counting and balancing fast and error-free, so the team spends minutes on reconciliation instead of hours.

## What it does

| Module | In short |
|---|---|
| Field collection | Officers record each payment on their phone; the customer gets an SMS receipt; unpaid promises stay out of balances until collected |
| Customer onboarding | Officers submit new-customer requests; a separate manager approval creates the customer and account |
| Teller (office counter) | Deposits and withdrawals at the office, with a cash drawer per cashier |
| Cash-up and counting machine | The app knows what each officer should hand in; the counting machine fills in the note count; the app shows Balanced or Short |
| Accounts | Susu and savings products, balances, month-end payouts and one-day commission |
| Loans | Loan applications with maker-checker decisions; disbursement and repayments await FNET's loan rules |
| Customer service | Log customer complaints, assign follow-up, track resolution |
| Controls | Maker-checker approvals, GH¢80,000 cash cap alerts, an audit trail that can't be edited |
| Reports and KPIs | Daily mobilisation, officer and team performance, commission preview, customer statements, Community Bank readiness |

## Documentation

| File | Contents |
|---|---|
| [docs/01_PROJECT_OVERVIEW.md](docs/01_PROJECT_OVERVIEW.md) | Background, goals, who uses it |
| [docs/02_CURRENT_PROCESS.md](docs/02_CURRENT_PROCESS.md) | How the business works today and the pain points |
| [docs/03_REQUIREMENTS.md](docs/03_REQUIREMENTS.md) | Roles, modules and features |
| [docs/04_TECH_STACK.md](docs/04_TECH_STACK.md) | Django stack and why |
| [docs/05_DATA_MODEL.md](docs/05_DATA_MODEL.md) | Django models and rules |
| [docs/06_CASH_UP_AND_COUNTING_MACHINE.md](docs/06_CASH_UP_AND_COUNTING_MACHINE.md) | Cash-up flow and counting machine integration |
| [docs/07_SECURITY_AND_COMPLIANCE.md](docs/07_SECURITY_AND_COMPLIANCE.md) | Security, audit, Data Protection Act, Bank of Ghana |
| [docs/08_KPIS_AND_REPORTS.md](docs/08_KPIS_AND_REPORTS.md) | KPIs and reports |
| [docs/09_ROADMAP.md](docs/09_ROADMAP.md) | Build phases |
| [docs/10_OPEN_QUESTIONS.md](docs/10_OPEN_QUESTIONS.md) | Decisions still needed from FNET |
| [docs/11_REPLACING_ZIGLOI.md](docs/11_REPLACING_ZIGLOI.md) | Why and how this platform replaces Zigloi: features to match, migration, cut-over |
| [docs/12_CLOUD6_VS_ZIGLOI_STRATEGY.md](docs/12_CLOUD6_VS_ZIGLOI_STRATEGY.md) | Competitive analysis, Offer A (integrate) vs Offer B (replace), FNET brand and digital plan, CEO pitch |
| [CLAUDE.md](CLAUDE.md) | Project context for AI coding assistants |

## Tech stack (summary)

Django 5.2 · PostgreSQL (via `DATABASE_URL`) · Django REST Framework API · React + TypeScript (Vite) frontend · Django Admin and existing templates during migration · PWA · Brevo SMS + email · Web Serial API for the counting machine.

The React client lives in `frontend/`, and the Django project is organized under `backend/` (`apps/`, `config/`, `templates/`, `static/`). The root `manage.py` and `requirements.txt` remain as compatibility launchers. See [the architecture transition guide](docs/13_REACT_DJANGO_ARCHITECTURE.md) for setup and migration boundaries. `studio_app/trd.md` informs the technical structure only; its Just Smile and LRD/USD business rules are not FNET requirements.

## Run FNET (Windows)

Needs Python 3.11 or newer. Open a terminal in this folder (in VS Code: **Terminal → New Terminal**):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py setup_fnet --password <initial password>
python manage.py import_tracker "S&L Daily Tracker @ (11)-NOVEMBER, 2026 RBM.xlsx"
python manage.py runserver
```

`setup_fnet` creates FNET's real teams, staff logins and products (safe to re-run). `import_tracker` loads each officer's daily **Field Money** from every daily sheet of the S&L tracker (safe to re-run; names it cannot link to a login are listed). Every user must change the initial password.

| Username | Sees |
|---|---|
| `ceo` / `manager` | Dashboard, tracker history, approvals, day close, back office (`/admin`) |
| `cashier` | Teller, cash-up with the counting machine (USB, Chrome/Edge), cash position, Excel reports |
| `diana`, `betty`, `benedicta`, … | Field app (open on a phone) |

**SMS + email (Brevo):** set `BREVO_API_KEY` (and optionally `BREVO_SMS_SENDER`, max 11 characters) for SMS receipts, and `BREVO_SMTP_LOGIN` + `BREVO_SMTP_KEY` + `FNET_FROM_EMAIL` for password-reset email, then keep `python manage.py send_sms --loop` running next to the server. Without credentials, receipts wait in the outbox (Back office → SMS).

**Offline field app:** works on `localhost` and on HTTPS. On a plain `http://192.168…` address the phone cannot keep pages offline (browser rule), but payments made with network still work.

Run the tests with `python manage.py test`.

**Data:** officers, teams, areas and daily totals come from FNET's Excel tracker. Customers and accounts are registered in the system (field app → New customer, approved by a manager). Reports download as branded Excel files.

**To change the styling:** after editing templates, rebuild the CSS with `npx tailwindcss -c backend/tools/tailwind.config.js -i backend/tools/input.css -o backend/static/css/fnet.css --minify` (needs Node.js). The app has no internet dependencies: CSS and Chart.js are bundled.

## Status

Live build: field collection, teller, cash-up, approvals, day close, dashboard, statements, Excel reports, back office. See [docs/09_ROADMAP.md](docs/09_ROADMAP.md) for what comes next.
