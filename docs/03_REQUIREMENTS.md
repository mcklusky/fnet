# 03 — Requirements

## Roles and permissions

| Role | Can see | Can do |
|---|---|---|
| **Owner / CEO** | Everything | Approve above the manager's threshold, manage staff, set rates and limits |
| **Retail Banking Manager** | All locations and officers | Daily sign-off, approve corrections and withdrawals up to their limit, reports |
| **Cashier / Teller** | Their drawer, cash-ups they handle | Counter deposits and withdrawals, officer cash-ups, transfers to vault or bank |
| **Field Banker** | Only their own customers | Record collections, register new customers (pending approval) |
| **Loan Officer** | Loan customers | Create loan applications, record repayments, view arrears |
| **Call Account / BD** | Assigned customers | Follow-ups, notes, complaints |
| **Accountant** | Reports (read-only) | Export |

Every money action that needs approval follows **maker-checker**: one person creates it and a different person approves it.

## Module A: Customers and accounts

- A-1 Register a customer: name, phone, Ghana Card number, photo (optional), area, line, officer, next of kin.
- A-2 A customer can hold several accounts: Susu and any savings product.
- A-3 Susu account: daily amount, cycle start date, cycle length (default 31 days).
- A-4 Registration fee recorded on opening.
- A-5 Move an account to another officer or area, keeping the history (replaces the "Moved Account" section).
- A-6 Account status: active, dormant (no payment for X days), closed.
- A-7 Search by name, phone, account number or Ghana Card.

## Module B: Field collection (officer phone)

- B-1 The officer logs in on a phone (PWA).
- B-2 Shows the officer's route for today, by line, with customers due.
- B-3 Tap the customer, enter the amount, choose cash, MoMo or CAL PAY, save. Done in under 10 seconds.
- B-4 SMS receipt to the customer: amount, new balance, date, officer.
- B-5 Works **offline**; syncs when back online. Each record has a unique ID so nothing is saved twice.
- B-6 Running total on screen: cash, MoMo, CAL PAY, and what to hand in.
- B-7 "Deposit without funds" (customer pays later) recorded as a **pending** item, not a payment.
- B-8 Officers **cannot edit or delete** a collection. Mistakes go through a correction request.

## Module C: Teller (office counter)

- C-1 The cashier opens a **drawer** with an opening float (counted).
- C-2 Counter **deposit**: choose the account, enter the amount and method, print a receipt or send an SMS.
- C-3 Counter **withdrawal**: check the balance; above a limit, it needs **manager approval** (maker-checker).
- C-4 Susu **month-end payout**: total minus one day's deposit (commission), with confirmation.
- C-5 Transfers: drawer ↔ vault, vault → bank deposit (with bank slip reference).
- C-6 Close the drawer with a counted balance; differences flagged.

## Module D: Cash-up and balancing

See [06_CASH_UP_AND_COUNTING_MACHINE.md](06_CASH_UP_AND_COUNTING_MACHINE.md).

- D-1 Expected hand-in per officer is calculated automatically from their collections.
- D-2 The cashier enters the note and coin count, or reads it from the **counting machine**.
- D-3 The app shows **Balanced**, **Short** or **Over** instantly.
- D-4 A difference must have a reason and a manager decision before the day closes.
- D-5 Daily position: field cash + counter cash − withdrawals = vault + bank deposits.
- D-6 **Cash cap**: alert when total cash on hand goes above **GH¢80,000**.
- D-7 Daily sign-off by the manager locks the day.

## Module E: Loans

- E-1 Loan application, approval (maker-checker), disbursement.
- E-2 Repayment schedule and repayments, including collection by field officers.
- E-3 Arrears ageing: 1–30, 31–60, 61–90 and 90+ days. Weekly list of loans **more than 30 days past due**.
- E-4 Loan eligibility helped by savings history (later).

## Module F: Commission and staff

- F-1 Officer collection totals per day, week and month.
- F-2 Commission at the officer's rate (1.3%, 1.5% or 2%; to be confirmed).
- F-3 Attendance and check-ins (later).
- F-4 Officer targets against actuals.

## Module G: Complaints and customer service

- G-1 Log a complaint: customer, type, details, assigned to, status.
- G-2 Track resolution time.

## Module H: Reports and dashboards

See [08_KPIS_AND_REPORTS.md](08_KPIS_AND_REPORTS.md).

## Module I: Integrations

- I-1 SMS via Hubtel (or Arkesel).
- I-2 Counting machine via Web Serial or a Python helper.
- I-3 MoMo collection API via Hubtel, Paystack or ExpressPay (later).
- I-4 Excel export for the accountant.
- I-5 **Zigloi migration**: a one-time, repeatable import of customers, accounts, balances, history and loans, verified to the pesewa. Zigloi is then retired (see [11_REPLACING_ZIGLOI.md](11_REPLACING_ZIGLOI.md)).
- I-6 The system must cover every Zigloi screen and report FNET uses today before cut-over.

## Non-functional requirements

- Works on cheap Android phones and on 3G.
- Officer screens work offline for a full day.
- Every money record is permanent (append-only) with a full audit trail.
- Daily automatic backups; restore tested monthly.
- Response time under 2 seconds for normal screens.
- Text in English, with Twi SMS templates later.
