# Templates

Copy, fill, delete rows you cannot evidence. An empty cell with `unknown` beats a filled cell with a guess.

## Claim ledger

| # | Claim | Value | Source URL | Publisher | Accessed | Confidence |
|---|---|---|---|---|---|---|
| 1 | Rival A Pro plan price | $20/mo monthly-billed | https://example.com/pricing | Rival A | 2026-12-22 | verified |
| 2 | Category growth rate | 12%/yr | https://example.org/report | Example Research | 2026-12-22 | reported |
| 3 | Buyers in segment | 40k–60k | math below | — | 2026-12-22 | estimated |

In the JSON ledger, add to row 1 `"evidence_quote": "Pro $20 per month, billed monthly"`, copied from the page.

Confidence: `verified` = opened primary source · `reported` = reputable secondary, attributed · `estimated` = own math from stated inputs.

## Competitor teardown (one block per competitor)

```markdown
### <Competitor> — <their positioning line, quoted>
- Target customer: <who their site speaks to>
- Offer: <packages/tiers, what's gated where>
- Pricing (accessed <date>): <tiers, billing, limits> [ledger #]
- Proof: <customers/reviews with counts + dates, or "none visible">
- Distribution: <SEO/ads/marketplace/partnerships visible>
- Strengths: <evidence-based>
- Weaknesses: <evidence-based — complaints, missing features, stale pages>
- Gap they leave: <unserved need>
```

Close with: positioning map (pick two buyer-relevant axes, place each rival) and gaps ranked by buyer pain × unserved-ness.

## Pricing table

| Rival | Free/trial | Entry | Mid (likely bought) | Top | Billing notes | Accessed |
|---|---|---|---|---|---|---|
| A | 14-day trial | $12/mo | $29/mo | $79/mo | Annual = 2 months free; per seat | 2026-12-22 |

Add below the table: total-cost notes (overages, setup, seat minimums), what the mid tier gates, and your recommended position (undercut/match/premium) with reasoning.

## Bottom-up market sizing

```markdown
Buyers: <count range> — source/assumption [ledger #]
Annual spend each: <range> — from rival pricing [ledger #]
TAM = buyers × spend = <range> (math shown)
SAM = TAM × <servable share: geography/segment filter, justified> = <range>
SOM (12–24 mo) = SAM × <winnable share, justified by channel capacity> = <range>
Sensitivity: the input that moves the result most is <X>; if X is at its low end, SOM = <...>.
```

## Opportunity scorecard

| Criterion | Score 1–5 | Evidence |
|---|---|---|
| Demand | | |
| Competition | | |
| Margin | | |
| Speed | | |
| **Total** | **/20** | Gate: ≥14 and no 1s → cheapest test; 10–13 → demand test first; <10 → park |

## Prospect row

| Business | Segment/city | Published contact channel | Observed problem (dated) | Fit 1–5 | Hook |
|---|---|---|---|---|---|

Rules: contact channel must be one the business publishes itself; problem must be observed, not assumed; anyone who declined or bounced goes on the do-not-contact list permanently.

## Executive verdict

```markdown
## Verdict
<One recommended action, one sentence.>
Because: (1) <evidence, ledger #> (2) <evidence> (3) <evidence>.
Biggest unknown: <the thing that could flip this>.
Cheapest test: <smallest experiment that reduces that unknown, with cost/time>.
```
