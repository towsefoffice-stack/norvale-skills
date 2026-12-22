#!/usr/bin/env python3
"""Unit economics for one offer: margin, price floor, break-even, discounts, payback.

  pricing.py --price 499 --variable 40 --hours 6 --hourly-cost 15 --fee-percent 2.9 --fee-fixed 0.30 \\
             --fixed-monthly 600 --target-margin 60 [--cac 90] [--monthly-churn 5]

--hourly-cost is what an hour really costs you, including your own time.
Leave --hours out and the margin is flattering but wrong for service work.
"""
import argparse
import math
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from common import BosError, fmt, money, run


def percent(value, name, top=100):
    try:
        number = Decimal(str(value))
    except ArithmeticError:
        raise BosError(f"{name} must be a number")
    if not number.is_finite() or not 0 <= number < top:
        raise BosError(f"{name} must be from 0 to under {top}")
    return number / 100


def analyse(price, variable, labour, fee_rate, fee_fixed, target, fixed):
    """All Decimals; rates as fractions."""
    cost = variable + labour
    contribution = price * (1 - fee_rate) - fee_fixed - cost
    out = {"contribution": contribution, "margin": contribution / price}
    room = 1 - fee_rate - target
    out["floor"] = ((cost + fee_fixed) / room).quantize(Decimal("0.01"), ROUND_CEILING) if room > 0 else None
    out["walk_away"] = ((cost + fee_fixed) / (1 - fee_rate)).quantize(Decimal("0.01"), ROUND_CEILING)
    out["breakeven"] = math.ceil(fixed / contribution) if contribution > 0 else None
    out["max_discount"] = (max(Decimal(0), (1 - out["floor"] / price) * 100).quantize(Decimal("0.1"), ROUND_FLOOR)
                           if out["floor"] else Decimal(0))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--price", required=True)
    ap.add_argument("--currency", default="")
    ap.add_argument("--variable", default="0", help="direct cost per sale")
    ap.add_argument("--hours", default="0")
    ap.add_argument("--hourly-cost", default="0")
    ap.add_argument("--fee-percent", default="0")
    ap.add_argument("--fee-fixed", default="0")
    ap.add_argument("--fixed-monthly", default="0")
    ap.add_argument("--target-margin", default="50", help="percent (default 50)")
    ap.add_argument("--cac", help="cost to win one customer")
    ap.add_argument("--monthly-churn", help="percent; for subscriptions priced per month")
    a = ap.parse_args(argv)
    price = money(a.price, "price")
    variable, fee_fixed, fixed, hourly = (money(v, n, allow_zero=True) for v, n in (
        (a.variable, "variable"), (a.fee_fixed, "fee-fixed"), (a.fixed_monthly, "fixed-monthly"), (a.hourly_cost, "hourly-cost")))
    hours = money(a.hours, "hours", allow_zero=True)
    if hours and not hourly:
        raise BosError("--hours needs --hourly-cost")
    fee, target = percent(a.fee_percent, "fee-percent"), percent(a.target_margin, "target-margin")
    r = analyse(price, variable, hours * hourly, fee, fee_fixed, target, fixed)
    c = a.currency
    print(f"Kept per sale     {fmt(r['contribution'], c)}  ({r['margin']:.1%} of price)")
    print(f"Price floor       {fmt(r['floor'], c) if r['floor'] else 'impossible with these fees'}  (keeps {target:.0%})")
    print(f"Walk-away price   {fmt(r['walk_away'], c)}  (zero left per sale)")
    print(f"Largest discount  {r['max_discount']}%  (still keeps {target:.0%})")
    if fixed:
        print(f"Break-even        {str(r['breakeven']) + ' sales a month' if r['breakeven'] else 'never: each sale loses money'}")
    for cut in (10, 20):
        after = analyse(price * (100 - cut) / 100, variable, hours * hourly, fee, fee_fixed, target, fixed)["contribution"]
        if r["contribution"] > 0:
            need = f"{r['contribution'] / after - 1:.0%} more sales for the same money" if after > 0 else "loses money on every sale"
            print(f"At {cut}% off        {need}")
    if a.cac:
        cac = money(a.cac, "cac")
        print(f"After winning cost {fmt(r['contribution'] - cac, c)} on the first sale")
        if a.monthly_churn:
            churn = percent(a.monthly_churn, "monthly-churn")
            if not churn:
                raise BosError("churn of 0 would mean customers never leave; use a measured figure")
            print(f"Lifetime value    {fmt(r['contribution'] / churn, c)} over ~{1 / churn:.0f} months, "
                  f"{r['contribution'] / churn / cac:.1f}x winning cost; payback "
                  + (f"{math.ceil(cac / r['contribution'])} months" if r["contribution"] > 0 else "never"))
    if target > r["margin"]:
        print(f"WARNING: this price misses the {target:.0%} margin target")
    return 0


if __name__ == "__main__":
    run(main)
