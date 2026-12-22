#!/usr/bin/env python3
"""Invoices: create, record payments (posted to the ledger), chase what is late.

  create --client "Acme" --amount 499 --currency USD --due 2027-01-15 --for "Package A"
  pay INV-0001 --amount 200 [--date D]
  aging          void INV-0001 --reason "..."          render INV-0001 --out inv.html

Sending an invoice or a reminder is client contact: run approval_check.py first.
"""
import argparse
import html
from datetime import date
from decimal import Decimal
from pathlib import Path

import ledger
from common import (BosError, add_dir_arg, currency, fmt, lock, money, parse_date, read_json, run, workspace,
                    write_json)

STAGES = ((30, "owner decides: call, pause work, or write off"), (14, "firm reminder with a stop-work date"),
          (7, "second reminder, ask if anything is blocking payment"), (1, "friendly reminder"))


def load(root):
    return read_json(root / "invoices.json", [])


def balance(inv):
    return Decimal(inv["amount"]) - sum((Decimal(p["amount"]) for p in inv["payments"]), Decimal(0))


def open_items(root, today=None):
    today = today or date.today()
    items = [dict(i, balance=balance(i), late=(today - date.fromisoformat(i["due"])).days)
             for i in load(root) if not i.get("void") and balance(i) > 0]
    return sorted(items, key=lambda i: -i["late"])


def next_step(late):
    return next((text for days, text in STAGES if late >= days), "not due yet")


def render(inv, business):
    e = lambda x: html.escape(str(x))  # noqa: E731
    rows = "".join(f"<tr><td>Payment received {e(p['date'])}</td><td>-{fmt(p['amount'])}</td></tr>" for p in inv["payments"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(inv['id'])}</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:680px;margin:48px auto;padding:0 20px;color:#1a1a1a}}
table{{width:100%;border-collapse:collapse;margin:32px 0}}td,th{{padding:10px 0;border-bottom:1px solid #ccc;text-align:left}}
td:last-child,th:last-child{{text-align:right;font-variant-numeric:tabular-nums}}</style></head><body>
<h1>Invoice {e(inv['id'])}</h1><p><strong>From</strong> {e(business)}<br><strong>To</strong> {e(inv['client'])}<br>
Issued {e(inv['issued'])}, due {e(inv['due'])}</p>
<table><tr><th>Description</th><th>{e(inv['currency'])}</th></tr>
<tr><td>{e(inv['for'])}</td><td>{fmt(inv['amount'])}</td></tr>{rows}
<tr><td><strong>Balance due</strong></td><td><strong>{fmt(balance(inv))}</strong></td></tr></table>
<p>Payment details: [owner adds these]</p></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("create")
    for flag in ("--client", "--amount", "--currency", "--due"):
        p.add_argument(flag, required=True)
    p.add_argument("--for", dest="what", required=True)
    p.add_argument("--issued", default=date.today().isoformat())
    p = sub.add_parser("pay")
    p.add_argument("id")
    p.add_argument("--amount", required=True)
    p.add_argument("--date", default=date.today().isoformat())
    sub.add_parser("aging")
    p = sub.add_parser("void")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    p = sub.add_parser("render")
    p.add_argument("id")
    p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = workspace(a.dir)

    if a.cmd == "aging":
        items = open_items(root)
        for i in items:
            state = f"{i['late']}d late" if i["late"] > 0 else f"due in {-i['late']}d"
            print(f"{i['id']}  {i['client']:<20} {fmt(i['balance'], i['currency']):>16}  {state:<12} {next_step(i['late'])}")
        for code in sorted({i["currency"] for i in items}):
            mine = [i for i in items if i["currency"] == code]
            print(f"Open {fmt(sum(i['balance'] for i in mine), code)}, "
                  f"late {fmt(sum((i['balance'] for i in mine if i['late'] > 0), Decimal(0)), code)}")
        if not items:
            print("No open invoices.")
        return 0
    with lock(root):
        items = load(root)
        if a.cmd == "create":
            issued, due = parse_date(a.issued, "issued"), parse_date(a.due, "due")
            if due < issued:
                raise BosError("due date is before the issue date")
            inv = {"id": f"INV-{len(items) + 1:04d}", "client": a.client, "for": a.what, "amount": str(money(a.amount)),
                   "currency": currency(a.currency), "issued": issued.isoformat(), "due": due.isoformat(), "payments": []}
            write_json(root / "invoices.json", items + [inv])
            print(f"{inv['id']} {inv['client']} {fmt(inv['amount'], inv['currency'])} due {inv['due']}")
            return 0
        inv = next((i for i in items if i["id"] == a.id), None)
        if inv is None:
            raise BosError(f"no invoice {a.id}")
        if a.cmd == "render":
            name = (read_json(root / "business-state.json", {}).get("business") or {}).get("name", "")
            Path(a.out).write_text(render(inv, name), encoding="utf-8")
            print(f"Wrote {a.out}. Add payment details before it goes out.")
            return 0
        if inv.get("void"):
            raise BosError(f"{a.id} is void")
        if a.cmd == "void":
            if inv["payments"]:
                raise BosError(f"{a.id} has payments; refund them through the ledger first")
            inv["void"] = {"date": date.today().isoformat(), "reason": a.reason}
            write_json(root / "invoices.json", items)
            print(f"{a.id} void")
            return 0
        amount, day = money(a.amount), parse_date(a.date)
        if amount > balance(inv):
            raise BosError(f"payment is more than the {fmt(balance(inv), inv['currency'])} balance")
        ref = f"{a.id}-P{len(inv['payments']) + 1}"
        inv["payments"].append({"date": day.isoformat(), "amount": str(amount), "reference": ref})
        ledger.add_entry(root, "income", amount, inv["currency"], "sales", f"{inv['client']}: {inv['for']}", ref, day)
        write_json(root / "invoices.json", items)
        print(f"{ref} {fmt(amount, inv['currency'])} received, {fmt(balance(inv), inv['currency'])} left")
    return 0


if __name__ == "__main__":
    run(main)
