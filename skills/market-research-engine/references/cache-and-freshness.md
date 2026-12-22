# Research cache and freshness

Research is expensive; re-verifying everything every run is waste, and
reusing stale prices is worse. The cache splits the difference: reuse what
is still fresh, re-verify only what expired.

## What gets cached

Store the machine-readable output (see [schema.json](schema.json)) per
research question, plus the claim ledger rows keyed by
`(claim_type, subject, geography)`. A later run on an overlapping question
loads prior claims first, then spends its budget only on gaps and expiries.
Cache location is environment-dependent (repo folder, notes, database) —
record where it lives in the deliverable header; if no persistent store
exists, say the run is cacheless.

## Expiry rules by claim type

`expires = accessed + TTL`. An expired claim is not deleted — it is demoted
to a lead and must be re-verified before it can support a verdict again.

| Claim type | TTL | Why |
|---|---|---|
| price | 30 days | Repricing, promos, plan restructures are frequent |
| product-feature | 90 days | Roadmaps ship; gated features move between tiers |
| policy (platform rules, fees, eligibility) | 90 days | Quiet policy edits change viability |
| competitor-fact (positioning, proof, channels) | 180 days | Slower-moving, but check after funding/launch news |
| demand-signal | 90 days | Trends decay; last quarter's spike is not demand |
| growth-rate | 180 days | New data releases supersede |
| market-size | 180 days | Buyer counts and spend drift; re-derive inputs |
| prospect-fact | 60 days | Businesses close, rebrand, fix the observed problem |
| derived-estimate | min(input expiries) | An estimate dies with its stalest input |

Shorten TTLs in fast markets (AI tooling, crypto, fashion) and lengthen
only with a stated reason. Any claim contradicted by newer evidence expires
immediately, whatever its TTL.

## Reuse protocol

1. Load cached claims matching the question's subjects/geography.
2. Partition: **fresh** (within TTL, confidence intact) vs **stale**
   (expired or contradicted).
3. Re-verify stale claims that are load-bearing for the verdict; stale
   non-load-bearing claims are either dropped or carried with a `stale`
   flag and their original access date — never silently re-dated.
4. New claims merge into the ledger with new ids; superseded claims stay,
   marked superseded, so the history of a price/stat remains auditable.
5. Report cache hit rate in the header ("14 claims: 9 reused fresh,
   5 re-verified") so the reader knows how much of the deliverable is new.

## Cache hygiene

- Never cache personal data from prospect mode beyond the published
  business contact channel and the observed problem (see
  [privacy-compliance.md](privacy-compliance.md)); purge prospect rows
  after 12 months or on request.
- A cached `unknown` is still unknown — absence of evidence does not
  expire into evidence. Re-attempt verification on each run if the
  unknown is load-bearing.
- Version the cache with the schema version; on schema change, migrate or
  invalidate, never guess at field meanings.
