#!/usr/bin/env python3
"""Decide whether a test or an ad result means anything. Stdlib only.

  plan --baseline 3 --lift 20 [--daily-visitors 200]     visitors needed before you look
  read --a 30/1000 --b 45/1000 --planned 1400            result of a finished A/B test
  ads  --spend 120 --conversions 1 --target-cpa 40       is this ad worse than target, or unlucky?

Percentages are plain numbers: --baseline 3 means 3%, --lift 20 means 3% -> 3.6%.
"""
import argparse
import math
import sys
from statistics import NormalDist

Z = NormalDist()


def sample_size(base, lift, alpha=0.05, power=0.8):
    """Visitors per version, two-sided two-proportion test."""
    p1, p2 = base, base * (1 + lift)
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    mid = (p1 + p2) / 2
    top = za * math.sqrt(2 * mid * (1 - mid)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil((top / (p2 - p1)) ** 2)


def compare(xa, na, xb, nb):
    """Return (difference, low, high, p_value) for B minus A."""
    pa, pb, pool = xa / na, xb / nb, (xa + xb) / (na + nb)
    se0 = math.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    p = 2 * (1 - Z.cdf(abs(pb - pa) / se0)) if se0 else 1.0
    se = math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    return pb - pa, pb - pa - 1.96 * se, pb - pa + 1.96 * se, p


def chance_of_this_few(conversions, expected):
    """P(X <= conversions) when an ad really performs at target (Poisson)."""
    term = total = math.exp(-expected)
    for k in range(1, conversions + 1):
        term *= expected / k
        total += term
    return min(1.0, total)


def fraction(text):
    try:
        x, n = (int(v) for v in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError("use conversions/visitors, such as 30/1000")
    if not 0 <= x <= n or n < 1:
        raise argparse.ArgumentTypeError("conversions must be between 0 and visitors")
    return x, n


def positive(text):
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return value


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--baseline", type=positive, required=True)
    p.add_argument("--lift", type=positive, required=True)
    p.add_argument("--daily-visitors", type=positive)
    p = sub.add_parser("read")
    p.add_argument("--a", type=fraction, required=True)
    p.add_argument("--b", type=fraction, required=True)
    p.add_argument("--planned", type=int, required=True, help="visitors per version decided before the test")
    p = sub.add_parser("ads")
    p.add_argument("--spend", type=positive, required=True)
    p.add_argument("--conversions", type=int, required=True)
    p.add_argument("--target-cpa", type=positive, required=True)
    a = ap.parse_args(argv)

    if a.cmd == "plan":
        base, lift = a.baseline / 100, a.lift / 100
        if base * (1 + lift) >= 1:
            ap.error("that lift would pass 100% conversion")
        n = sample_size(base, lift)
        print(f"{n:,} visitors per version, {2 * n:,} in total (5% false alarms, 80% chance of seeing a real {a.lift:g}% lift)")
        if a.daily_visitors:
            days = math.ceil(2 * n / a.daily_visitors)
            print(f"About {days} days at {a.daily_visitors:g} visitors a day; run whole weeks: {math.ceil(days / 7) * 7} days")
            if days > 56:
                print("TOO SLOW TO TEST. Make the change you believe in and watch the trend, or test something bolder.")
        return 0
    if a.cmd == "read":
        (xa, na), (xb, nb) = a.a, a.b
        print(f"A {xa / na:.2%}   B {xb / nb:.2%}")
        skew = abs(na - nb) / math.sqrt(na + nb)  # z-score against a 50/50 split
        if skew > 3.29:
            print("INVALID: the split is too uneven for a 50/50 test. Fix the assignment or tracking first.")
            return 1
        if min(na, nb) < a.planned:
            print(f"TOO EARLY: {min(na, nb):,} of {a.planned:,} planned visitors. Stopping now inflates false wins.")
            return 2
        if min(xa + xb, na + nb - xa - xb) < 10:
            print("TOO FEW EVENTS for this method. Keep collecting.")
            return 2
        diff, low, high, p = compare(xa, na, xb, nb)
        print(f"B minus A: {diff * 100:+.2f} points, 95% range {low * 100:+.2f} to {high * 100:+.2f}, p = {p:.3f}")
        print(("B WINS" if diff > 0 else "A WINS") if p < 0.05 else
              "NO CLEAR DIFFERENCE. Keep the simpler version; this does not prove they are equal.")
        return 0
    if a.conversions < 0:
        ap.error("--conversions cannot be negative")
    expected = a.spend / a.target_cpa
    luck = chance_of_this_few(a.conversions, expected)
    cpa = f"{a.spend / a.conversions:,.2f}" if a.conversions else "none yet"
    print(f"Cost per conversion {cpa}; at target you would expect {expected:.1f}, you have {a.conversions}")
    print(f"An ad that really hits target would do this badly {luck:.0%} of the time")
    if luck < 0.05:
        print("STOP: too unlikely to be bad luck")
    elif a.conversions and a.spend / a.conversions <= a.target_cpa:
        print("AT OR BELOW TARGET" + ("" if a.conversions >= 10 else ", but under 10 conversions is thin evidence for scaling"))
    else:
        print("NOT PROVEN YET: keep to the approved cap"
              + ("" if a.conversions else f"; with no conversions, stop at {3 * a.target_cpa:,.2f} spent"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
