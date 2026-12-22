#!/usr/bin/env python3
"""Validate business-state.json and policy.json together.

  python3 validate_state.py --dir business [--strict]
Exit 0 = usable (warnings allowed unless --strict), 1 = fix before operating.
"""
import argparse
import re
from datetime import date

from common import BosError, add_dir_arg, currency, load_dnc, money, parse_date, read_json, run, workspace

STAGES = ("idea", "launched", "revenue", "scaling")
CADENCES = ("weekly", "monthly", "quarterly", "yearly")
SECRET_KEY = re.compile(r"(^|_)(password|passwd|api_?key|secret|private_key|access_token|auth_token|cvv)$", re.I)
SECRET_VALUE = re.compile(r"\b(sk_live_\w{8,}|sk-[\w-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|xox[abpr]-[\w-]{10,})"
                          r"|-----BEGIN [A-Z ]*PRIVATE KEY|\bpass(word|wd)?\s*(is|[:=])\s*\S+", re.I)
SEND_ACTIONS = ("send_email", "send_dm", "outreach")
LANE_ACTIONS = ("publish",) + SEND_ACTIONS


def check_policy(policy):
    """Return (errors, warnings). Used by the gate as well: a bad policy grants nothing."""
    errors, warnings = [], []
    if not isinstance(policy, dict):
        return ["policy.json must be an object"], warnings

    def attempt(fn, *args, **kw):
        try:
            return fn(*args, **kw)
        except BosError as exc:
            errors.append(f"policy: {exc}")

    attempt(currency, policy.get("currency"))
    for key in ("spend_auto_limit", "spend_auto_cap_30d", "refund_auto_limit", "refund_auto_cap_30d"):
        value = policy.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"policy: {key} must be a number")
        else:
            attempt(money, value, key, allow_zero=True)
    for kind in ("spend", "refund"):
        limit, cap = policy.get(f"{kind}_auto_limit", 0), policy.get(f"{kind}_auto_cap_30d")
        if limit and cap is None:
            warnings.append(f"policy: {kind}_auto_cap_30d not set, so the total for 30 days is capped at one {kind}_auto_limit")
    top = policy.get("max_discount_percent", 0)
    if isinstance(top, bool) or not isinstance(top, (int, float)) or not 0 <= top <= 100:
        errors.append("policy: max_discount_percent must be 0-100")
    for key in ("followup_max", "followup_min_days"):
        value = policy.get(key, 2)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            errors.append(f"policy: {key} must be a whole number, 0 or more")
    for key in ("never_actions", "ask_actions", "stops", "hook_allow_tools"):
        value = policy.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            errors.append(f"policy: {key} must be a list of strings")
    lanes, seen = policy.get("lanes", []), set()
    if "preauthorized_lanes" in policy:
        errors.append("policy: preauthorized_lanes (v1) is not used any more; write lanes as objects, see approval-gates.md")
    if not isinstance(lanes, list):
        return errors + ["policy: lanes must be a list"], warnings
    for i, lane in enumerate(lanes):
        if not isinstance(lane, dict):
            errors.append(f"policy: lanes[{i}] must be an object")
            continue
        name = lane.get("id")
        if not isinstance(name, str) or not name or name in seen:
            errors.append(f"policy: lanes[{i}] needs a unique id")
            name = f"lanes[{i}]"
        seen.add(name)
        if lane.get("action") not in LANE_ACTIONS:
            errors.append(f"policy: lane {name}: action must be one of {', '.join(LANE_ACTIONS)}")
        cap = lane.get("max_per_day")
        if isinstance(cap, bool) or not isinstance(cap, int) or cap < 1:
            errors.append(f"policy: lane {name}: max_per_day must be 1 or more")
        try:
            if parse_date(lane.get("expires"), "expires") < date.today():
                warnings.append(f"policy: lane {name} expired {lane['expires']}")
        except BosError as exc:
            errors.append(f"policy: lane {name}: {exc}")
        if lane.get("action") in SEND_ACTIONS and not isinstance(lane.get("audience_file"), str):
            errors.append(f"policy: lane {name}: needs audience_file, the approved recipient list")
    return errors, warnings


def check_state(state, policy=None):
    errors, warnings = [], []
    if not isinstance(state, dict):
        return ["state must be an object"], warnings

    def section(key, kind):
        value = state.get(key)
        if value is None and kind is list:
            return []
        if not isinstance(value, kind):
            errors.append(f"{key} must be {'a list' if kind is list else 'an object'}")
            return kind()
        if kind is list and not all(isinstance(v, dict) for v in value):
            errors.append(f"every item in {key} must be an object")
            return [v for v in value if isinstance(v, dict)]
        return value

    def attempt(label, fn, *args, **kw):
        try:
            return fn(*args, **kw)
        except BosError as exc:
            errors.append(f"{label}: {exc}")

    biz = section("business", dict)
    for key in ("name", "offer_summary", "market"):
        if not biz.get(key):
            errors.append(f"business.{key} is missing")
    if biz.get("stage") not in STAGES:
        errors.append(f"business.stage must be one of {', '.join(STAGES)}")
    attempt("business", currency, biz.get("currency"))
    if policy and isinstance(policy, dict) and policy.get("currency") != biz.get("currency"):
        errors.append("business.currency and policy currency differ")
    if "policy" in state:
        errors.append("policy inside the state file is ignored; keep limits only in policy.json")

    targets = section("targets", list)
    if not targets:
        errors.append("targets is empty: set at least one {metric, target, by}")
    for i, t in enumerate(targets):
        value = t.get("target")
        if not t.get("metric") or isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"targets[{i}] needs a metric and a numeric target")
        for key in ("start", "by"):
            attempt(f"targets[{i}]", parse_date, t.get(key), key)

    offer = section("offer", dict)
    packages = offer.get("packages")
    if not isinstance(packages, list):
        errors.append("offer.packages must be a list")
        packages = []
    if not packages:
        (warnings if biz.get("stage") == "idea" else errors).append("offer.packages is empty")
    for i, p in enumerate(packages):
        if not isinstance(p, dict) or not p.get("name"):
            errors.append(f"offer.packages[{i}] needs a name")
            continue
        attempt(f"package {p['name']}", money, p.get("price"), "price", allow_zero=True)
        attempt(f"package {p['name']}", currency, p.get("currency"))
        if not p.get("excludes"):
            warnings.append(f"package {p['name']}: excludes is empty, so scope disputes have no reference")

    for i, p in enumerate(section("projects", list)):
        if not p.get("client") or not p.get("stage"):
            errors.append(f"projects[{i}] needs client and stage")
        if p.get("stage") != "closed":
            attempt(f"projects[{i}]", parse_date, p.get("deadline"), "deadline")
    for i, k in enumerate(section("kpis", list)):
        value = k.get("value")
        if not k.get("metric") or not k.get("source") or isinstance(value, bool) \
                or not (value is None or isinstance(value, (int, float))):
            errors.append(f"kpis[{i}] needs metric, source and a numeric value (null if unknown)")
        attempt(f"kpis[{i}]", parse_date, k.get("date"))
    for i, r in enumerate(section("recurring", list)):
        if not r.get("name") or r.get("type") not in ("income", "expense") or r.get("every") not in CADENCES:
            errors.append(f"recurring[{i}] needs name, type income/expense, every {'/'.join(CADENCES)}")
        attempt(f"recurring[{i}]", money, r.get("amount"))
        attempt(f"recurring[{i}]", currency, r.get("currency"))
        attempt(f"recurring[{i}]", parse_date, r.get("next"), "next")
    for i, w in enumerate(section("watchlist", list)):
        if not w.get("item"):
            errors.append(f"watchlist[{i}] needs an item")
        attempt(f"watchlist[{i}]", parse_date, w.get("date"))
    section("experiments", list)
    section("log", list)

    def scan(obj, path):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if SECRET_KEY.search(k) and v:
                    errors.append(f"secret-like field {path}{k}: keep secrets in a password manager")
                scan(v, f"{path}{k}.")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                scan(v, f"{path}{i}.")
        elif isinstance(obj, str) and SECRET_VALUE.search(obj):
            errors.append(f"text at {path.rstrip('.')} looks like a credential: remove it and rotate it")
    scan(state, "")
    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    ap.add_argument("--strict", action="store_true", help="warnings also fail")
    a = ap.parse_args(argv)
    root = workspace(a.dir)
    policy = read_json(root / "policy.json")
    state = read_json(root / "business-state.json")
    if state is None or policy is None:
        raise BosError("business-state.json and policy.json must both exist")
    errors, warnings = check_state(state, policy)
    more = check_policy(policy)
    errors, warnings = errors + more[0], warnings + more[1]
    try:
        load_dnc(root)
    except BosError as exc:
        errors.append(str(exc))
    for w in warnings:
        print(f"WARN   {w}")
    for e in errors:
        print(f"ERROR  {e}")
    failed = bool(errors) or (a.strict and bool(warnings))
    print(f"{'FAIL' if failed else 'PASS'}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    run(main)
