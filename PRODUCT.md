# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Field bankers** (primary): collect daily susu from market traders, shop owners and students along routes (Lines 1–6) in Lashibi, Klagon, Spintex and Ashaiman. They work outdoors on low-cost Android phones, often one-handed, in bright sun, with patchy network. Job: find the customer, record the payment in seconds, hand over a receipt, and sync later if offline.
- **Cashier / teller** (office, desktop): counts what each officer hands in (cash-up with a counting machine), serves counter deposits, withdrawals and susu payouts, watches the GH¢80,000 cash cap.
- **CEO and Retail Banking Manager** (laptop or phone): see the day's position, approve maker-checker requests, close the day, read the tracker and commission reports.

Other audiences who see FNET screens and output: customers (receipts, SMS, statements), Bank of Ghana and investors during the move to Lashibi Community Bank, and other susu companies the platform may later serve.

## Product Purpose

FNET's system of record. It replaces the Zigloi micro-banking software and the S&L Daily Tracker Excel workbook with one place where every cedi collected, deposited, paid out or reversed is recorded once, checked by a second person when it matters, and locked when the day closes. Success: field collections reconcile with the cash counted, every day closes on time, and customers trust their receipts.

## Positioning

Built around how a Ghanaian susu company actually runs: routes and lines, daily susu with one day's deposit as commission, the counting machine at cash-up, MoMo and CAL PAY, the S&L tracker staff already know, and a path to community-bank grade controls (append-only ledger, maker-checker, day locks).

## Operating Context

- Field app is a PWA installed on officers' phones; works offline and syncs.
- Office: teller counter, cash-up with a USB counting machine (Chrome/Edge Web Serial), safe and bank runs.
- Rituals: morning rounds, cash-up when officers return, day close by the manager, month-end susu payout.
- Outputs: SMS receipts (Brevo), printable receipts, Excel reports (tracker, cash report, statement, commission).

## Capabilities and Constraints

- Django templates + Tailwind v3 + ui.css; PWA with service worker and IndexedDB.
- Money rules: append-only ledger, reversals through approval, maker ≠ checker, locked days, idempotent posting.
- Currency GHS shown as `GH¢1,234.50`; timezone Africa/Accra.
- Business settings (products, teams, limits) live in the database so the platform can serve other companies.

## Brand Commitments

- Name: FNET Susu Enterprise, Lashibi, Accra; becoming Lashibi Community Bank. Tagline "Save small, grow big".
- Logo: `backend/static/img/fnet-logo.png`. Royal blue palette from the logo (brand #2639B5, accent #0090F6, deep #0D1247) is binding.
- The user asked for a colorful, modern, professional look with colorful icons.

## Evidence on Hand

- Real staff, teams, areas and daily totals from `S&L Daily Tracker @ (11)-NOVEMBER, 2026 RBM.xlsx`.
- No customer list yet, no testimonials, no regulator approvals: do not invent them.

## Product Principles

1. The ledger is the truth: never show a figure the ledger cannot back.
2. Seconds matter in the field: the most common action is one tap away.
3. Every control is visible: who made it, who checked it, whether the day is locked.
4. Credible to a regulator, friendly to a market trader.
5. Configurable for the next susu company, never hard-coded to this one.

## Accessibility & Inclusion

- Large text and high contrast for older staff and outdoor sunlight on low-end screens.
- Low-literacy friendly: icons, colour and numbers carry meaning alongside short words.
- Copy may later be translated to Twi; layouts must tolerate longer words.
- Baseline WCAG 2.2 AA.
