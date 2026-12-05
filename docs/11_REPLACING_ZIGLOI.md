# 11 — Replacing Zigloi

## Decision

The long-term goal is for FNET's new platform to **replace Zigloi micro-banking software** and become the main system of record (the ledger). If the CEO prefers to keep Zigloi for now because he trusts it, Cloud6 **integrates with Zigloi first** and replaces it later. See **Offer A vs Offer B** in [12_CLOUD6_VS_ZIGLOI_STRATEGY.md](12_CLOUD6_VS_ZIGLOI_STRATEGY.md). Zigloi has not removed the daily pain: staff still keep a separate Excel tracker, count by hand and balance for hours. A system built around how FNET actually works can do better.

## Why we can win

Zigloi is a general micro-banking package. This platform is built **specifically for FNET's daily workflow**:

| FNET's real problem | How this platform solves it |
|---|---|
| Officers collect on paper, then data is typed in later | **Officer phone app (PWA)**, offline, with an SMS receipt per payment |
| Expected cash is only worked out after officers return | **Expected hand-in is known before the officer arrives** |
| Counting notes by hand | **Counting machine connected** to the cash-up screen |
| Balancing takes hours; differences hard to find | **Instant Balanced / Short / Over** per officer, with the list of collections to check |
| Excel tracker kept alongside the software | **One system**: the Excel tracker and Zigloi both retire |
| No live view for management | **Live dashboards** against the GH¢85,000 daily target and the GH¢80,000 cash cap |
| Controls depend on people remembering | **Maker-checker, thresholds, cash-cap alerts and day lock built in** |
| Customers trust a paper card | **SMS receipt + balance** after every payment |
| KPIs tracked by hand | **KPIs from the manager's 90-day agreement measured automatically** |

## What we must match before switching off Zigloi

The "replace" decision raises the bar. The new system must do **everything FNET relies on Zigloi for today** before Zigloi is turned off. First step: sit with the staff who use Zigloi and list every screen and report they use.

Minimum features to match:

- [ ] Customer records and KYC
- [ ] All account types and products, with correct balances
- [ ] Deposits, withdrawals, susu payouts, fees
- [ ] Loans: disbursement, repayments, interest, arrears
- [ ] Daily reconciliation and end-of-day
- [ ] Customer statements
- [ ] Every report management or auditors currently get from Zigloi
- [ ] User accounts and permissions
- [ ] Backups and data safety

## Staff interview template (do this first)

Ask the Retail Banking Manager, a cashier and two field bankers:

1. Walk me through your day in Zigloi, screen by screen.
2. What takes the longest?
3. What do you do outside Zigloi (Excel, paper, WhatsApp), and why?
4. What errors happen most often?
5. Which reports do you print or send, and to whom?
6. What does Zigloi do well that you'd miss?
7. What does it cost FNET per month or year? Is there a contract end date or notice period?

Record the answers in `docs/13_ZIGLOI_FINDINGS.md`.

## Data migration plan

1. **Get the data out**: ask Zigloi or FNET's admin for a full export (CSV/Excel) of customers, accounts, balances, transaction history and loans. Check the contract for data-ownership terms; the data belongs to FNET.
2. **Map** Zigloi fields to the new models (`05_DATA_MODEL.md`).
3. **Import** with a repeatable script (`manage.py import_zigloi`) into staging first.
4. **Verify**: total balances per product, number of customers and accounts, and loan outstanding must match Zigloi to the pesewa. Spot-check 50 customers by hand.
5. Opening balances go in as `OPENING_BALANCE` ledger entries dated on the cut-over day; full history is kept as an archive.

## Cut-over plan

| Step | What happens |
|---|---|
| 1. Pilot | 2–3 officers + one cashier use the new system for 2 weeks, **running alongside Zigloi and Excel**; totals compared every day |
| 2. Expand | All officers on the new system; Zigloi still running in parallel |
| 3. Final migration | Fresh export from Zigloi at month end; import; verify balances match exactly |
| 4. Switch | New system becomes the system of record; Zigloi goes read-only |
| 5. Retire | After one full month of clean reconciliations and auditor sign-off, cancel Zigloi (keep a final export forever) |

**Rule:** don't switch off Zigloi until **two full weeks match to the pesewa**.

## Risks and how we handle them

| Risk | Mitigation |
|---|---|
| A missing feature is found after the switch | Staff interviews first; feature checklist above; parallel run |
| Migration errors in balances | Repeatable import script, automatic total checks, manual spot checks |
| The new system goes down | Managed hosting, daily backups, tested restores, offline mode for officers, printed paper fallback for one day |
| Staff resistance | Train team by team; officers see that their own work gets faster |
| Community Bank licensing needs a certified core banking system | Ask the Bank of Ghana or the licensing consultant early what core system requirements apply; keep the data model clean and exportable so it can feed a licensed core system if one is required |

## Long-term opportunity

If this works well for FNET, the same platform could be offered to **other susu companies and community banks** in Ghana. Keep FNET-specific settings (products, rates, teams) in the database, not hard-coded, so the system can serve more than one business later.
