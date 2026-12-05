# 06 — Cash-up and Counting Machine

This is the module that saves the most time. The aim is to cut **counting and balancing from hours to minutes** with **zero unexplained variances**.

## Flow: officer cash-up

```
Field: officer records each payment on their phone
        │  (offline OK; syncs later)
        ▼
App knows expected hand-in:
  Diana — Cash GH¢8,960 · MoMo GH¢3,580 · CAL PAY GH¢0
        │
        ▼
Officer arrives → cashier opens "Cash-up: Diana"
        │
        ▼
Cashier runs the notes through the counting machine
  → "Read from machine" fills in the note counts
  → coins are typed in by hand
        │
        ▼
App compares counted vs expected
  ✅ Balanced   → officer cleared, cash moves to the drawer/vault
  ⚠️ Short/Over → difference recorded, reason required,
                  manager approves (maker-checker)
        │
        ▼
Manager reviews all cash-ups → Day Close → day locked
```

## Cash-up screen

| Item | Behaviour |
|---|---|
| Header | Officer, date, number of collections, expected cash / MoMo / CAL PAY |
| Note table | 200, 100, 50, 20, 10, 5, 2, 1: quantity → total (auto) |
| Coin table | 2, 1, 0.50, 0.20, 0.10, 0.05: quantity → total (auto) |
| "Read from machine" button | Fills the note table from the machine |
| Result | Big green **BALANCED** or red **SHORT GH¢x** / amber **OVER GH¢x** |
| If not balanced | List of the officer's collections today, to check; reason field; send for approval |

## Choosing the counting machine

FNET will buy a machine with these features:

- [ ] **Value counting with mixed denominations**: totals per note type from one mixed stack
- [ ] **Ghana cedi templates**: GH¢1, 2, 5, 10, 20, 50, 100, 200
- [ ] **Counterfeit detection**: UV / MG / IR
- [ ] A **USB or RS-232 "PC output" port**; a printer-only port is not enough
- [ ] The supplier provides the **data protocol / communication document**
- [ ] Local **warranty and repair** in Accra
- [ ] Coins are still entered by hand; most note machines don't count coins

Before paying, ask the supplier to **connect it to a laptop and show the output**. Save a few sample outputs for the developer.

## Integration options

### Option A: Web Serial API (preferred)

- Works in **Chrome or Edge on the cashier's Windows PC**.
- Nothing to install; the cash-up page asks permission once to use the USB/COM port.
- Flow:
  1. `navigator.serial.requestPort()` → the cashier picks the machine (first time only).
  2. `port.open({ baudRate: <from protocol, often 9600> })`.
  3. Read the stream until the end-of-batch marker.
  4. A JavaScript parser turns the text into `{ "200": 20, "100": 36, "50": 17, ... }`.
  5. POST to `/api/cashup/<id>/machine-reading/` with the raw text + parsed JSON.
  6. Django saves a `MachineReading`, fills in the `DenominationCount` rows and recalculates.
- The parser is chosen per machine model (a `parsers/` folder, one file per model).

### Option B: local Python helper (fallback)

- A small Python program on the cashier's PC reads the COM port with **pyserial** and posts to the same API using a device token.
- Use it if Web Serial is blocked or the machine needs a special driver.

### Option C: manual entry (always available)

- The cashier reads the totals from the machine's screen and types about 8 numbers.
- Works with any machine, and serves as the backup if the connection fails.

## Rules

- The raw machine output is **always saved** (`MachineReading.raw_payload`) for audit.
- The cashier can adjust machine counts only with a reason, and this is logged.
- A cash-up can't be edited after sign-off; a correction is a new, approved entry.
- Counterfeit notes found are recorded (denomination, serial number if possible) and not counted.

## Build order

1. Manual cash-up, with automatic expected amounts and balancing.
2. Day Close and the cash-cap alert.
3. Counting machine via Web Serial, once the machine and protocol are available.
4. The Python helper only if needed.
