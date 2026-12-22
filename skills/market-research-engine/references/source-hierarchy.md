# Source hierarchy for market research

Rank sources by how close they are to the fact. A claim is only as strong as the weakest source it rests on.

## Tier 1 — Primary (verify here whenever possible)
- Company pricing, product, and terms pages (the price today, in this region)
- Official documentation, changelogs, release notes
- Regulatory filings, audited financial statements
- App-store listings (price, in-app purchases, rating count, last update)
- Job postings (hiring signal: team growth, tech stack, market entry)
- The business's own site/profile for prospect problems (booking flow, menu, portfolio)
- Government statistics portals (business counts, demographics, trade data)

Watch for: marketing inflation on the same page (user counts, "save 40%"), region/currency differences, prices that require sales contact (= enterprise gate, itself a signal).

## Tier 2 — Reputable data
- Established research firms with published methodology
- Platform-published data (search trend tools, marketplace category reports) — note the tool's own biases
- Trade press with named reporters and dates
- Academic/industry surveys with sample size stated

Watch for: sponsored "research" from vendors selling into the market; sample sizes under ~100 presented as market truth; methodology hidden behind a paywall summary.

## Tier 3 — Aggregators
- Review platforms (counts and recency matter more than average stars)
- Comparison/directory sites (often affiliate-driven; pricing frequently stale)
- Salary/company databases (self-reported, lagging)

Use for breadth and candidate lists. Anything load-bearing gets re-verified at Tier 1.

## Tier 4 — Community signal
- Forums, subreddits, social posts, comment sections, Q&A sites

Use for: pain-point language, objections, workarounds people cobble together, churn reasons. Never for numbers. Ten angry posts prove a pain exists, not how common it is.

## Dating and staleness
- Record published/updated date and access date for every source.
- How long each kind of claim stays usable is set in one place: [cache-and-freshness.md](cache-and-freshness.md). The scripts use the same numbers.
- An annual statistic can be the newest there is and still be a year old: give its reference year.
- Undated pages: treat as old until proven current (check changelog, copyright year, referenced product versions).

## When sources disagree
1. Prefer primary over secondary, newer over older, methodology-shown over asserted.
2. If both are credible, report the range and the likely reason (definition, geography, date, sample).
3. Never average into a single number to hide the disagreement.
4. Log both rows in the claim ledger; the disagreement itself is a finding.

## Red flags for fabricated or gamed data
- Round numbers with no source ("the market is worth $10B")
- A stat quoted identically across many blogs, all tracing to one unsourced origin
- Review counts that jump implausibly, or reviews clustered in one week
- "Search volume" figures with no tool named
- Growth percentages with no base period
