#!/usr/bin/env python3
"""Validate a Market Research Engine claim ledger (stdlib only).

Implements the rules in references/schema.json manually, plus the
per-claim-type freshness TTLs from references/cache-and-freshness.md.
Accepts either a full research-output JSON object or a bare list of
claim objects.

Exit code: 0 = valid (warnings allowed unless --strict), 1 = errors,
2 = input could not be read/parsed.
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from urllib.parse import urlparse

CLAIM_TYPES = {
    "price", "product-feature", "market-size", "growth-rate",
    "demand-signal", "competitor-fact", "policy", "prospect-fact",
    "derived-estimate", "other",
}
CONFIDENCE = {"verified", "reported", "estimated", "unknown", "inaccessible"}
MODES = {"competitor", "pricing", "market-size", "trend", "prospect",
         "opportunity", "publication-topic"}
TIERS = {"T1-full-web", "T2-search-only", "T3-offline"}
BUDGETS = {"quick", "standard", "deep"}
# Days a claim stays fresh, by type (cache-and-freshness.md).
TTL_DAYS = {
    "price": 30, "prospect-fact": 60, "product-feature": 90,
    "policy": 90, "demand-signal": 90, "competitor-fact": 180,
    "growth-rate": 180, "market-size": 180,
    # derived-estimate: min(input expiries), handled specially.
    # other: no TTL defined.
}
CLAIM_FIELDS = {
    "id", "claim", "claim_type", "confidence", "value", "unit",
    "currency", "source_url", "publisher", "source_tier", "published",
    "accessed", "expires", "derivation", "input_claim_ids", "notes",
    "assumptions", "evidence_quote",
}
TOP_FIELDS = {
    "schema_version", "question", "mode", "decision", "geography",
    "segment", "as_of", "operating_tier", "budget_mode", "claims",
    "verdict", "contradictions", "unknowns", "outcome_tracking",
}
ID_RE = re.compile(r"^C[0-9]+$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def parse_date(value):
    """Return a date or None if value is not a valid YYYY-MM-DD date."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.stale = set()

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def check_claim(claim, idx, as_of, report):
    where = f"claims[{idx}]"
    if not isinstance(claim, dict):
        report.error(f"{where}: not an object")
        return None
    cid = claim.get("id")
    if isinstance(cid, str) and ID_RE.match(cid):
        where = f"claim {cid}"
    for field in sorted(set(claim) - CLAIM_FIELDS):
        report.error(f"{where}: unknown field '{field}' (schema forbids extras)")
    for field in ("id", "claim", "claim_type", "confidence", "accessed"):
        if field not in claim or claim[field] in (None, ""):
            report.error(f"{where}: missing required field '{field}'")
    if "id" in claim and not (isinstance(cid, str) and ID_RE.match(cid)):
        report.error(f"{where}: id must match C<number>, got {cid!r}")
    if claim.get("claim_type") not in CLAIM_TYPES and "claim_type" in claim:
        report.error(f"{where}: claim_type {claim.get('claim_type')!r} not in {sorted(CLAIM_TYPES)}")
    conf = claim.get("confidence")
    if conf not in CONFIDENCE and "confidence" in claim:
        report.error(f"{where}: confidence {conf!r} not in {sorted(CONFIDENCE)}")

    accessed = parse_date(claim.get("accessed"))
    if "accessed" in claim and accessed is None:
        report.error(f"{where}: accessed must be a YYYY-MM-DD date, got {claim.get('accessed')!r}")
    if accessed and as_of and accessed > as_of:
        report.error(f"{where}: accessed {accessed} is after as_of {as_of} (future-dated evidence)")
    for field in ("published", "expires"):
        if claim.get(field) is not None and parse_date(claim[field]) is None:
            report.error(f"{where}: {field} must be a YYYY-MM-DD date or null")

    if conf == "verified":
        url = claim.get("source_url")
        if not url:
            report.error(f"{where}: verified claim needs source_url")
        elif urlparse(str(url)).scheme not in ("http", "https"):
            report.error(f"{where}: source_url must be http(s), got {url!r}")
        if not claim.get("publisher"):
            report.error(f"{where}: verified claim needs publisher")
        if claim.get("source_tier") != 1:
            report.error(f"{where}: verified claim needs source_tier 1 (primary source), got {claim.get('source_tier')!r}")
    if conf == "estimated":
        if not claim.get("derivation"):
            report.error(f"{where}: estimated claim needs derivation (the formula)")
        if not claim.get("input_claim_ids") and not claim.get("assumptions"):
            report.error(f"{where}: estimated claim needs input_claim_ids or a list of assumptions")
    quote = claim.get("evidence_quote")
    if quote is not None and (not isinstance(quote, str) or not 3 <= len(quote.split()) <= 25):
        report.error(f"{where}: evidence_quote must be 3-25 words copied from the source page")
    if conf == "verified" and not quote:
        report.warn(f"{where}: no evidence_quote, so check_sources.py cannot confirm the page says this")
    if conf in ("reported",) and not claim.get("source_url"):
        report.warn(f"{where}: reported claim has no source_url; cite where it was reported")
    if claim.get("source_tier") not in (1, 2, 3, 4, None):
        report.error(f"{where}: source_tier must be 1-4 or null")
    currency = claim.get("currency")
    if currency is not None and not (isinstance(currency, str) and CURRENCY_RE.match(currency)):
        report.error(f"{where}: currency must be a 3-letter ISO code, got {currency!r}")
    if claim.get("claim_type") == "price" and claim.get("value") is not None and not currency:
        report.warn(f"{where}: price claim with a value but no currency")

    # Freshness: stale claims are warnings (demote to lead, re-verify).
    ttl = TTL_DAYS.get(claim.get("claim_type"))
    if accessed and as_of and ttl is not None:
        expiry = accessed + timedelta(days=ttl)
        stated = parse_date(claim.get("expires"))
        if stated and stated != expiry:
            report.warn(f"{where}: expires {stated} != accessed+TTL {expiry} ({claim['claim_type']} TTL {ttl}d)")
        if as_of > expiry:
            report.stale.add(cid)
            report.warn(f"{where}: STALE — {claim['claim_type']} accessed {accessed}, "
                        f"TTL {ttl}d, expired {expiry} ({(as_of - expiry).days}d ago); re-verify before use")
    return cid if isinstance(cid, str) else None


def check_document(doc, as_of_override, report):
    if isinstance(doc, list):
        claims = doc
        as_of = as_of_override or date.today()
        doc = {"claims": claims}
        if not claims:
            report.error("no claims to check")
    elif isinstance(doc, dict):
        for field in sorted(set(doc) - TOP_FIELDS):
            report.error(f"top level: unknown field '{field}' (schema forbids extras)")
        for field in ("schema_version", "question", "mode", "as_of",
                      "operating_tier", "claims", "verdict", "unknowns"):
            if field not in doc:
                report.error(f"top level: missing required field '{field}'")
        if doc.get("schema_version") not in (None, "2.0.0", "2.1.0"):
            report.error(f"schema_version must be '2.1.0' (or 2.0.0), got {doc.get('schema_version')!r}")
        modes = doc.get("mode")
        if modes is not None:
            if not isinstance(modes, list) or not modes:
                report.error("mode must be a non-empty list")
            else:
                for m in modes:
                    if m not in MODES:
                        report.error(f"mode {m!r} not in {sorted(MODES)}")
                if len(set(modes)) != len(modes):
                    report.error("mode list has duplicates")
        if doc.get("operating_tier") not in TIERS and "operating_tier" in doc:
            report.error(f"operating_tier must be one of {sorted(TIERS)}")
        if doc.get("budget_mode") is not None and doc["budget_mode"] not in BUDGETS:
            report.error(f"budget_mode must be one of {sorted(BUDGETS)}")
        # Judge freshness today, not on the day it was written: otherwise an
        # old report re-validates as fresh for ever.
        as_of = as_of_override or date.today()
        written = parse_date(doc.get("as_of"))
        if written and written > as_of:
            report.error(f"as_of {written} is in the future")
        if "as_of" in doc and parse_date(doc.get("as_of")) is None:
            report.error(f"as_of must be a YYYY-MM-DD date, got {doc.get('as_of')!r}")
        claims = doc.get("claims")
        if not isinstance(claims, list):
            report.error("claims must be a list")
            claims = []
        if not claims:
            report.error("no claims: a verdict without evidence cannot pass")
    else:
        report.error("input must be a research-output object or a list of claims")
        return date.today()

    ids = []
    for i, claim in enumerate(claims):
        cid = check_claim(claim, i, as_of, report)
        if cid:
            if cid in ids:
                report.error(f"claim {cid}: duplicate id")
            ids.append(cid)
    id_set = set(ids)

    # An estimate is only as fresh as its oldest input. Follow chains of inputs.
    by_id = {c["id"]: c for c in claims if isinstance(c, dict) and isinstance(c.get("id"), str)}
    grew = True
    while grew:
        grew = False
        for cid, claim in by_id.items():
            old = [r for r in claim.get("input_claim_ids") or [] if r in report.stale]
            if old and cid not in report.stale:
                report.stale.add(cid)
                report.warn(f"claim {cid}: STALE because its input {old[0]} is stale")
                grew = True

    # Cross-references must resolve.
    for claim in claims:
        if not isinstance(claim, dict):
            continue
        for ref in claim.get("input_claim_ids") or []:
            if ref not in id_set:
                report.error(f"claim {claim.get('id')}: input_claim_ids references missing {ref!r}")

    verdict = doc.get("verdict")
    if isinstance(verdict, dict):
        for field in ("action", "evidence_claim_ids", "biggest_unknown", "cheapest_test"):
            if not verdict.get(field):
                report.error(f"verdict: missing required field '{field}'")
        for ref in verdict.get("evidence_claim_ids") or []:
            if ref not in id_set:
                report.error(f"verdict: evidence_claim_ids references missing {ref!r}")
            elif ref in report.stale:
                report.error(f"verdict rests on stale claim {ref}; re-verify it first")
        solid = [r for r in verdict.get("evidence_claim_ids") or []
                 if r in by_id and by_id[r].get("confidence") in ("verified", "reported")]
        if verdict.get("evidence_claim_ids") and not solid:
            report.error("verdict rests only on estimates or unknowns; cite at least one sourced claim")
        if verdict.get("confidence") not in (None, "low", "medium", "high"):
            report.error("verdict.confidence must be low|medium|high")
    elif "verdict" in doc:
        report.error("verdict must be an object")

    for i, unk in enumerate(doc.get("unknowns") or []):
        if not isinstance(unk, dict) or not unk.get("unknown") or not unk.get("would_verify"):
            report.error(f"unknowns[{i}]: needs 'unknown' and 'would_verify'")
    for i, con in enumerate(doc.get("contradictions") or []):
        if not isinstance(con, dict) or not con.get("summary") or not con.get("claim_ids"):
            report.error(f"contradictions[{i}]: needs 'summary' and 'claim_ids'")
        else:
            for ref in con["claim_ids"]:
                if ref not in id_set:
                    report.error(f"contradictions[{i}]: references missing claim {ref!r}")

    # Tier honesty: T2 caps confidence at reported; T3 cannot verify.
    tier = doc.get("operating_tier")
    if tier in ("T2-search-only", "T3-offline"):
        for claim in claims:
            if isinstance(claim, dict) and claim.get("confidence") == "verified":
                report.error(f"claim {claim.get('id')}: 'verified' is impossible at {tier} "
                             f"(cap is 'reported' for T2, UNKNOWN for time-sensitive claims at T3)")
    return as_of


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Validate a Market Research Engine claim ledger JSON "
                    "against references/schema.json rules + freshness TTLs.")
    ap.add_argument("ledger", help="path to ledger JSON ('-' for stdin)")
    ap.add_argument("--as-of", metavar="YYYY-MM-DD",
                    help="date to judge staleness against (default: today)")
    ap.add_argument("--strict", action="store_true",
                    help="treat warnings (stale claims etc.) as failures")
    args = ap.parse_args(argv)

    try:
        raw = sys.stdin.read() if args.ledger == "-" else open(args.ledger, encoding="utf-8").read()
        doc = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read/parse {args.ledger}: {exc}", file=sys.stderr)
        return 2
    as_of_override = parse_date(args.as_of) if args.as_of else None
    if args.as_of and as_of_override is None:
        print(f"ERROR: --as-of must be YYYY-MM-DD, got {args.as_of!r}", file=sys.stderr)
        return 2

    report = Report()
    as_of = check_document(doc, as_of_override, report)
    claims = doc if isinstance(doc, list) else doc.get("claims") or []
    print(f"Ledger: {len(claims)} claim(s), judged as of {as_of}")
    for msg in report.errors:
        print(f"  ERROR   {msg}")
    for msg in report.warnings:
        print(f"  WARNING {msg}")
    if report.errors or (args.strict and report.warnings):
        print(f"FAIL: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
        return 1
    print(f"PASS: 0 errors, {len(report.warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
