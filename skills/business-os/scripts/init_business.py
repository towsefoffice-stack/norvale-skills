#!/usr/bin/env python3
"""Create a business folder with safe defaults: nothing is pre-authorized.

  python3 init_business.py --dir business --name "My Studio" --currency USD
"""
import argparse
from pathlib import Path

from common import BosError, add_dir_arg, currency, run, write_json


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dir_arg(ap)
    ap.add_argument("--name", required=True)
    ap.add_argument("--currency", default="USD")
    a = ap.parse_args(argv)
    root, code = Path(a.dir), currency(a.currency)
    if (root / "business-state.json").exists() or (root / "policy.json").exists():
        raise BosError(f"{root} already holds a business; refusing to overwrite it")
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "business-state.json", {
        "schema_version": "2.0",
        "business": {"name": a.name, "offer_summary": None, "market": None, "stage": "idea",
                     "timezone": None, "currency": code, "weekly_owner_hours": None},
        "targets": [], "offer": {"packages": []}, "projects": [], "kpis": [],
        "recurring": [], "watchlist": [], "experiments": [], "log": []})
    write_json(root / "policy.json", {
        "currency": code,
        "spend_auto_limit": 0, "spend_auto_cap_30d": 0,
        "refund_auto_limit": 0, "refund_auto_cap_30d": 0,
        "max_discount_percent": 0,
        "followup_max": 2, "followup_min_days": 3,
        "lanes": [], "never_actions": [], "ask_actions": [], "stops": [],
        "hook_allow_tools": []})
    write_json(root / "do_not_contact.json", [])
    ignore = root / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Customer and money data: ignored so it cannot reach a public repo.\n"
                          "# Delete this file only if the repo is private.\n*\n", encoding="utf-8")
    print(f"Created {root}. Policy: spend, publish and contact all need approval.\n"
          "Next: fill the null fields and targets in business-state.json, then run validate_state.py")
    return 0


if __name__ == "__main__":
    run(main)
