# Setup

Result: a business folder that passes `validate_state.py`, confirmed by the owner.

1. `python3 S/init_business.py --dir business --name "..." --currency USD`
   Everything starts locked: no lane, no spending limit, no discount.
2. Read what exists first (site, past files, connected tools). Then ask only what is missing, in one message, each with your suggested answer:
   - What is sold, to whom, where, at what price. Hours the owner has per week.
   - One number to reach in 90 days, and the date.
   - What may happen without asking, up to what amount. "Nothing yet" is a good answer.
   - Things never to do. Open deals, unpaid invoices, live projects, renewal dates.
3. Fill `business-state.json`. Leave unknowns `null`. Add open deals with `pipeline.py add`, unpaid invoices with `invoices.py create`, and anyone who asked to be left alone with `pipeline.py dnc add`.
4. Write the owner's limits into `policy.json` with them watching. They own that file.
5. `python3 S/validate_state.py`, fix, then `python3 S/brief.py` and show the owner the first brief.

Test each connected tool with a harmless read before relying on it. Being listed is not the same as working.

## Fields in business-state.json

```json
{
  "targets": [{"metric": "revenue", "target": 5000, "unit": "USD", "start": "2027-01-01", "by": "2027-03-31"}],
  "offer": {"packages": [{"name": "Audit", "price": 197, "currency": "USD",
            "deliverables": ["one-page audit"], "excludes": ["implementation"]}]},
  "projects": [{"client": "Acme", "package": "Audit", "stage": "production", "deadline": "2027-01-20", "next_step": "send draft"}],
  "kpis": [{"metric": "email_subscribers", "value": 120, "date": "2027-01-04", "source": "newsletter tool"}],
  "recurring": [{"name": "Hosting", "type": "expense", "amount": 12, "currency": "USD", "every": "monthly", "next": "2027-01-09"}],
  "watchlist": [{"item": "Domain renewal", "date": "2027-11-23"}],
  "experiments": [], "log": [{"date": "2027-01-01", "event": "Raised Audit price from 150 to 197, owner approved A-0004"}]
}
```

- A target named `revenue` is read from the ledger. Any other metric is read from the newest matching entry in `kpis`.
- `stage` in a project is free text; `closed` takes it off the brief.
- `business.stage` is `idea`, `launched`, `revenue` or `scaling`.
- Add a KPI as a new entry; do not overwrite the old one, or the trend is lost.

The folder ignores itself in git so customer data cannot be pushed by accident. Back it up somewhere private each week.
