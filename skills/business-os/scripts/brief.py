#!/usr/bin/env python3
"""What needs doing, worked out from the records instead of from memory.

  brief.py            start of every session: what is broken, late or due
  brief.py --weekly   adds profit, pipeline and target progress
  brief.py --json     the same findings for another tool

Every number comes from the business folder. Anything not recorded is printed
as "unknown" rather than guessed.
"""
import argparse
import json
from datetime import date, timedelta
from decimal import Decimal

import approvals
import invoices
import ledger
import pipeline
from common import BosError, add_dir_arg, fmt, read_chain, read_json, run, workspace
from validate_state import check_policy, check_state

SOON = 7        # days ahead for deadlines
RENEWAL = 30    # days ahead for renewals and expiries
KPI_STALE = 10  # days before a measured number is called old


def days_text(n):
    return f"{-n}d late" if n < 0 else "today" if n == 0 else f"in {n}d"


def target_progress(target, state, entries, today):
    """One target -> dict with current value, pace needed and status."""
    start, by = date.fromisoformat(target["start"]), date.fromisoformat(target["by"])
    goal, current, source = Decimal(str(target["target"])), None, None
    if target["metric"] == "revenue":
        code = target.get("unit") or state["business"]["currency"]
        current = sum((Decimal(e["amount"]) for e in entries
                       if e["type"] == "income" and e["currency"] == code and e["date"] >= target["start"]), Decimal(0))
        source = "ledger"
    else:
        known = [k for k in state.get("kpis", []) if k["metric"] == target["metric"] and k["value"] is not None]
        if known:
            last = max(known, key=lambda k: k["date"])
            current, source = Decimal(str(last["value"])), f"{last['source']}, {last['date']}"
    out = {"metric": target["metric"], "target": goal, "by": by, "current": current, "source": source}
    left = (by - today).days
    if current is None:
        out["status"] = "unknown: never measured"
    elif current >= goal:
        out["status"] = "reached"
    elif left < 0:
        out["status"] = "missed"
    else:
        total = max(1, (by - start).days)
        passed = min(max(0, (today - start).days), total)
        expected = goal * passed / total
        out["per_week"] = (goal - current) * 7 / max(1, left)
        out["status"] = "on pace" if current >= expected else "behind"
    return out


def gather(root, today):
    """Return (findings, context). A finding is (priority, area, text); 1 is most urgent."""
    found, ctx = [], {}

    def attempt(area, fn, default):
        try:
            return fn()
        except BosError as exc:
            found.append((1, area, str(exc)))
            return default

    if (root / "STOP").exists():
        found.append((1, "stop", "STOP file present: no outside action until the owner removes it"))
    policy = attempt("records", lambda: read_json(root / "policy.json"), None)
    state = attempt("records", lambda: read_json(root / "business-state.json"), None)
    if policy is None:
        found.append((1, "records", "policy.json missing or unreadable: everything is ASK"))
    if state is None:
        found.append((1, "records", "business-state.json missing or unreadable"))
        state = {}
    errors = (check_policy(policy)[0] if policy is not None else []) + (check_state(state, policy)[0] if state else [])
    if errors:
        found.append((2, "records", f"{len(errors)} record error(s), first: {errors[0]}. Run validate_state.py"))
    entries = attempt("ledger", lambda: read_chain(root / "ledger.jsonl"), [])
    attempt("gate log", lambda: read_chain(root / "gate_log.jsonl"), [])

    for a in attempt("approvals", lambda: approvals.load(root), {}).values():
        if a["status"] == "pending":
            found.append((3, "decision", f"{a['id']} waiting for the owner: {a['summary']}"))
        elif a["status"] == "granted" and a["expires"] >= today.isoformat():
            found.append((2, "approved", f"{a['id']} approved, not done yet: {a['summary']} (expires {a['expires']})"))
    for i in attempt("invoices", lambda: invoices.open_items(root, today), []):
        if i["late"] > 0:
            found.append((2, "money", f"{i['id']} {i['client']} owes {fmt(i['balance'], i['currency'])}, "
                                      f"{i['late']}d late: {invoices.next_step(i['late'])}"))
    for d in attempt("pipeline", lambda: pipeline.due(root, today), []):
        first = d["stage"] == "prospect"
        found.append((2 if d["stage"] in ("replied", "call", "proposal") else 4, "sales",
                      f"{d['id']} {d['name']} ({d['stage']}): " + ("first message" if first else "next step") + f" due {d['next']}"))
    ctx.update(entries=entries, state=state)
    if errors:  # dates below may be malformed; the record error above comes first
        return sorted(found, key=lambda f: f[0]), ctx
    for p in state.get("projects", []):
        if p["stage"] != "closed":
            left = (date.fromisoformat(p["deadline"]) - today).days
            if left <= SOON:
                found.append((1 if left < 0 else 2, "delivery",
                              f"{p['client']}: due {p['deadline']} ({days_text(left)}). Next: {p.get('next_step') or 'not recorded'}"))
    for item in [(w["item"], w["date"]) for w in state.get("watchlist", [])] + \
                [(f"{r['name']} {fmt(r['amount'], r['currency'])}", r["next"]) for r in state.get("recurring", [])
                 if r["type"] == "expense"]:
        left = (date.fromisoformat(item[1]) - today).days
        if left <= RENEWAL:
            found.append((2 if left < 0 else 3 if left <= SOON else 5, "renewal", f"{item[0]}: {item[1]} ({days_text(left)})"))
    latest = {}
    for k in state.get("kpis", []):
        latest[k["metric"]] = max(latest.get(k["metric"], ""), k["date"])
    for metric, day in latest.items():
        age = (today - date.fromisoformat(day)).days
        if age > KPI_STALE:
            found.append((5, "numbers", f"{metric} last measured {day} ({age}d ago)"))
    ctx["targets"] = [target_progress(t, state, entries, today) for t in state.get("targets", [])]
    return sorted(found, key=lambda f: f[0]), ctx


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    ap.add_argument("--weekly", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root, today = workspace(a.dir), date.today()
    found, ctx = gather(root, today)
    if a.json:
        print(json.dumps({"date": today.isoformat(),
                          "findings": [{"priority": p, "area": r, "text": t} for p, r, t in found],
                          "targets": ctx.get("targets", [])}, indent=2, default=str, ensure_ascii=False))
        return 0
    name = (ctx["state"].get("business") or {}).get("name") if isinstance(ctx["state"].get("business"), dict) else None
    print(f"{name or root.name}, {today}")
    if not found:
        print("\nNothing broken, late or due. Work on the constraint (references/playbook.md).")
    for p, area, text in found:
        print(f"  {p} {area:<9} {text}")
    print()
    for t in ctx.get("targets", []):
        line = f"Target {t['metric']}: {'unknown' if t['current'] is None else format(t['current'], ',.10g')} of " \
               f"{t['target']:,} by {t['by']}, {t['status']}"
        if "per_week" in t:
            line += f"; needs {t['per_week']:,.1f} a week"
        print(line + (f" [{t['source']}]" if t["source"] else ""))
    if a.weekly:
        week = today - timedelta(days=6)
        before = week - timedelta(days=7)
        now = ledger.totals(ledger.between(ctx["entries"], week, today))
        prior = ledger.totals(ledger.between(ctx["entries"], before, week - timedelta(days=1)))
        print(f"\nProfit {week} to {today} (week before)")
        for code in sorted(set(now) | set(prior)):
            x, y = ((t[code]["income"], t[code]["expense"]) if code in t else (Decimal(0), Decimal(0)) for t in (now, prior))
            print(f"  {code} income {x[0]:,.2f} ({y[0]:,.2f}), expense {x[1]:,.2f} ({y[1]:,.2f}), "
                  f"profit {x[0] - x[1]:,.2f} ({y[0] - y[1]:,.2f})")
        if not now and not prior:
            print("  no entries")
        try:
            s = pipeline.stats(pipeline.load(root))
            print("\n" + pipeline.rate(s["replied"], s["contacted"], "Reply rate"))
            print(pipeline.rate(s["won"], s["closed"], "Win rate"))
        except BosError:
            pass  # already listed as a finding
        if ctx["entries"]:
            print(f"\nLedger head {ctx['entries'][-1]['hash'][:16]} ({len(ctx['entries'])} entries)")
    return 0


if __name__ == "__main__":
    run(main)
