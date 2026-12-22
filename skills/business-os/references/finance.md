# Finance

Bookkeeping, not tax or investment advice.

## Weekly, in this order

```bash
python3 S/ledger.py verify
python3 S/ledger.py reconcile bank.csv --currency USD     # the owner exports the bank CSV
python3 S/invoices.py aging
python3 S/ledger.py summary --month 2027-01
python3 S/cashflow.py --cash 3200 --currency USD
python3 S/cashflow.py --cash 3200 --currency USD --late-days 21
```

1. Reconcile first. Until the ledger matches the bank, every later number is provisional; say so.
2. Every "BANK ONLY" line gets an entry or a question to the owner. Never invent a category to make it balance.
3. Chase late invoices by the step `aging` prints. A reminder is client contact, so it goes through the gate.
4. If the late-payment forecast goes below zero, that is the headline of the report.

## Ledger rules

- Record money when it moves, not when it is promised. Promises are invoices.
- Invoice payments go through `invoices.py pay`, which writes the ledger entry. Do not add it a second time.
- Owner's money in or out, and loans, are `transfer_in` and `transfer_out`. They change cash, not profit.
- Wrong entry: `ledger.py reverse L-0007 --note "..."`, then add the right one.
- Each currency has its own total. If the owner wants one figure, convert at a dated rate and show the rate.
- Bank CSV columns can be named with `--date-col` and `--amount-col`. Dates must be YYYY-MM-DD and money out must be negative.

## Payments

You never enter card or bank details and never change where a customer pays. Prepare the payment; the owner makes it.

## Each month

`ledger.py export --out ledger.csv` for the accountant. List subscriptions from `recurring` and name any nobody used.
