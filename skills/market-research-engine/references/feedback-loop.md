# Feedback loop: outcome tracking and calibration

Confidence tiers are a promise: `verified` claims should almost always
hold, `reported` usually, `estimated` within their stated range. Without
outcome tracking, those words drift into decoration. This loop closes it.

## At delivery

Record in the deliverable (and `outcome_tracking` in the JSON output):
the decision taken, its date, and the falsifiable predictions the verdict
implies — e.g. "rival holds $20 through Q2", "demand signal sustains
outside peak season", "SOM input: 40k buyers ±20%". A verdict with no
checkable prediction cannot be calibrated; rewrite it until it has one.
Set a review date matched to the claim TTLs (30–180 days).

## At review date

1. Re-open the load-bearing sources. Which claims held, which failed,
   which expired before they could be tested?
2. Compare predicted vs actual for every scored opportunity and sizing
   input. Note direction of error, not just size — systematic optimism
   is the common failure.
3. Write the calibration note: what the tiers actually delivered
   (e.g. "verified 12/12 held; reported 5/8; estimates ran ~30% high").

## Calibration adjustments

- If `reported` claims fail often in a category, demote that source type
  in the hierarchy for future runs and say so in the changelog of the
  research cache.
- If estimates skew optimistic, widen default ranges and require the
  sensitivity case in the verdict, not just the appendix.
- If a demand-signal type repeatedly mispredicts (e.g. attention spikes
  that never converted), lower its rank in the signal hierarchy for that
  market.
- Feed failures into the eval set: a real-world miss becomes a new eval
  prompt so the next skill version is tested against it.

## Template

```markdown
## Outcome review — <question> (decision <date>, reviewed <date>)
- Decision taken: <what was actually done>
- Predicted: <falsifiable predictions from the verdict>
- Actual: <what happened, with sources>
- Claims held: <ids> · Claims failed: <ids + why>
- Calibration note: <tier performance, bias direction, adjustment made>
```
