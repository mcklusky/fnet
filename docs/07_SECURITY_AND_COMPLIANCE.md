# 07 — Security and Compliance

## Money safety

| Rule | How |
|---|---|
| No edit or delete of money records | Ledger is append-only; `Transaction.save()` refuses updates; no delete permission for anyone; reversals only |
| Maker-checker | `ApprovalRequest` with checker ≠ maker for withdrawals above a limit, reversals, cash differences, loans and account moves |
| Approval thresholds | Configurable per role, e.g. a cashier may pay withdrawals up to GH¢X; the manager up to GH¢Y; above that, the CEO |
| Cash cap | Alert (SMS + dashboard) when cash on hand > **GH¢80,000** per location |
| Day lock | After the manager's Day Close, nothing for that date can change |
| Duplicate protection | Unique `client_ref` on every transaction |
| Concurrency | `select_for_update()` on the account when posting |

## Access control

- Role-based permissions (Django Groups).
- **Queryset scoping**: a field banker's views and API only return their own customers. This is enforced in a shared manager or mixin, never only in templates.
- Strong passwords + **2-factor login (OTP by SMS)** for managers, cashiers and the owner.
- Session timeout on shared office PCs.
- Officer accounts disabled immediately when staff leave.
- Each phone or PC can be registered and blocked if lost.

## Audit trail

- django-simple-history on customers, accounts, users, products and limits.
- An `AuditLog` for logins, approvals, exports and day closes.
- Raw counting-machine output kept.
- Logs kept for at least the period required by the Bank of Ghana (confirm; plan for 7+ years).

## Data protection (Ghana)

- **Data Protection Act, 2012 (Act 843)**: register FNET as a data controller with the **Data Protection Commission** before going live.
- Collect only what's needed. Store Ghana Card numbers and photos securely; restrict who can see them.
- Customer consent for SMS and data use on the registration form.
- HTTPS everywhere; database encrypted at rest (managed PostgreSQL); encrypted backups.

## Bank of Ghana and the Community Bank upgrade

- The 2026 microfinance framework (Notice **BG/GOV/SEC/2026/03**) moves susu collectors into a "Last-Mile Provider" category and creates **Community Banks** (minimum capital **GH¢5 million**, or **GH¢10 million** for a new urban one).
- A licence application will need evidence of: KYC on all customers, complete transaction records, internal controls (maker-checker, limits), daily reconciliations, loan portfolio quality and governance.
- The system should be able to produce regulatory-style reports: deposits by product, loan book and arrears ageing, daily cash position, customer counts.
- **Note:** this document is not legal advice. Confirm requirements with the Bank of Ghana and a qualified adviser.

## Deposit insurance note

Ghana Deposit Protection Corporation (GDPC) cover applies to licensed member institutions. Customers of an unlicensed susu enterprise are not covered, which is another reason the Community Bank licence matters.

## Operational security

- Daily automatic backups; test a restore every month.
- Separate dev, staging and production; never test with real customer data.
- Secrets in environment variables, never in code.
- Sentry for errors; alerts on failed SMS and failed syncs.
- Dependency updates monthly.
