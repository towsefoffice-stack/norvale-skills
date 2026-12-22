#!/usr/bin/env python3
"""Record owner approvals that are tied to one exact action.

  request  --action publish --summary "Post launch article" --file draft.md
  grant    A-0001 --words "yes, publish it"      (only after the owner said so)
  deny     A-0001 --words "not yet"
  list     [--all]

An approval fits one action, its recipients, its amount and the exact file
contents. If the draft changes after the yes, the approval no longer fits.
approval_check.py --approval A-0001 uses it up. Default life: 7 days.
"""
import argparse
from datetime import date, timedelta
from decimal import Decimal

from common import (BosError, add_dir_arg, append_chain, currency, file_sha256, fmt, lock, money,
                    norm_contact, now_iso, parse_date, read_chain, run, workspace)


def norm_action(value):
    return "_".join(str(value).strip().lower().replace("-", " ").split())


def load(root):
    """Fold the event log into {id: approval}."""
    items = {}
    for e in read_chain(root / "approvals.jsonl"):
        if e["event"] == "request":
            items[e["id"]] = dict(e, status="pending")
        else:
            items[e["id"]]["status"] = {"grant": "granted", "deny": "denied", "use": "used"}[e["event"]]
            items[e["id"]][e["event"]] = e
    return items


def problem(item, action, amount, code, to, sha):
    """Return why this approval does not cover the action, or None."""
    if item is None:
        return "no such approval"
    if item["status"] != "granted":
        return f"approval is {item['status']}, not granted"
    if parse_date(item["expires"], "expires") < date.today():
        return f"approval expired {item['expires']}"
    if item["action"] != action:
        return f"approval is for {item['action']}, not {action}"
    if item["to"] != sorted({norm_contact(t) for t in to}):
        return "recipients differ from the approved ones"
    if item["sha256"] != sha:
        return "file contents differ from what was approved" if item["sha256"] else "no file was part of the approval"
    if item["amount"] is None:
        return "no amount was approved" if amount is not None else None
    if amount is None:
        return "an amount was approved; pass --amount"
    if code != item["currency"]:
        return f"approved in {item['currency'] or 'percent'}, not {code or 'percent'}"
    if amount > Decimal(item["amount"]):
        return f"amount is above the approved {item['amount']}"
    return None


def describe(item):
    bits = [item["action"]]
    if item["amount"]:
        bits.append(fmt(item["amount"], item["currency"] or "") + ("" if item["currency"] else "%"))
    if item["to"]:
        bits.append("to " + ", ".join(item["to"]))
    if item["sha256"]:
        bits.append(f"{item['file']} ({item['sha256'][:8]})")
    return f"{item['id']} [{item['status']}] {item['summary']} | {' | '.join(bits)} | expires {item['expires']}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    req = sub.add_parser("request")
    req.add_argument("--action", required=True)
    req.add_argument("--summary", required=True, help="one line the owner can say yes or no to")
    req.add_argument("--amount", help="money, or the percent for --action discount")
    req.add_argument("--currency")
    req.add_argument("--to", action="append", default=[], help="recipient; repeat for several")
    req.add_argument("--file", help="exact content to be sent or published")
    req.add_argument("--days", type=int, default=7)
    for name in ("grant", "deny"):
        p = sub.add_parser(name)
        p.add_argument("id")
        p.add_argument("--words", required=True, help="the owner's own words")
    lst = sub.add_parser("list")
    lst.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    root = workspace(a.dir)
    log = root / "approvals.jsonl"

    if a.cmd == "list":
        shown = [i for i in load(root).values() if a.all or i["status"] in ("pending", "granted")]
        print("\n".join(describe(i) for i in shown) or "No open approvals.")
        return 0
    with lock(root):
        items = load(root)
        if a.cmd == "request":
            action = norm_action(a.action)
            if not 1 <= a.days <= 30:
                raise BosError("--days must be 1-30")
            amount = str(money(a.amount)) if a.amount is not None else None
            if action in ("spend", "refund", "discount") and amount is None:
                raise BosError(f"{action} needs --amount")
            code = currency(a.currency) if amount and action != "discount" else None
            entry = {"event": "request", "id": f"A-{len(items) + 1:04d}", "at": now_iso(), "action": action,
                     "summary": a.summary, "amount": amount, "currency": code,
                     "to": sorted({norm_contact(t) for t in a.to}),
                     "file": a.file, "sha256": file_sha256(a.file) if a.file else None,
                     "expires": (date.today() + timedelta(days=a.days)).isoformat()}
            append_chain(log, entry)
            print("ASK THE OWNER: " + describe(dict(entry, status="pending")))
            return 0
        item = items.get(a.id)
        if item is None:
            raise BosError(f"no approval {a.id}")
        if item["status"] != "pending":
            raise BosError(f"{a.id} is already {item['status']}")
        if not a.words.strip():
            raise BosError("--words must quote the owner")
        append_chain(log, {"event": a.cmd, "id": a.id, "at": now_iso(), "words": a.words})
        print(f"{a.id} {'granted' if a.cmd == 'grant' else 'denied'}")
    return 0


if __name__ == "__main__":
    run(main)
