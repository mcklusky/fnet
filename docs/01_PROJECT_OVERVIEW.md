# 01 — Project Overview

## The business

**FNET Susu Enterprise** is a susu and savings business based in Lashibi, Accra. Locations include the main office, Community 23 and Solomon City.

- About **22 field bankers and teams** collect daily from traders, shops, stations and schools in areas such as Lashibi (19 Junction, East, West, Central, North), Klagon, High Tension, Celebrity Hills, Spintex, Estate Junction, Ashaiman and Community 18/19/20.
- Products: **Susu** (daily contribution, returned at month end minus one day's deposit as commission) and six **savings products**: Oboafo, Odeneho, Fapem, Mayeye, Abofrapa and Paninsini.
- Payment methods: **cash**, **MoMo** and **CAL PAY**.
- The office acts like a bank, taking **deposits and withdrawals** at the counter.
- The business also gives **loans** and tracks arrears.
- Scale: about **GH¢1.24 million** was collected from 2 to 24 November 2026. The target daily gross mobilisation is about **GH¢85,000**.
- The business currently uses **Zigloi micro-banking software** for daily reconciliation, alongside the Excel tracker. **This platform will replace both** (see [11_REPLACING_ZIGLOI.md](11_REPLACING_ZIGLOI.md)).

## The vision

FNET plans to upgrade to **Lashibi Community Bank**, targeted for April (year to confirm). Under the Bank of Ghana's 2026 microfinance framework (Notice BG/GOV/SEC/2026/03), a Community Bank needs a licence and minimum capital of **GH¢5 million**, or **GH¢10 million** for a new urban community bank. The regulator will expect clean records, KYC, internal controls and an audit trail. This system should produce those from day one.

## The problem

Collection, counting and balancing are slow and error-prone:

- Each day has its own Excel tab, about 638 columns wide, with one block per officer.
- Totals are added up only after officers return to the office.
- Notes and coins are counted by hand, then typed in.
- Mistakes are hard to find. For example, a negative "actual cash received" appears when MoMo is entered but line totals are not.
- There are no customer-level records in the tracker, only line totals.
- Counter deposits and withdrawals are separate from field collection.

## The goal

> Make collection, counting and balancing **fast, accurate and traceable**.

Success looks like:

1. Officers' expected hand-in amount is known **before** they reach the office.
2. Cash-up per officer takes **under 2 minutes**, using the counting machine.
3. **Zero unexplained variances** at daily sign-off.
4. Every customer can see their balance, with an SMS receipt for every payment.
5. Management sees live daily mobilisation per officer, team and location.
6. Records are ready for the Community Bank licence application.

## Users

| Role | Main use |
|---|---|
| CEO / Owner | Dashboards, approvals above thresholds, strategy |
| Retail Banking Manager | Day-to-day operations, daily sign-off, staff performance, loan recovery |
| Operations Officer / Cashier (Teller) | Counter deposits and withdrawals, cash-up, vault |
| Field Banker (Junior, Senior or Executive Associate) | Field collection on a phone |
| Loan Officer | Loans, repayments, arrears |
| Call Account Officer / Business Development | Customer follow-up, new customers |
| Accountant | Reports, exports |
| Customer | Receives SMS receipts; a self-service portal comes later |
