# 09 — Roadmap

The order follows the biggest pain point, **counting and balancing**, while making sure the records needed for the Community Bank upgrade are built from the start. Durations assume one developer working full time.

## Discovery: before coding (a few days)

- [ ] Interview the staff who use Zigloi (template in `11_REPLACING_ZIGLOI.md`); record the findings in `13_ZIGLOI_FINDINGS.md`
- [ ] Get a full data export from Zigloi
- [ ] List every Zigloi screen and report FNET relies on

## Phase 0: Setup (week 1)

- [ ] Django project, PostgreSQL, Docker, settings for dev and prod
- [ ] Custom User model, roles (Groups), Location / Team / Area / Line
- [ ] CI (tests + lint), Sentry, hosting with backups
- [ ] Load FNET's officers, teams and areas from the tracker

## Phase 1: Customers, accounts and ledger (weeks 2–3)

- [ ] Product, Customer, Account, Transaction (append-only)
- [x] Field customer registration request with manager approval before account creation
- [ ] Customised Django Admin for the office
- [ ] `manage.py import_zigloi`: repeatable import of customers, accounts, balances and loans into staging, with automatic total checks
- [ ] Unit tests for the ledger and balances

## Phase 2: Teller and cash-up, the main pain point (weeks 4–6)

- [x] Counter deposit and withdrawal (teller screen)
- [x] Counter receipts (with SMS text)
- [ ] Drawer open/close (only needed with more than one teller drawer)
- [x] Maker-checker approvals (withdrawals over limit, reversals, cash-up differences); limit is a placeholder until open question 11 is answered
- [x] Cash-up screen with denomination entry and automatic Balanced / Short / Over
- [x] Bank movements (to/from bank with slip number); opening cash carries over from the last Day Close count
- [ ] Separate drawer and vault balances
- [x] Day Close (locks the date) + cash-cap alert (GH¢80,000)
- [x] Daily cash report: printable, CSV for Excel, Day Close counts the safe and records the difference

## Phase 3: Field collection (weeks 7–9)

- [x] Officer PWA: route, customer list, record payment
- [x] SMS receipts (Hubtel outbox + `send_sms` worker); needs FNET's Hubtel credentials to go live
- [x] Offline queue (IndexedDB) + sync API (plain Django JSON, `client_ref`); offline pages need HTTPS in production
- [x] Expected hand-in feeds the cash-up automatically
- [x] "Deposit without funds" (pending promises; only post to the ledger when payment is received)

## Phase 4: Counting machine (week 10, once the machine is bought)

- [ ] Get the protocol + sample outputs from the supplier
- [ ] Web Serial reader + parser for that model
- [ ] Save `MachineReading`; fill in counts
- [ ] Python helper only if needed

## Phase 5: Payouts, commission and reports (weeks 11–12)

- [ ] Susu cycle and month-end payout (minus one day's commission)
- [x] Commission preview per officer (using imported or posted collections and the current profile rate)
- [ ] Approved commission run and payout (confirm historical rates and approval rules with FNET)
- [ ] Manager and CEO dashboards, KPI tracking
- [ ] Excel exports

## Phase 6: Loans and complaints (weeks 13–15)

- [x] Loan application intake and maker-checker decision
- [ ] Disbursement and repayments (after loan rates, fees, terms and accounting rules are confirmed)
- [ ] Arrears ageing, weekly > 30-day list
- [x] Complaints log with assignments and resolution tracking

## Phase 7: Pilot and rollout

- [ ] Pilot with 2–3 officers + one cashier for 2 weeks, **running alongside Zigloi and the Excel tracker**
- [ ] Compare totals daily; fix issues
- [ ] Train all staff; roll out team by team (Zigloi still in parallel)
- [ ] Month-end final migration from Zigloi; balances verified to the pesewa
- [ ] New platform becomes the system of record; Zigloi read-only; Excel tracker stopped
- [ ] After one clean month and sign-off: cancel Zigloi (keep a final export)

## Later

- MoMo collection API (Hubtel / Paystack / ExpressPay)
- Customer self-service: balance by USSD or WhatsApp
- Group susu (rotating) with escrow
- Credit scoring from savings history
- Regulatory reports for Lashibi Community Bank
- Twi SMS templates
