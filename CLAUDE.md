# CLAUDE.md: Project Context for AI Coding Assistants

## What this is

A Django web app (PWA) for **FNET Susu Enterprise** (Lashibi, Accra): field susu collection, office teller (deposits and withdrawals), cash-up with a counting machine, accounts, loans and reports. The business is preparing to become **Lashibi Community Bank**. Read `README.md` and `docs/` first.

## Stack

Python 3.12+, Django 5, PostgreSQL, Django Admin, templates + HTMX, PWA (service worker + IndexedDB), DRF, Celery + Redis, Brevo SMS + email, Web Serial API for the counting machine. Tests use pytest-django.

## Non-negotiable rules for money code

1. **Never update or delete a `Transaction`.** Fix mistakes with a reversal + a new entry, through `ApprovalRequest`.
2. Use `Decimal` and `DecimalField(max_digits=14, decimal_places=2)`. Never use float for money.
3. Post money inside `transaction.atomic()` and lock the account with `select_for_update()`.
4. Every transaction has a unique `client_ref` (UUID); posting must be idempotent.
5. Maker-checker: the checker must not be the maker. Enforce it in the model or service layer, not only in the UI.
6. Field bankers must only ever see their own customers. Enforce it in querysets and managers, and test it.
7. Nothing for a business date may change after `DayClose.locked = True`.
8. Put business logic in `services.py` functions, not in views or templates.
9. Every money service function needs tests, including edge cases (offline duplicates, reversals, locked day, cash-cap breach).

## Conventions

- Django apps live in `backend/apps/`. Don't name an app `collections`, because it clashes with Python's stdlib; the field collection app is `backend/apps/field`.
- Settings live in `backend/config/settings.py` (the project currently uses one settings module). Secrets come from environment variables.
- Use ruff + black. Type hints on services.
- Timezone `Africa/Accra` (UTC+0). Store a `business_date` separately from timestamps.
- Currency: GHS, shown as `GH¢1,234.50`.

## Domain words

| Word | Meaning |
|---|---|
| Susu | Daily contribution; paid out at month end minus one day's deposit as commission |
| Field banker | Officer who collects from customers in the field |
| Line | A collection route within an area (Line 1–6) |
| Cash-up | Counting what an officer hands in and comparing it with what they recorded |
| Day Close | The manager's sign-off that locks a business day |
| CAL PAY | Payment via CalBank collection |
| Deposit without funds | Payment promised but not yet received (pending) |
| Cash cap | Maximum cash on hand (GH¢80,000) |
| Zigloi | The existing micro-banking software. **This platform replaces it**; data comes in via `import_zigloi` |

## Goal reminder

This system replaces Zigloi and the Excel tracker, and becomes FNET's system of record. Treat correctness, auditability and uptime as top priorities. Keep business settings (products, rates, teams, limits) in the database, not hard-coded, so the platform could later serve other susu companies and community banks.
