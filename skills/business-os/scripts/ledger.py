#!/usr/bin/env python3
"""Append-only, hash-chained money ledger.

  add --type income --amount 499 --currency USD --category sales --note "Package A" --reference INV-0001-P1
  reverse L-0007 --note "entered twice"
  list [--month 2026-12]      summary [--month 2026-12 | --from D --to D]
  reconcile bank.csv          verify            export --out ledger.csv

Types: income, expense (profit and loss), transfer_in, transfer_out (owner
money and loans: they move cash, not profit). Entries are never edited; use
reverse. Currencies are totalled separately and never added together.
The hash chain catches edits; it cannot catch someone rewriting the whole
file, so keep a backup and note the head hash in the weekly report.
"""
import argparse
import csv
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from common import (BosError, add_dir_arg, append_chain, currency, fmt, lock, money, now_iso, parse_date,
                    read_chain, run, workspace)

SIGN = {"income": 1, "expense": -1, "transfer_in": 1, "transfer_out": -1}


def add_entry(root, kind, amount, code, category, note="", reference="", day=None, allow_duplicate=False):
    """Append an entry. Caller holds the lock."""
    log = read_chain(root / "ledger.jsonl")
    day = day or date.today()
    if day > date.today():
        raise BosError(f"{day} is in the future; the ledger records money that has moved")
    if not allow_duplicate:
        undone = {e.get("reverses") for e in log}
        for e in log:
            if e["id"] in undone or e.get("reverses") or e["type"] != kind or e["currency"] != code \
                    or Decimal(e["amount"]) != amount:
                continue
            if (reference and e["reference"] == reference) or \
                    (not reference and e["date"] == day.isoformat() and e["category"] == category and e["note"] == note):
                raise BosError(f"looks like a duplicate of {e['id']}; add --allow-duplicate if it is real")
    return append_chain(root / "ledger.jsonl", {
        "id": f"L-{len(log) + 1:04d}", "at": now_iso(), "date": day.isoformat(), "type": kind,
        "amount": str(amount), "currency": code, "category": category, "note": note, "reference": reference})


def between(entries, start=None, end=None):
    return [e for e in entries if (not start or e["date"] >= start.isoformat())
            and (not end or e["date"] <= end.isoformat())]


def totals(entries):
    """{currency: {type: Decimal, 'categories': {(type, category): Decimal}}}"""
    out = {}
    for e in entries:
        t = out.setdefault(e["currency"], dict({k: Decimal(0) for k in SIGN}, categories={}))
        amount = Decimal(e["amount"])  # negative on reversals, so totals net out
        t[e["type"]] += amount
        key = (e["type"], e["category"])
        t["categories"][key] = t["categories"].get(key, Decimal(0)) + amount
    return out


def month_range(text):
    start = parse_date(f"{text}-01", "month")
    return start, (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def read_bank(path, date_col, amount_col):
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except (OSError, UnicodeDecodeError) as exc:
        raise BosError(f"cannot read {path}: {exc}")
    out = []
    for n, row in enumerate(rows, 2):
        if date_col not in row or amount_col not in row:
            raise BosError(f"CSV needs columns {date_col!r} and {amount_col!r}; found {list(row)}")
        raw = (row[amount_col] or "").replace(",", "").strip()
        try:
            amount = Decimal(raw)
            if not amount.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            raise BosError(f"{path} line {n}: bad amount {row[amount_col]!r}")
        out.append((parse_date((row[date_col] or "").strip(), f"line {n} date"), amount,
                    " ".join(v for k, v in row.items() if k not in (date_col, amount_col) and isinstance(v, str))))
    return out


def reconcile(entries, bank, tolerance):
    """Pair ledger and bank rows by exact amount, nearest date first."""
    undone = {e.get("reverses") for e in entries}
    book = [e for e in entries if not e.get("reverses") and e["id"] not in undone]
    pairs = sorted((abs((date.fromisoformat(e["date"]) - b[0]).days), i, j)
                   for i, e in enumerate(book) for j, b in enumerate(bank)
                   if SIGN[e["type"]] * Decimal(e["amount"]) == b[1])
    seen_i, seen_j = set(), set()
    for gap, i, j in pairs:
        if gap <= tolerance and i not in seen_i and j not in seen_j:
            seen_i.add(i)
            seen_j.add(j)
    return (len(seen_i), [e for i, e in enumerate(book) if i not in seen_i],
            [b for j, b in enumerate(bank) if j not in seen_j])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--type", choices=list(SIGN), required=True)
    p.add_argument("--amount", required=True)
    p.add_argument("--currency", required=True)
    p.add_argument("--category", required=True)
    p.add_argument("--note", default="")
    p.add_argument("--reference", default="")
    p.add_argument("--date")
    p.add_argument("--allow-duplicate", action="store_true")
    p = sub.add_parser("reverse")
    p.add_argument("id")
    p.add_argument("--note", required=True)
    for name in ("list", "summary"):
        p = sub.add_parser(name)
        p.add_argument("--month", metavar="YYYY-MM")
        p.add_argument("--from", dest="start")
        p.add_argument("--to", dest="end")
    p = sub.add_parser("reconcile")
    p.add_argument("csv")
    p.add_argument("--currency", required=True)
    p.add_argument("--date-col", default="date")
    p.add_argument("--amount-col", default="amount", help="signed: money in positive, money out negative")
    p.add_argument("--days", type=int, default=3, help="date tolerance (default 3)")
    sub.add_parser("verify")
    sub.add_parser("export").add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = workspace(a.dir)
    path = root / "ledger.jsonl"

    if a.cmd == "add":
        with lock(root):
            e = add_entry(root, a.type, money(a.amount), currency(a.currency), a.category.strip().lower(), a.note,
                          a.reference, parse_date(a.date) if a.date else None, a.allow_duplicate)
        print(f"{e['id']} {e['date']} {e['type']} {fmt(e['amount'], e['currency'])} [{e['category']}] {e['note']}")
        return 0
    if a.cmd == "reverse":
        with lock(root):
            log = read_chain(path)
            old = next((e for e in log if e["id"] == a.id), None)
            if old is None:
                raise BosError(f"no entry {a.id}")
            if old.get("reverses") or any(e.get("reverses") == a.id for e in log):
                raise BosError(f"{a.id} is a reversal or already reversed")
            e = append_chain(path, {
                "id": f"L-{len(log) + 1:04d}", "at": now_iso(), "date": date.today().isoformat(),
                "type": old["type"], "amount": str(-Decimal(old["amount"])), "currency": old["currency"],
                "category": old["category"], "note": a.note, "reference": old["reference"], "reverses": a.id})
        print(f"{e['id']} reverses {a.id}")
        return 0

    entries = read_chain(path)
    if a.cmd == "verify":
        print(f"PASS: {len(entries)} entries intact; head {entries[-1]['hash'][:16] if entries else '-'}")
        return 0
    if a.cmd == "export":
        fields = ["id", "date", "type", "amount", "currency", "category", "note", "reference", "reverses"]
        with open(a.out, "w", newline="", encoding="utf-8") as handle:
            w = csv.DictWriter(handle, fields, extrasaction="ignore", restval="")
            w.writeheader()
            # A leading = + - @ in free text would run as a formula in a spreadsheet.
            w.writerows({k: ("'" + v if k in ("note", "category", "reference") and str(v)[:1] in "=+-@" and v else v)
                         for k, v in e.items()} for e in entries)
        print(f"Wrote {len(entries)} entries to {a.out}")
        return 0
    if a.cmd == "reconcile":
        code = currency(a.currency)
        bank = read_bank(a.csv, a.date_col, a.amount_col)
        if not bank:
            raise BosError("the bank file has no rows")
        gap = timedelta(days=a.days)
        first, last = min(b[0] for b in bank), max(b[0] for b in bank)
        book = [e for e in between(entries, first - gap, last + gap) if e["currency"] == code]
        matched, only_book, only_bank = reconcile(book, bank, a.days)
        only_book = [e for e in only_book if first.isoformat() <= e["date"] <= last.isoformat()]
        print(f"Matched {matched}. Statement {first} to {last}")
        for b in only_bank:
            print(f"  BANK ONLY    {b[0]} {b[1]:>12,.2f} {b[2]}")
        for e in only_book:
            print(f"  LEDGER ONLY  {e['date']} {SIGN[e['type']] * Decimal(e['amount']):>12,.2f} {e['id']} {e['note']}")
        print("PASS: everything matches" if not only_bank and not only_book else
              f"FAIL: {len(only_bank)} missing from ledger, {len(only_book)} missing from bank")
        return 1 if only_bank or only_book else 0

    start, end = month_range(a.month) if a.month else (
        parse_date(a.start, "--from") if a.start else None, parse_date(a.end, "--to") if a.end else None)
    entries = between(entries, start, end)
    if a.cmd == "list":
        for e in entries:
            print(f"{e['id']}  {e['date']}  {e['type']:<12} {fmt(e['amount'], e['currency']):>16}  "
                  f"{e['category']:<14} {e['note']} {e['reference']}".rstrip())
        return 0
    print(f"Period: {start or 'start'} to {end or 'today'}, {len(entries)} entries")
    for code, t in sorted(totals(entries).items()):
        print(f"\n{code}\n  Income    {t['income']:>14,.2f}\n  Expense   {t['expense']:>14,.2f}\n"
              f"  Profit    {t['income'] - t['expense']:>14,.2f}")
        moved = t["transfer_in"] - t["transfer_out"]
        print(f"  Cash move {t['income'] - t['expense'] + moved:>14,.2f}" + ("  (includes owner/loan transfers)" if moved else ""))
        for (kind, cat), value in sorted(t["categories"].items(), key=lambda x: (x[0][0], -x[1])):
            print(f"    {kind:<12} {cat:<16} {value:>12,.2f}")
    return 0


if __name__ == "__main__":
    run(main)
