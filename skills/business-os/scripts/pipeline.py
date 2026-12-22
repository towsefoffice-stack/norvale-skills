#!/usr/bin/env python3
"""Sales pipeline with follow-up limits and a do-not-contact list that sticks.

  add --name "Acme Dental" --contact hello@acme.example --source https://acme.example/contact \\
      --problem "no online booking" --value 499 --currency USD
  touch P-0001 --outcome sent|replied|no|stop|bounced [--note ...]
  move P-0001 --stage call|proposal|won|lost [--reason ...]
  due        list        stats        dnc add|list|check IDENTIFIER [--reason ...]

touch records what already happened. Sending itself goes through approval_check.py.
"""
import argparse
from datetime import date, timedelta
from decimal import Decimal

from common import (BosError, add_dir_arg, currency, dnc_match, fmt, load_dnc, lock, money, norm_contact,
                    parse_date, read_json, run, workspace, write_json)

STAGES = ("prospect", "contacted", "replied", "call", "proposal", "won", "lost")
OPEN = STAGES[:-2]
MIN_SAMPLE = 10


def load(root):
    return read_json(root / "pipeline.json", [])


def limits(root):
    policy = read_json(root / "policy.json", {})
    return policy.get("followup_max", 2), policy.get("followup_min_days", 3)


def sent_since_reply(deal):
    n = 0
    for t in deal["touches"]:
        n = n + 1 if t["outcome"] == "sent" else 0 if t["outcome"] == "replied" else n
    return n


def due(root, today=None):
    today = (today or date.today()).isoformat()
    return sorted((d for d in load(root) if d["stage"] in OPEN and d.get("next") and d["next"] <= today
                   and not dnc_match(root, d["contact"])), key=lambda d: d["next"])


def stats(deals):
    contacted = [d for d in deals if any(t["outcome"] == "sent" for t in d["touches"])]
    replied = [d for d in contacted if any(t["outcome"] == "replied" for t in d["touches"])]
    won = [d for d in deals if d["stage"] == "won"]
    closed = [d for d in deals if d["stage"] in ("won", "lost")]
    return {"contacted": len(contacted), "replied": len(replied), "won": len(won), "closed": len(closed)}


def rate(part, whole, label):
    if whole < MIN_SAMPLE:
        return f"{label}: {part} of {whole} (too few to call a rate; needs {MIN_SAMPLE})"
    return f"{label}: {part} of {whole} = {part / whole:.0%}"


def block(root, identifier, reason):
    entries = load_dnc(root)
    if dnc_match(root, identifier):
        return False
    entries.append({"identifier": norm_contact(identifier), "reason": reason, "date": date.today().isoformat()})
    write_json(root / "do_not_contact.json", entries)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--name", required=True)
    p.add_argument("--contact", required=True, help="a channel the business publishes itself")
    p.add_argument("--source", required=True, help="where that contact is published, or how they reached you")
    p.add_argument("--problem", required=True, help="the specific problem observed or stated")
    p.add_argument("--value")
    p.add_argument("--currency")
    p = sub.add_parser("touch")
    p.add_argument("id")
    p.add_argument("--outcome", required=True, choices=("sent", "replied", "no", "stop", "bounced"))
    p.add_argument("--note", default="")
    p = sub.add_parser("move")
    p.add_argument("id")
    p.add_argument("--stage", required=True, choices=STAGES)
    p.add_argument("--reason", default="")
    p.add_argument("--next", help="date of the next step, YYYY-MM-DD")
    for name in ("due", "list", "stats"):
        sub.add_parser(name)
    p = sub.add_parser("dnc")
    p.add_argument("op", choices=("add", "list", "check"))
    p.add_argument("identifier", nargs="?")
    p.add_argument("--reason", default="asked not to be contacted")
    a = ap.parse_args(argv)
    root = workspace(a.dir)
    today = date.today()

    if a.cmd == "dnc":
        if a.op == "list":
            for e in load_dnc(root):
                print(f"{e['identifier']}  {e.get('date', '')}  {e.get('reason', '')}")
            return 0
        if not a.identifier:
            raise BosError("give an email, phone, handle or @domain.com")
        if a.op == "check":
            hit = dnc_match(root, a.identifier)
            print(f"BLOCKED: {hit.get('reason', '')}" if hit else "clear")
            return 3 if hit else 0
        with lock(root):
            print("added" if block(root, a.identifier, a.reason) else "already listed")
        return 0
    if a.cmd in ("due", "list"):
        rows = due(root) if a.cmd == "due" else load(root)
        for d in rows:
            value = fmt(d["value"], d["currency"]) if d["value"] else "-"
            print(f"{d['id']}  {d['name']:<22} {d['stage']:<10} {value:>14}  next {d.get('next') or '-'}  {d['problem']}")
        if not rows:
            print("Nothing due." if a.cmd == "due" else "Pipeline is empty.")
        return 0
    if a.cmd == "stats":
        deals = load(root)
        s = stats(deals)
        print(rate(s["replied"], s["contacted"], "Reply rate"))
        print(rate(s["won"], s["closed"], "Win rate"))
        for stage in OPEN:
            mine = [d for d in deals if d["stage"] == stage]
            if mine:
                sums = {}
                for d in mine:
                    if d["value"]:
                        sums[d["currency"]] = sums.get(d["currency"], Decimal(0)) + Decimal(d["value"])
                print(f"  {stage:<10} {len(mine):>3}  {', '.join(fmt(v, c) for c, v in sorted(sums.items()))}")
        return 0

    with lock(root):
        deals = load(root)
        if a.cmd == "add":
            if dnc_match(root, a.contact):
                raise BosError(f"{a.contact} is on the do-not-contact list")
            twin = next((d for d in deals if norm_contact(d["contact"]) == norm_contact(a.contact)), None)
            if twin:
                raise BosError(f"already in the pipeline as {twin['id']}")
            deal = {"id": f"P-{len(deals) + 1:04d}", "name": a.name, "contact": a.contact, "source": a.source,
                    "problem": a.problem, "value": str(money(a.value)) if a.value else None,
                    "currency": currency(a.currency) if a.value else None, "stage": "prospect",
                    "added": today.isoformat(), "next": today.isoformat(), "touches": []}
            write_json(root / "pipeline.json", deals + [deal])
            print(f"{deal['id']} {deal['name']}")
            return 0
        deal = next((d for d in deals if d["id"] == a.id), None)
        if deal is None:
            raise BosError(f"no deal {a.id}")
        if a.cmd == "move":
            if a.stage == "lost" and not a.reason:
                raise BosError("a lost deal needs --reason; that is what the monthly review learns from")
            deal["stage"] = a.stage
            if a.reason:
                deal["reason"] = a.reason
            if a.next:
                deal["next"] = parse_date(a.next, "next").isoformat()
            elif a.stage in ("won", "lost"):
                deal["next"] = None
            write_json(root / "pipeline.json", deals)
            print(f"{a.id} -> {a.stage}")
            return 0
        maximum, gap = limits(root)
        message = ""
        if a.outcome == "sent":
            if dnc_match(root, deal["contact"]):
                raise BosError(f"{deal['contact']} is on the do-not-contact list; report this send to the owner")
            before = sent_since_reply(deal)
            last = next((t["date"] for t in reversed(deal["touches"]) if t["outcome"] == "sent"), None)
            if before > maximum:
                raise BosError(f"already 1 message and {maximum} follow-ups without a reply; stop here")
            if before and (today - date.fromisoformat(last)).days < gap:
                raise BosError(f"last message was {last}; follow-ups wait {gap} days")
            final = before == maximum
            deal["next"] = None if final else (today + timedelta(days=max(gap, 1))).isoformat()
            deal["stage"] = "contacted" if deal["stage"] == "prospect" else deal["stage"]
            message = "last allowed follow-up; no more unless they reply" if final else f"follow up from {deal['next']}"
        elif a.outcome == "replied":
            deal["stage"] = "replied" if deal["stage"] in ("prospect", "contacted") else deal["stage"]
            deal["next"] = today.isoformat()
            message = "answer today"
        else:
            deal.update(stage="lost", next=None, reason=a.note or a.outcome)
            block(root, deal["contact"], {"no": "declined", "stop": "asked to stop", "bounced": "address bounced"}[a.outcome])
            message = "closed and added to do-not-contact"
        deal["touches"].append({"date": today.isoformat(), "outcome": a.outcome, "note": a.note})
        write_json(root / "pipeline.json", deals)
        print(f"{a.id} {a.outcome}: {message}")
    return 0


if __name__ == "__main__":
    run(main)
