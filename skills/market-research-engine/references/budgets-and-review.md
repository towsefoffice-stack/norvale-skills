# Budget modes and adversarial review

## Cost/token budget modes

Research depth follows decision value. Declare the mode in the header;
the user can override, but never silently exceed the budget — report
what was cut instead.

| Mode | Use when | Sources opened | Contradiction searches | Typical time |
|---|---|---|---|---|
| `quick` | Small/reversible decision, sanity check | 3–6, primary only | 1 | minutes |
| `standard` | Default; real money or weeks at stake | 8–15 | 2–3 | under an hour |
| `deep` | Irreversible, large spend, or public claims | 20+, incl. filings/data | 4+, incl. expert/community | hours, checkpointed |

Budget rules:
- Spend on primary sources first; aggregators only for breadth.
- Cache hits are free — check the cache before searching
  (see [cache-and-freshness.md](cache-and-freshness.md)).
- In `quick` mode, narrow the question rather than thinning evidence:
  answer one sub-question well and list the rest as unknowns.
- Token discipline: extract the needed figure/quote from a page, do not
  paste whole pages into context or the deliverable.
- If the budget runs out before the verdict is supported, the verdict is
  "insufficient evidence" plus the cheapest next step — never a guess
  dressed as a conclusion.

## Adversarial self-review pass

Before delivery, the verdict must survive an attack. The checker is a
separate role from the author — an independent agent if delegation is
available, otherwise a second model, otherwise the same model in a fresh
context instructed only to refute. Self-review in the same context that
wrote the draft is the weakest form; label it `self` in the output.

The checker receives the deliverable and ledger, and must try to:
1. Find a claim whose source does not say what the ledger says it says
   (spot-open at least the three verdict-bearing sources).
2. Find a cheaper explanation for the demand signal (seasonality, a
   vendor's marketing push, one viral post).
3. Attack the math: which single input, moved to its plausible worst
   case, flips the verdict? Is that case actually plausible?
4. Name the strongest competitor/alternative the research ignored.
5. Check dates: any price/stat past its TTL still load-bearing?

Outcome, recorded in the deliverable (and in `verdict.adversarial_review`
of the JSON output): strongest objection, whether the verdict survived,
and what changed. If the objection stands and cannot be answered with
evidence, the verdict is revised or downgraded to provisional — the
review is a gate, not a garnish. `deep` mode always runs it; `standard`
runs it when money or reputation rides on the answer; `quick` may skip
it only if the skip is declared.
