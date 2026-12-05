# 05 — Data Model

## Golden rules

1. **Money is never edited or deleted.** Every movement is a `Transaction` row. Mistakes are fixed with a **reversal** (a new row that cancels the old one) plus a correct row, linked and approved.
2. **A balance is the sum of transactions.** A cached `balance` on `Account` is allowed for speed, but it must be updated only inside the same database transaction as the ledger row, using `select_for_update()`.
3. Money uses `Decimal` (`max_digits=14, decimal_places=2`), never float.
4. Every row records `created_by`, `created_at` and, where relevant, `approved_by` and `approved_at`.
5. Every transaction has a unique `client_ref` (a UUID made on the phone) so offline sync never saves the same payment twice.

## Entity overview

```
Location ─< Team ─< Officer(User)
Area ─< Line
Customer ─< Account >─ Product
Account ─< Transaction >─ (Collection | CounterTxn | Payout | Fee | Reversal | LoanTxn)
Officer ─< Collection
Drawer ─< CounterTxn
CashUp ─< DenominationCount
DayClose (one per location per day)
Loan ─< LoanSchedule, LoanRepayment
ApprovalRequest (maker-checker, generic FK)
Complaint
```

## Models

### staff

| Model | Key fields |
|---|---|
| `Location` | name (Main Office, Community 23, Solomon City), cash_cap (default 80,000) |
| `Team` | name (Earth, Pink, Air, Water, Fire, Green, White, Black), location |
| `Area` | name (e.g. Lashibi 19 Junction), team |
| `Line` | area, number (1–6), name |
| `User` (custom) | phone, full_name, role, location, team, rank (Jnr/Snr/Executive Associate), commission_rate, is_active |

### customers

| Model | Key fields |
|---|---|
| `Customer` | customer_no, full_name, phone, ghana_card_no, photo, dob, gender, address, area, line, officer (FK User), next_of_kin, kyc_status, status, created_by |

### accounts

| Model | Key fields |
|---|---|
| `Product` | code, name (Susu, Oboafo, Odeneho, Fapem, Mayeye, Abofrapa, Paninsini), type (SUSU / SAVINGS), registration_fee, rules (JSON) |
| `Account` | account_no, customer, product, officer, daily_amount (susu), cycle_start, cycle_days (31), status (active/dormant/closed), balance (cached), opened_at |
| `Transaction` | **ledger**. account, type (COLLECTION, COUNTER_DEPOSIT, WITHDRAWAL, PAYOUT, COMMISSION, REG_FEE, REVERSAL, TRANSFER_IN/OUT), amount (+/−), method (CASH/MOMO/CALPAY), channel (FIELD/COUNTER), officer, drawer (nullable), business_date, client_ref (unique), reverses (FK self, nullable), momo_ref, created_by, created_at |
| `AccountMove` | account, from_officer, to_officer, reason, approved_by |

### field

| Model | Key fields |
|---|---|
| `Collection` | transaction (1:1), officer, line, gps (optional), recorded_at (phone time), synced_at |
| `PendingDeposit` | "deposit without funds": customer, amount, reason, due_date, resolved_txn |

### teller

| Model | Key fields |
|---|---|
| `Drawer` | cashier, location, business_date, opening_float, status (open/closed), closed_at |
| `CounterTxn` | transaction (1:1), drawer, receipt_no |
| `VaultMovement` | location, from (drawer/vault), to (vault/bank/drawer), amount, bank_slip_ref, created_by, approved_by |

### cashup

| Model | Key fields |
|---|---|
| `CashUp` | officer (or drawer), business_date, expected_cash, expected_momo, expected_calpay, counted_cash, difference, status (BALANCED/SHORT/OVER/RESOLVED), source (MANUAL/MACHINE), reason, resolved_by |
| `DenominationCount` | cashup, denomination (200, 100, 50, 20, 10, 5, 2, 1, 0.50, 0.20, 0.10, 0.05), kind (NOTE/COIN), quantity, total |
| `MachineReading` | cashup, raw_payload (text), parsed (JSON), device_model, read_at |
| `DayClose` | location, business_date, totals (JSON), cash_on_hand, signed_off_by, signed_off_at, locked |

### loans

| Model | Key fields |
|---|---|
| `Loan` | loan_no, customer, principal, interest_rate, term, fee, status (applied/approved/disbursed/closed/written_off), officer, approved_by |
| `LoanSchedule` | loan, due_date, principal_due, interest_due |
| `LoanRepayment` | loan, transaction, amount, paid_at |

### approvals

| Model | Key fields |
|---|---|
| `ApprovalRequest` | type (WITHDRAWAL, REVERSAL, LOAN, ACCOUNT_MOVE, CASH_DIFF), object (generic FK), amount, maker, checker, status, reason, decided_at. **Rule: checker ≠ maker** |

### commissions and complaints

| Model | Key fields |
|---|---|
| `CommissionRun` | month, officer, total_collected, rate, amount, approved_by |
| `Complaint` | customer, category, description, assigned_to, status, opened_at, resolved_at |

## Key calculations

- **Expected cash for an officer on a day** = Σ collections where method = CASH, officer = X and business_date = D.
- **Susu payout** = Σ cycle deposits − one day's deposit (commission).
- **Cash-up difference** = counted_cash − expected_cash.
- **Day position** = opening cash + field cash + counter deposits − withdrawals − payouts − bank deposits = closing cash (must equal the count).
- **Cash cap alert** when closing cash on hand > `Location.cash_cap`.
