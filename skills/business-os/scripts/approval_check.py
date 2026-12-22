#!/usr/bin/env python3
"""Decide whether an action may go ahead: AUTO, ASK or NEVER.

  approval_check.py --action spend --amount 20 --currency USD
  approval_check.py --action publish --lane blog-daily
  approval_check.py --action send_email --to a@x.com --file msg.txt --approval A-0003

Run it once, right before the action. Decisions are logged and count toward
daily and 30-day caps; --dry-run looks without logging or using anything up.
Exit: 0 AUTO, 2 ASK, 3 NEVER, 1 error. Only exit 0 means go.
Anything unclear (missing policy, bad amount, unknown action) is ASK.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import approvals
from common import (BosError, add_dir_arg, append_chain, currency, dnc_match, file_sha256, fmt, lock, money,
                    norm_contact, now_iso, read_chain, read_json, run, workspace)
from validate_state import SEND_ACTIONS, check_policy

NEVER = {"spam", "fabricate", "contact_do_not_contact", "share_personal_data", "enter_credentials",
         "fake_engagement", "buy_reviews", "buy_followers", "evade_ban"}
INTERNAL = {"research", "draft", "produce", "quality_check", "update_records", "analyze"}
CAPPED = ("spend", "refund")
CODES = {"AUTO": 0, "ASK": 2, "NEVER": 3}


def used(log, days=None, today=None, **match):
    """Entries that were allowed, filtered by field and by age."""
    now = datetime.now(timezone.utc)
    for e in log:
        when = datetime.fromisoformat(e["at"])
        if e["verdict"] != "AUTO" or any(e.get(k) != v for k, v in match.items()):
            continue
        if days and when < now - timedelta(days=days):
            continue
        if today and when.astimezone().date() != today:
            continue
        yield e


def decide(root, action, amount=None, code=None, to=(), lane_id=None, sha=None, approval=None):
    """Return (verdict, reason, how). Pure: writes nothing."""
    if action in NEVER:
        return "NEVER", f"{action} is never allowed", None
    if action in INTERNAL:
        return "AUTO", "internal work", "internal"
    if (root / "STOP").exists():
        return "NEVER", "the owner's STOP file is in place; only the owner removes it", None
    for contact in to:
        hit = dnc_match(root, contact)
        if hit:
            return "NEVER", f"{contact} is on the do-not-contact list ({hit.get('reason') or 'no reason noted'})", None
    policy = read_json(root / "policy.json")
    if policy is None:
        return "ASK", "policy.json is missing, so nothing is pre-authorized", None
    errors, _ = check_policy(policy)
    if errors:
        return "ASK", f"policy.json is invalid, so nothing is pre-authorized: {errors[0]}", None
    if action in {approvals.norm_action(x) for x in policy.get("never_actions", [])}:
        return "NEVER", f"{action} is on the owner's never list", None
    stops = {approvals.norm_action(x) for x in policy.get("stops", [])}
    if "all" in stops or action in stops or (lane_id and approvals.norm_action(lane_id) in stops):
        return "NEVER", "the owner stopped this; resume only on a new instruction", None
    if action in CAPPED + ("discount",) and amount is None:
        return "ASK", f"{action} needs a valid --amount", None
    if action == "discount" and amount > Decimal(str(policy.get("max_discount_percent", 0))):
        return "NEVER", f"{amount}% is above the owner's {policy.get('max_discount_percent', 0)}% maximum", None
    if action in SEND_ACTIONS and not to:
        return "ASK", "name every recipient with --to so the do-not-contact list can be checked", None

    if approval:
        why = approvals.problem(approvals.load(root).get(approval), action, amount, code, to, sha)
        return ("ASK", f"{approval}: {why}", None) if why else ("AUTO", f"owner approved this in {approval}", "approval")

    if action in {approvals.norm_action(x) for x in policy.get("ask_actions", [])}:
        return "ASK", f"{action} is on the owner's ask list", None
    log = read_chain(root / "gate_log.jsonl")
    if lane_id:
        lane = next((x for x in policy.get("lanes", []) if x["id"] == lane_id), None)
        if lane is None:
            return "ASK", f"no lane {lane_id!r} in policy.json", None
        if lane["action"] != action:
            return "ASK", f"lane {lane_id} covers {lane['action']}, not {action}", None
        if date.fromisoformat(lane["expires"]) < date.today():
            return "ASK", f"lane {lane_id} expired {lane['expires']}", None
        if action in SEND_ACTIONS:
            audience = root / lane["audience_file"]
            if not audience.is_file():
                return "ASK", f"lane {lane_id}: {lane['audience_file']} not found", None
            allowed = {norm_contact(x) for x in audience.read_text(encoding="utf-8").splitlines() if x.strip()}
            outside = [t for t in to if norm_contact(t) not in allowed]
            if outside:
                return "ASK", f"{outside[0]} is not on lane {lane_id}'s approved list", None
        units = len(to) if action in SEND_ACTIONS else 1
        done = sum(e["units"] for e in used(log, today=date.today(), lane=lane_id, how="lane"))
        if done + units > lane["max_per_day"]:
            return "ASK", f"lane {lane_id} allows {lane['max_per_day']} a day; {done} already used", None
        return "AUTO", f"lane {lane_id}, {done + units} of {lane['max_per_day']} today", "lane"
    if action in CAPPED:
        limit = Decimal(str(policy.get(f"{action}_auto_limit", 0)))
        cap = Decimal(str(policy.get(f"{action}_auto_cap_30d", limit)))
        if code != policy["currency"]:
            return "ASK", f"limits are in {policy['currency']}; this is in {code or 'an unnamed currency'}", None
        if amount > limit:
            return "ASK", f"{fmt(amount, code)} is above the {fmt(limit, code)} automatic limit", None
        spent = sum((Decimal(e["amount"]) for e in used(log, days=30, action=action, how="limit")), Decimal(0))
        if spent + amount > cap:
            return "ASK", f"{fmt(spent, code)} already used in 30 days; cap is {fmt(cap, code)}", None
        return "AUTO", f"within limits, {fmt(spent + amount, code)} of {fmt(cap, code)} in 30 days", "limit"
    return "ASK", f"{action} needs the owner's approval", None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    ap.add_argument("--action", required=True)
    ap.add_argument("--amount", help="money, or the percent for --action discount")
    ap.add_argument("--currency")
    ap.add_argument("--to", action="append", default=[], help="recipient; repeat for several")
    ap.add_argument("--lane")
    ap.add_argument("--file", help="exact content that will go out")
    ap.add_argument("--approval", metavar="A-0001")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    root = workspace(a.dir)
    action = approvals.norm_action(a.action)
    with lock(root):
        try:
            amount = money(a.amount) if a.amount is not None else None
            code = currency(a.currency) if a.currency else None
            sha = file_sha256(a.file) if a.file else None
            verdict, reason, how = decide(root, action, amount, code, a.to, a.lane, sha, a.approval)
        except BosError as exc:
            if action in NEVER:
                verdict, reason, how = "NEVER", f"{action} is never allowed", None
            else:
                verdict, reason, how = "ASK", str(exc), None
            amount = code = None
        if not a.dry_run:
            append_chain(root / "gate_log.jsonl", {
                "at": now_iso(), "action": action, "verdict": verdict, "reason": reason, "how": how,
                "amount": str(amount) if amount is not None else None, "currency": code, "lane": a.lane,
                "units": max(1, len(a.to)), "to": a.to, "approval": a.approval})
            if how == "approval":
                append_chain(root / "approvals.jsonl", {"event": "use", "id": a.approval, "at": now_iso()})
    print(f"{verdict}: {reason}")
    return CODES[verdict]


if __name__ == "__main__":
    run(main)
