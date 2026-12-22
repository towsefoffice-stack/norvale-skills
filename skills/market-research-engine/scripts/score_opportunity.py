#!/usr/bin/env python3
"""Score a product/topic opportunity with the Market Research Engine rubric.

Input JSON (file argument or '-' for stdin):
  {"name": "...", "scores": {"demand": 4, "competition": 3,
   "margin": 4, "speed": 5}, "evidence": {"demand": "claim ids..."},
   "fatal_fact": "optional string; overrides any score"}

Scores are integers 1-5. Competition is scored so 5 = weak/fragmented
competition (favourable), 1 = entrenched leader.
A score above 2 without evidence is counted as 2.
Gates: total >= 14 and no criterion at 1 -> TEST (cheapest test next);
10-13 -> VALIDATE demand before building; < 10 -> PARK.
A fatal_fact forces PARK regardless of score.

Exit code: 0 = scored, 2 = invalid input.
"""
import argparse
import json
import sys

CRITERIA = ("demand", "competition", "margin", "speed")
LABELS = {
    "demand": "Demand (buyers already paying?)",
    "competition": "Competition (5 = weak/fragmented)",
    "margin": "Margin (price headroom, delivery cost)",
    "speed": "Speed (shippable in weeks?)",
}


def load(path):
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    return json.loads(raw)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Apply the opportunity rubric gates to 1-5 scores from JSON input.")
    ap.add_argument("input", nargs="?", default="-",
                    help="path to scores JSON ('-' or omitted for stdin)")
    ap.add_argument("--json", action="store_true",
                    help="emit machine-readable JSON instead of text")
    args = ap.parse_args(argv)

    try:
        doc = load(args.input)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read/parse input: {exc}", file=sys.stderr)
        return 2
    if not isinstance(doc, dict):
        print("ERROR: input must be a JSON object", file=sys.stderr)
        return 2
    scores = doc.get("scores", doc)  # allow flat {demand: 4, ...}
    errors = []
    for crit in CRITERIA:
        val = scores.get(crit) if isinstance(scores, dict) else None
        if val is None:
            errors.append(f"missing score '{crit}'")
        elif not isinstance(val, int) or isinstance(val, bool) or not 1 <= val <= 5:
            errors.append(f"score '{crit}' must be an integer 1-5, got {val!r}")
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 2

    evidence = doc.get("evidence") or {}
    unevidenced = [c for c in CRITERIA if scores[c] > 2 and not evidence.get(c)]
    scores = {c: 2 if c in unevidenced else scores[c] for c in CRITERIA}
    total = sum(scores.values())
    ones = [c for c in CRITERIA if scores[c] == 1]
    fatal = doc.get("fatal_fact")
    if fatal:
        verdict, gate = "PARK", f"fatal fact overrides score: {fatal}"
    elif total >= 14 and not ones:
        verdict, gate = "TEST", "total >= 14 and no criterion at 1: proceed to cheapest test"
    elif total >= 14:
        verdict, gate = "VALIDATE", f"total >= 14 but {', '.join(ones)} at 1: fix/validate the weak criterion first"
    elif total >= 10:
        verdict, gate = "VALIDATE", "total 10-13: test demand before building"
    else:
        verdict, gate = "PARK", "total < 10: park it and record why"

    if args.json:
        print(json.dumps({
            "name": doc.get("name"), "scores": {c: scores[c] for c in CRITERIA},
            "total": total, "max": 20, "verdict": verdict, "gate": gate,
            "criteria_at_1": ones, "fatal_fact": fatal,
            "capped_for_no_evidence": unevidenced,
        }, indent=2))
        return 0
    print(f"Opportunity: {doc.get('name', '(unnamed)')}")
    for crit in CRITERIA:
        bar = "#" * scores[crit] + "." * (5 - scores[crit])
        ev = f"  evidence: {evidence[crit]}" if evidence.get(crit) else ""
        print(f"  {LABELS[crit]:42s} {scores[crit]}/5 [{bar}]{ev}")
    print(f"  {'TOTAL':42s} {total}/20")
    print(f"Verdict: {verdict} — {gate}")
    if unevidenced:
        print(f"CAPPED AT 2 for lack of evidence: {', '.join(unevidenced)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
