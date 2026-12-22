---
name: marketing-os
description: "Marketing decisions with the statistics done properly: positioning, landing page and pricing page copy, conversion fixes, A/B test planning and reading, ad stop rules, launch plans. Use when traffic does not convert, for a landing page, campaign, product launch or growth audit, when planning or judging a test, or when deciding whether to stop or scale an ad."
metadata:
  version: 2.0.0
---

# Marketing OS

Two things go wrong most often: polishing copy for an offer nobody wants, and believing a result that is only noise. Work in this order and stop at the first step that fails.

## 1. Is the offer clear?

Fill this from evidence (customer words, sales calls, reviews of rivals), not from imagination:

> For **who, in what situation**, who are stuck with **problem and what it costs them**, this gives **result**, unlike **what they do today**, because **proof**.

Swap in a competitor's name. If the sentence still reads true, you have no position yet; fix that before writing a word of copy. No proof yet means a smaller claim, not an invented one.

## 2. Is the page losing people for a dull reason?

Check these before any clever idea, on a phone:

- The headline repeats the promise of the ad or search that brought them
- Price, or how price works, can be found
- The form asks only for what you use
- One main action, visible without hunting, and it works end to end: buy or submit once yourself
- The page loads quickly on mobile data

## 3. Copy

Result and specifics in the headline, then what it is, proof, how it works, price, answers to the real objections, one action. Order objections by how often customers raise them.

| Weak | Stronger |
|---|---|
| Invoicing software for modern teams | Send the invoice before you leave the client's office |
| Trusted by thousands | The 3 named customers who agreed to be quoted |
| Get started | Send my first invoice free |

Numbers, logos and quotes are real and permitted, or they are left out.

## 4. Test or just decide?

```bash
python3 scripts/experiment.py plan --baseline 3 --lift 20 --daily-visitors 200
```

Most small sites cannot run A/B tests: at a 3% conversion rate, seeing a 20% improvement takes about 14,000 visitors per version. When the script says TOO SLOW TO TEST, make the best change, note the date, and watch several weeks of trend. Do not run a test you cannot finish.

When you can test: one change, one number, visitors per version fixed in advance, whole weeks, no early stopping.

```bash
python3 scripts/experiment.py read --a 310/14000 --b 402/14010 --planned 13914
```

It refuses unfinished tests and broken splits. Report its range, not only the winner: "somewhere between +0.3 and +1.0 points".

## 5. Ads

Ads multiply an offer that already sells; they do not repair one. Set target cost per customer from the margin (business-os `pricing.py`), not from a benchmark.

```bash
python3 scripts/experiment.py ads --spend 80 --conversions 0 --target-cpa 40
```

Twice the target cost with no sale still happens to 14% of good ads. Three times is the stop line. Scale in steps, and only after 10 or more conversions at or under target. Every spend needs the owner's yes.

## 6. Launch

| When | Done means |
|---|---|
| 2 weeks before | Offer tested on real buyers, page live, payment tested, proof collected |
| 1 week before | Emails written, list told what is coming, partners have their material |
| Launch day | One offer, one page, someone answering questions all day |
| 2 days after | Top three objections answered on the page |
| 1 week after | Visits, sales, revenue, refunds against the plan: repeat, change or drop |

A deadline is only mentioned if it is real.

## Report

What was changed, the number before and after with dates and sample sizes, how sure we are, the one next action. Views and likes are not results. When a source is unknown, ask new customers how they found you and count the answers.
