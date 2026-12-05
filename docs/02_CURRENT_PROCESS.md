# 02 — Current Process (As-Is)

This is based on `SL_Daily_Tracker (11-NOVEMBER 2026) RBM.xlsx`.

## Workbook structure

- **One tab per working day**: 2 November to 8 December 2026, weekdays only.
- Each tab has **one block per officer or team**, side by side, each about 26 columns wide (A1:XN160 in total).
- There is one **commission tab** for the month.

## One officer's block

| Section | What is recorded |
|---|---|
| Header | Officer name and rank, team (Earth, Pink, Air, Water, Fire, Green, White, Black), areas covered, date |
| **Susu (SIEFA)** | Amounts by collection **Line 1 to 6** |
| MoMo | MoMo amount and MoMo account name |
| Registration | Payment amount and account name, for susu and savings |
| **Savings accounts** | Amounts per product: Oboafo, Odeneho, Fapem, Mayeye, Abofrapa, Paninsini |
| CAL PAY | CAL PAY amount and name |
| Totals | Total Susu, Total Savings, Grand Total |
| Received | Susu MoMo received, CAL PAY received, actual susu cash, actual savings cash, registration, cumulative actual cash |
| **Field money** | Count of notes (200, 100, 50, 20, 10, 5, 2, 1) and coins (2, 1, 0.50, 0.20, 0.10, 0.05) |
| Difference (bank) | Field money vs recorded |
| Mark recording system | "Deposit without funds": number, name, particulars, amount, MoMo |
| Moved account | Accounts transferred |

## Commission tab

- Monthly totals per officer, by day and by week.
- Commission is shown at **1.3%, 1.5% and 2%** of the total.
- Total for 2 to 24 November: **GH¢1,236,556.50**.

## Teams and officers (November 2026)

From the block headers. Names on the commission tab differ slightly; for example, "Emma TK + Edith" appears where the daily tabs show Priscilla.

| Officer | Rank / role | Team and area |
|---|---|---|
| Sebi-Mawelerdeye Diana | Operations Officer | Team Earth: Lashibi Com. 19 Junction + Water Works |
| Bentum Betty | Snr. Associate Field Banker | Team Pink: Round About + Comm. 18, 19, 20 + Spintex |
| Adutey Martha | Jnr. Associate Field Banker | Team Air: North Lashibi + African Angels |
| Bortey Gloria | Executive Field Banker | Team Water: West Lashibi + Farm Vivian + Rising Star School |
| Akuinor Priscilla | Executive Field Banker | Team Fire: Klagon Ayigekope + Zone B |
| Vivian Korkor | Executive Field Banker | Team Earth: High Tension B + Celebrity Hill Zone B + Lagoon View |
| Esther Tawiah | Jnr. Associate Field Banker | Team Earth: East Lashibi + Aseda Supermarket + The Next Food |
| Saraphina Agyemang | Jnr. Associate Field Banker | Team Earth: Atinga + Old Lashibi School |
| Borkor Akwetey Felicia | Snr. Associate Field Banker | Team Water: Central Lashibi + Shallom Motors |
| Freda Elorm Dzimabi | Jnr. Associate Field Banker | Team Fire: High Tension A + Emef Estate Road + Celebrity Hill Zone A |
| Dzenyo Mawuena Benedicta | Executive Field Banker | Team Fire: CAC + Shell/Goil + Everton Park + Emef Taxi Junction |
| Roseline | Jnr. Associate Field Banker | Team Fire: Signboard Down + Klagon Zone A |
| Fansey Esther | Executive Field Banker | Team Air Ashaiman: Kuffour, Fuel and Main Stations + Franko Phones |
| Cudjoe Faustina | Snr. Associate Field Banker | Team Air: Estate Junction Zone A & B + Spintex |
| Jnr's Group | Jnr. Associate Field Banker | Team Green: morning rounds + students |
| Main Office | Collection account | Team White (office) |
| Faustina | Snr. Associate Field Banker | Team Air: Spintex / Crisberry |
| Odum Bright | Loan Officer + Administration | Special rounds for loans |
| Morning Rounds Team B | — | Team Black |
| Wiredu Derrick | Call Account Officer | Team Black |
| Armah Dorcas | Call Account Officer | Team Black |
| Mingle | Business Development Manager | Team Black |

The commission tab also lists **Solomon City** as a separate collection line.

## Daily flow today

1. Officers collect cash and MoMo in the field, writing on cards or paper.
2. They return to the office.
3. Someone types the line totals into the officer's block on that day's tab.
4. The cashier counts notes and coins by hand and enters the quantities.
5. The sheet calculates the difference.
6. Differences are investigated manually.
7. Cash goes to the bank or vault.
8. Data is also reconciled in Zigloi.
9. At month end, commission is calculated on the commission tab.

## Pain points

1. **Slow**: everything is added and checked after the fact.
2. **Error-prone**: the formulas break when fields are left blank. For example, on 24 November Diana's "Actual Susu Cash Received" showed **−GH¢3,580**.
3. **No customer-level data** in the tracker.
4. **Fragile**: 28 tabs and about 638 columns; only one person can edit at a time; easy to overwrite formulas.
5. **Double work**: the tracker, Zigloi and paper.
6. **No live view** for management.
7. **Counting by hand** takes a long time.
8. **Weak controls**: no automatic cash-cap alerts, approvals or audit trail.
