# Tool routing: model- and tool-agnostic operation

This skill describes *capabilities*, never product names. Any agent — any
model, any harness — can run it if it can perform the verbs below. Map the
verbs to whatever tools exist in the current environment; never hard-code a
vendor, a search engine, or an MCP server name into a research plan.

## Capability verbs

| Verb | Meaning | Typical implementations |
|---|---|---|
| `search` | Find candidate sources for a query | Web search tool, search MCP, browser search |
| `open` | Fetch and read a full page/document | Browser, fetch tool, reader MCP |
| `extract` | Pull structured data (tables, prices) from a page | Browser DOM, scraping MCP, PDF parser |
| `compute` | Run arithmetic / scripts | Code execution, calculator, spreadsheet |
| `store` | Persist ledger/cache between sessions | Files, database, notes MCP |
| `delegate` | Spawn an independent checker agent | Subagents, second model, human reviewer |

## Capability detection (run once, at framing)

Before searching, inventory what is actually available *in this session* —
do not assume from the model's training or from a previous session:

1. Can I `search` the live web? Can I `open` arbitrary URLs, or only
   search-result snippets?
2. Can I `compute` (run code) or must math be done inline?
3. Can I `store` files that persist, enabling the research cache?
4. Can I `delegate` to an independent agent for adversarial review?
5. Any rate limits, paywalls, or region blocks already visible?

Record the answers in the deliverable header as the operating tier.

## Degradation tiers

| Tier | Available | What changes |
|---|---|---|
| **T1 Full web** | search + open (+ ideally compute/store) | Normal pipeline. Claims can reach `verified`. |
| **T2 Search-only** | search, no page open | Snippets are leads, not evidence. Nothing reaches `verified`; cap confidence at `reported`, mark every load-bearing claim `needs-primary-check`, and say so in the verdict. Prefer sources whose snippet contains the exact figure *and* a date. |
| **T3 Offline** | no live tools | Knowledge-only mode. Every time-sensitive claim (price, ranking, policy, market size) is `UNKNOWN — not verifiable offline`, with the exact check that would verify it. Evergreen reasoning (frameworks, math, teardown structure) may proceed, labeled as such. Never present remembered prices/stats as current. |

Rules that survive every tier: never invent, date everything, show the math,
one verdict. Degradation lowers confidence labels — it never lowers honesty.

## Tool failure mid-run

- A source that blocks, paywalls, or times out is logged in the ledger as
  `inaccessible` with the date; find the same fact at another primary source
  or downgrade the claim. Do not silently substitute a blog summary.
- If search itself fails partway, finish with what is already ledgered,
  state the coverage gap, and mark affected conclusions provisional.
- Rate-limited: narrow queries, reuse cache (see cache-and-freshness.md),
  and spend remaining calls on primary sources only.

## Future-proofing note

New tool types (agent browsers, data APIs, commerce MCPs) slot into the verb
table without changing the pipeline. When a new capability appears, ask only:
which verb does it implement, and does its output count as `open` (evidence)
or `search` (lead)? Aggregated/AI-summarized outputs are always leads until
the underlying primary page is opened.
