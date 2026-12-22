#!/usr/bin/env python3
"""13-week cash forecast from open invoices and recurring items. Finds the week cash runs out.

  cashflow.py --cash 3200 --currency USD [--late-days 14] [--weeks 13]

Counts only invoices already issued and items in business-state.json "recurring".
Hoped-for sales are left out on purpose. --late-days shows what happens if
everyone pays late. --cash is the real bank balance today, not an estimate.
"""
import argparse
import calendar
from datetime import date, timedelta
from decimal import Decimal

import invoices
from common import add_dir_arg, currency, fmt, money, parse_date, read_json, run, workspace

MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def occurrences(first, every, end):
    """Dates from first to end. Month steps keep the original day (31 -> 28/30 -> 31)."""
    n = 0
    while True:
        if every == "weekly":
            day = first + timedelta(days=7 * n)
        else:
            index = first.month - 1 + n * MONTHS[every]
            year, month = first.year + index // 12, index % 12 + 1
            day = date(year, month, min(first.day, calendar.monthrange(year, month)[1]))
        if day > end:
            return
        yield day
        n += 1


def forecast(root, cash, code, today, weeks, late_days=0):
    end = today + timedelta(days=7 * weeks - 1)
    moves, skipped = [], set()
    for inv in invoices.open_items(root, today):
        if inv["currency"] != code:
            skipped.add(inv["currency"])
            continue
        when = max(date.fromisoformat(inv["due"]), today) + timedelta(days=late_days)
        moves.append((when, inv["balance"], f"{inv['id']} {inv['client']}"))
    for item in read_json(root / "business-state.json", {}).get("recurring") or []:
        if item["currency"] != code:
            skipped.add(item["currency"])
            continue
        amount = money(item["amount"]) * (1 if item["type"] == "income" else -1)
        days = list(occurrences(parse_date(item["next"], "next"), item["every"], end))
        if days and days[0] < today:  # a stale date counts once, now: it may be unpaid
            days = [today] + [d for d in days if d >= today]
        moves += [(day, amount, item["name"]) for day in days]
    rows = []
    for w in range(weeks):
        start = today + timedelta(days=7 * w)
        mine = [m for m in moves if start <= m[0] < start + timedelta(days=7)]
        cash += sum((m[1] for m in mine), Decimal(0))
        rows.append({"start": start, "in": sum((m[1] for m in mine if m[1] > 0), Decimal(0)),
                     "out": -sum((m[1] for m in mine if m[1] < 0), Decimal(0)), "cash": cash, "items": mine})
    return rows, sorted(skipped)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    ap.add_argument("--cash", required=True)
    ap.add_argument("--currency", required=True)
    ap.add_argument("--late-days", type=int, default=0)
    ap.add_argument("--weeks", type=int, default=13)
    a = ap.parse_args(argv)
    code = currency(a.currency)
    rows, skipped = forecast(workspace(a.dir), money(a.cash, "cash", allow_zero=True), code, date.today(),
                             max(1, min(a.weeks, 52)), max(0, a.late_days))
    print(f"{'Week of':<12}{'In':>12}{'Out':>12}{'Cash':>14}")
    for r in rows:
        print(f"{r['start'].isoformat():<12}{r['in']:>12,.2f}{r['out']:>12,.2f}{r['cash']:>14,.2f}{'  <-- below zero' if r['cash'] < 0 else ''}")
    low = min(rows, key=lambda r: r["cash"])
    short = next((r for r in rows if r["cash"] < 0), None)
    print(f"Lowest point: {fmt(low['cash'], code)} in the week of {low['start']}")
    if skipped:
        print(f"Left out: items in {', '.join(skipped)}")
    if short:
        print(f"WARNING: cash runs out in the week of {short['start']}. Tell the owner today.")
    return 1 if short else 0


if __name__ == "__main__":
    run(main)
