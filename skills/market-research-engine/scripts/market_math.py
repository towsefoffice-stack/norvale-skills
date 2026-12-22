#!/usr/bin/env python3
"""Bottom-up TAM/SAM/SOM calculator (stdlib only).

Input JSON (file argument or '-' for stdin):
  {"currency": "USD",
   "tam": {"buyers": [8000, 12000], "annual_spend_each": [240, 360]},
   "sam": {"share_of_tam": [0.25, 0.4]},
   "som": {"share_of_sam": [0.02, 0.05]}}

- tam is REQUIRED and must be bottom-up: plausible buyers x realistic
  annual spend each. Ranges are [low, high]; a single number is a point.
- sam: either share_of_tam [low, high] (fractions 0-1) or its own
  buyers/annual_spend_each. som: share_of_sam or buyers/spend.
- Top-down input (a total market size with a capture percentage, e.g.
  {"total_market_size": 5e10, "capture_percent": 1}) is REFUSED:
  "1% of a $50B market" is arithmetic cosplay, not sizing.

Output: low/base/high per tier (base = midpoint inputs) plus a
sensitivity note naming the input that swings the result most.
Exit code: 0 = computed, 2 = invalid/refused input.
"""
import argparse
import json
import sys

TOP_DOWN_KEYS = {"total_market_size", "market_size", "tam_total",
                 "capture_percent", "capture_rate", "percent_of_market",
                 "share_of_market"}


def as_range(value, name, errors, fraction=False):
    """Normalize number|[low,high] to (low, high) or record an error."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        lo = hi = float(value)
    elif (isinstance(value, list) and len(value) == 2
          and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
        lo, hi = float(value[0]), float(value[1])
    else:
        errors.append(f"{name} must be a number or [low, high], got {value!r}")
        return None
    if lo < 0 or hi < lo:
        errors.append(f"{name} range must satisfy 0 <= low <= high, got [{lo}, {hi}]")
        return None
    if fraction and hi > 1:
        errors.append(f"{name} is a fraction and must be <= 1, got {hi} "
                      f"(use 0.01 for 1%, not 1)")
        return None
    return (lo, hi)


def tier_from_inputs(spec, name, errors):
    buyers = as_range(spec.get("buyers"), f"{name}.buyers", errors)
    spend = as_range(spec.get("annual_spend_each"),
                     f"{name}.annual_spend_each", errors)
    if buyers is None or spend is None:
        return None
    return {
        "low": buyers[0] * spend[0],
        "base": ((buyers[0] + buyers[1]) / 2) * ((spend[0] + spend[1]) / 2),
        "high": buyers[1] * spend[1],
        "_inputs": {"buyers": buyers, "annual_spend_each": spend},
    }


def tier_from_share(parent, share, name, errors):
    rng = as_range(share, name, errors, fraction=True)
    if rng is None:
        return None
    return {
        "low": parent["low"] * rng[0],
        "base": parent["base"] * ((rng[0] + rng[1]) / 2),
        "high": parent["high"] * rng[1],
        "_inputs": {"share": rng},
    }


def fmt(amount, currency):
    if amount >= 1e9:
        return f"{currency} {amount / 1e9:,.2f}B"
    if amount >= 1e6:
        return f"{currency} {amount / 1e6:,.2f}M"
    if amount >= 1e3:
        return f"{currency} {amount / 1e3:,.1f}K"
    return f"{currency} {amount:,.0f}"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Bottom-up TAM/SAM/SOM from buyers x annual spend ranges. "
                    "Top-down-only input is refused.")
    ap.add_argument("input", nargs="?", default="-",
                    help="path to sizing JSON ('-' or omitted for stdin)")
    ap.add_argument("--json", action="store_true",
                    help="emit machine-readable JSON instead of text")
    args = ap.parse_args(argv)

    try:
        raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
        doc = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read/parse input: {exc}", file=sys.stderr)
        return 2
    if not isinstance(doc, dict):
        print("ERROR: input must be a JSON object", file=sys.stderr)
        return 2

    errors = []
    tam_spec = doc.get("tam")
    top_down = sorted(TOP_DOWN_KEYS & set(doc)) + \
        sorted(TOP_DOWN_KEYS & set(tam_spec or {}))
    if not isinstance(tam_spec, dict) or "buyers" not in tam_spec \
            or "annual_spend_each" not in tam_spec:
        print("REFUSED: TAM must be bottom-up — tam.buyers (plausible buyer "
              "count) x tam.annual_spend_each (realistic annual spend).",
              file=sys.stderr)
        if top_down:
            print(f"Top-down keys found ({', '.join(top_down)}): taking a "
                  f"percentage of a headline market size proves nothing — "
                  f"anyone can claim 1% of anything. Count buyers you can "
                  f"name, price what they already pay, multiply ranges.",
                  file=sys.stderr)
        return 2

    currency = doc.get("currency", "USD")
    tam = tier_from_inputs(tam_spec, "tam", errors)
    sam = som = None
    if tam and isinstance(doc.get("sam"), dict):
        spec = doc["sam"]
        sam = (tier_from_share(tam, spec["share_of_tam"], "sam.share_of_tam", errors)
               if "share_of_tam" in spec else tier_from_inputs(spec, "sam", errors))
    if sam and isinstance(doc.get("som"), dict):
        spec = doc["som"]
        som = (tier_from_share(sam, spec["share_of_sam"], "som.share_of_sam", errors)
               if "share_of_sam" in spec else tier_from_inputs(spec, "som", errors))
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 2
    for name, tier, parent in (("SAM", sam, tam), ("SOM", som, sam)):
        if tier and tier["high"] > parent["high"]:
            print(f"ERROR: {name} high exceeds its parent tier — check shares/inputs",
                  file=sys.stderr)
            return 2

    tiers = [("TAM", tam), ("SAM", sam), ("SOM", som)]
    # Sensitivity: which input, anywhere in the chain, is widest low to high?
    buyers, spend = tam["_inputs"]["buyers"], tam["_inputs"]["annual_spend_each"]
    inputs = {"TAM buyers": buyers, "TAM annual spend each": spend}
    for name, tier in (("SAM", sam), ("SOM", som)):
        for key, rng in (tier["_inputs"] if tier else {}).items():
            inputs[f"{name} {key.replace('_', ' ')}"] = rng
    swings = {k: (r[1] / r[0] if r[0] else float("inf") if r[1] else 1.0) for k, r in inputs.items()}
    top = max(swings.values())
    widest = [k for k, v in swings.items() if v == top]
    if top == 1:
        sensitivity = "every input is a single number; give ranges to see what matters."
    else:
        size = "from zero" if top == float("inf") else f"x{top:.1f} low to high"
        sensitivity = f"{' and '.join(widest)} ({size}); narrow that first."
    if args.json:
        print(json.dumps({
            "currency": currency,
            **{name.lower(): ({k: round(v, 2) for k, v in t.items()
                               if not k.startswith("_")} if t else None)
               for name, t in tiers},
            "sensitivity": sensitivity,
        }, indent=2))
        return 0
    print(f"Bottom-up market sizing ({currency}/year)")
    print(f"  TAM inputs: buyers {buyers[0]:,.0f}-{buyers[1]:,.0f} x "
          f"spend {fmt(spend[0], currency)}-{fmt(spend[1], currency)}/yr")
    for name, tier in tiers:
        if tier:
            print(f"  {name}: low {fmt(tier['low'], currency)} | "
                  f"base {fmt(tier['base'], currency)} | "
                  f"high {fmt(tier['high'], currency)}")
    print(f"Sensitivity: {sensitivity}")
    print("Report the range, not the base — inputs are estimates until sourced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
