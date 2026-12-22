---
name: seo-audit-pro
description: "SEO audit that crawls the site and reports evidence: broken links, noindex mistakes, redirects, duplicate titles, sitemap and structured data errors, thin pages, ranked by what costs most. Use when search traffic drops, before a redesign or migration, when launching a site, when pages do not get indexed or do not rank, or for a technical or on-page SEO check."
metadata:
  version: 2.0.0
---

# SEO Audit Pro

A page Google cannot reach or index has no content problem yet. Audit in that order: reach, index, relevance, reputation. Report only what you saw.

## 1. Crawl

```bash
python3 scripts/site_audit.py https://example.com --max-pages 100 --json audit.json
python3 scripts/site_audit.py --folder ./dist        # built site, no network needed
```

It obeys robots.txt and reports by severity with the addresses. Audit only sites the user owns or may test. If the sandbox has no network, audit the build folder or ask the user to run the command.

Confirm each critical and high finding by opening one example before reporting it. A deliberate `noindex` on a thank-you page is not a fault. "Under 100 words" often means the text arrives by JavaScript: check the rendered page.

## 2. What the crawler cannot see

Ask for access or an export; write "not available" when there is none. Never fill in a number.

| Question | Where |
|---|---|
| Which pages are indexed, and why others are not | Search Console, Page indexing |
| Queries, clicks, position, and when the drop began | Search Console, Performance: compare the same weekdays, and last year |
| Real loading speed (good: LCP up to 2.5s, INP up to 200ms, CLS up to 0.1) | Search Console, Core Web Vitals, or PageSpeed Insights field data |
| Manual action or security problem | Search Console, Security and manual actions |

**Traffic drop:** find the date first, then compare. All pages at once suggests a site-wide change, tracking fault or Google update; one folder suggests a template or migration; one query group suggests a competitor or a change in the results page. Check the analytics tag before blaming Google.

## 3. Relevance, for pages that matter

Search the target query and look at what ranks: a guide, a product, a tool, a video? A page of the wrong kind will not rank, however good it is. Then check:

- One page per intent. Two pages trading places for one query: merge, and redirect the weaker one
- The answer appears early, in plain words
- Something first-hand: a test, data, photos, a price list, a named author who did the work
- Links to it from related pages, using words that describe it

Best return first: pages already at positions 4 to 15 with impressions.

## 4. Structured data

Mark up only what a visitor can see: Organization, Product, Article, LocalBusiness, BreadcrumbList. Google removed HowTo rich results in 2023 and FAQ rich results in May 2026, so do not sell either as a way to get bigger listings. Check the current Search gallery before promising any rich result.

## 5. Moving a site

Full list of old addresses, each mapped to its closest new page, permanent redirects in one hop, internal links and sitemap updated, staging `noindex` removed at launch. Crawl within 48 hours and again after two weeks. Keep redirects for at least a year.

## Report

```
Site, date, pages crawled of pages known, sources used, sources not available
Verdict: the one thing to fix first, and why
Finding | evidence (address, status) | fix | pages | effort
Checked and fine: so nobody repeats it
Check again: date and what should have changed
```

Rank by pages affected and their value, over effort. One template fix that repairs 200 pages beats 20 single edits. Re-run the crawler after fixes; that is the proof.

No promises about rankings or traffic. No bought links, hidden text or doorway pages.
