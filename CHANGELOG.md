# Changelog

## 2.0.0 (2026-12-22)

One version now covers the whole repository. The two changelogs that lived inside skills are replaced by this file.

### Fixed: safety

- **Approval gate could be passed with the wrong permission.** A lane for blog posts also allowed outreach and email. Lanes now cover one action, with a daily count, an end date, and a recipient list for messages.
- **Negative and zero amounts were approved** (`--amount -500` gave AUTO). Now ASK, along with NaN, infinity and fractions of a cent.
- **Limits could be split.** Three spends of 50 passed a limit of 50. There is now a 30-day cap, counted from a log.
- **Missing policy file:** a mistyped path still gave AUTO for some requests. Now ASK.
- **`Spam` was only ASK**, because of the capital letter. Names are normalised.
- **Do-not-contact was a list nobody checked.** The gate and the pipeline now both refuse, including whole domains and phone numbers written with or without the country code.
- **The context packer copied secrets from `.env`.** Secret files are skipped and secret-looking values masked.
- **Research server could be pointed at private addresses** through IPv6-wrapped forms and the 100.64.0.0/10 range. Blocked, and checked again on connecting.
- **It posed as Chrome for Bing**, against this repo's own access rules. It now names itself. Bing may refuse it more often.

### Fixed: wrong results

- Ledger lost entries when two runs overlapped (10 of 20 survived in a test), accepted NaN and invalid dates, and could be edited unnoticed. It now locks, validates and hash-chains.
- `validate_state.py` passed a non-numeric price, a goal of "grow fast" and a password in a note, and crashed on a wrong type.
- `validate_ledger.py` judged freshness on the day of writing, so an 11-month-old price passed. It now uses today, and a verdict cannot rest on stale claims or on estimates alone. An empty ledger fails.
- `score_opportunity.py` gave 20 of 20 with no evidence. Such scores now count as 2.
- `market_math.py` looked only at the first step for the input that matters most.
- `check_sources.py` called a source dead when the network was down.
- Price freshness was 30 days, 90 days and 12 months in three files. Now 30, in one place.
- `fetch_page` returned nothing for valid pages without a closing `</head>`, and garbage for PDFs.
- The server ignored malformed messages, leaving clients waiting, and accepted any protocol version.
- The contrast example (#9AA on white) said 2.8:1. It is 2.41:1.
- FAQ and HowTo markup were recommended for rich results Google has removed.
- An ad stop rule of twice the target cost would have stopped about 1 in 7 good ads. Now three times.
- Links from skills to `mcp/README.md` broke when a skill was installed alone.

### Added

- **business-os:** daily and weekly brief, approvals tied to exact content, invoices and chasing, sales pipeline with follow-up limits, bank matching, 13-week cash forecast, unit economics, a playbook for finding the constraint, `STOP` file, Claude Code approval hook.
- **market-research-engine:** `evidence_quote`, which a script looks for on the live page.
- **marketing-os:** sample size, test reading and ad stop calculator.
- **seo-audit-pro:** site and folder crawler.
- **humanizer-plus:** check that an edit kept every fact.
- **token-saver:** benchmark that asks whether the pack contains the answer: 15 of 16 at 4,000 tokens, against 7 before.
- **Research server:** `watch_page`, `search_suggest`, `country_data`, `domain_info`, page dates, protocol 2026-07-28 beside the older ones, optional SearXNG.
- **evals/:** the same tasks with and without skills, on two models. No gain on single tasks, 19 to 24% more tokens. Raw answers included.
- README guide for the Free plan.
- Plugin and marketplace files, tests, and GitHub Actions for Linux, Windows and macOS.

### Removed

- **document-studio** and **superpowers-plus:** general good practice Claude follows without them, and off the subject of running a business.
- **ui-ux-master**, **frontend-taste** and **design-critique:** three overlapping skills, now one, `design-review`.
- The "88% saved" figure in token-saver. It compared the budget with the folder size, and a nonsense query scored the same.
- Platform notes in token-saver that could not be confirmed.
- Text that repeated what Claude already does, in every remaining skill.

### Breaking

- business-os keeps records in a folder. `policy.json` uses `lanes` in place of `preauthorized_lanes`, and `max_discount_percent` in place of `discount_floor_percent`. `ledger.json` is now `ledger.jsonl`. There is no automatic migration; re-enter open items.
- `check_url` returns `state` in place of `live`.
- `mcp/test_client.py` is replaced by `tests/` (offline) and `mcp/live_check.py`.

### Verified on GitHub, 22 December 2026

- All tests pass on Linux, Windows and macOS, with Python 3.10 and 3.13.
- All ten research server tools answered in one live run. Search, suggestions and trends are unofficial and may still be refused another day.

### Not verified

- The approval hook inside a running Claude Code session. Its input and output follow the published format and are tested directly.
- Whether the skills help in long-running use. See the test under Added.

## 1.0.0 (2026-12-22)

First collection: 13 skills and the norvale-research server.
