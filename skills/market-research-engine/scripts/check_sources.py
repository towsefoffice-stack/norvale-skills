#!/usr/bin/env python3
"""Open every source in a claim ledger and check it says what the ledger claims.

  check_sources.py ledger.json              live check + evidence check
  check_sources.py ledger.json --offline    list the addresses only

For each claim with a source_url:
  the page must load, and
  evidence_quote (words copied from the page) must be found in its text, or,
  if there is no quote, the claim's numeric value must appear on the page.

  FOUND      the page contains the evidence
  NOT FOUND  the page loads but the evidence is not in it. The claim may be
             wrong, or the page may build its text with JavaScript: open it
  BLOCKED    the site refuses automated visits (401/403/429). Open it by hand
  DEAD       the page is gone
  UNREACHED  no connection. Says nothing about the source itself

Exit: 0 all fine or only blocked, 1 dead or not found, 2 bad input,
3 nothing dead but some sources could not be reached.
"""
import argparse
import gzip
import html
import json
import re
import sys
import urllib.error
import urllib.request

UA = "market-research-engine/4.0 (source check)"


def fetch(url, timeout, limit=3_000_000):
    """Return (kind, detail, text)."""
    if not str(url).lower().startswith(("http://", "https://")):
        return "DEAD", "not an http(s) address", ""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(limit)
            if body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            charset = resp.headers.get_content_charset() or "utf-8"
            moved = "" if resp.geturl() == url else f"now at {resp.geturl()}"
            try:
                return "LIVE", moved, body.decode(charset, "replace")
            except LookupError:
                return "LIVE", moved, body.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429):
            return "BLOCKED", f"HTTP {exc.code}", ""
        return ("UNREACHED" if exc.code >= 500 else "DEAD"), f"HTTP {exc.code}", ""
    except (OSError, EOFError, ValueError) as exc:
        return "UNREACHED", str(getattr(exc, "reason", exc)), ""


def plain(markup):
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", markup)
    return html.unescape(re.sub(r"<[^>]+>", " ", text))


def squash(text):
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def numbers(text):
    return {n.replace(",", "").rstrip("0").rstrip(".") if "." in n else n.replace(",", "")
            for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def evidence(claim, page):
    """True/False if it can be checked, None if there is nothing to look for."""
    if claim.get("evidence_quote"):
        # The raw page is searched too, since some prices live only in embedded JSON.
        quote = squash(claim["evidence_quote"])
        return quote in squash(plain(page)) or quote in squash(page)
    value = claim.get("value")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return bool(numbers(f"{value:.10g}") & numbers(plain(page)))
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ledger", help="path to ledger JSON, or - for stdin")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--timeout", type=float, default=15)
    a = ap.parse_args(argv)
    try:
        raw = sys.stdin.read() if a.ledger == "-" else open(a.ledger, encoding="utf-8").read()
        doc = json.loads(raw)
        claims = doc if isinstance(doc, list) else doc["claims"]
        claims = [c for c in claims if c.get("source_url")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"ERROR: cannot read {a.ledger}: {exc}", file=sys.stderr)
        return 2
    if not claims:
        print("No source_url in the ledger, so nothing was checked.")
        return 0
    if a.offline:
        for c in claims:
            print(f"  NOT CHECKED  {c.get('id')}  {c['source_url']}")
        return 0
    pages, tally = {}, {}
    for c in claims:
        url = c["source_url"]
        if url not in pages:
            pages[url] = fetch(url, a.timeout)
        kind, detail, page = pages[url]
        if kind == "LIVE":
            found = evidence(c, page)
            kind = "LIVE" if found is None else "FOUND" if found else "NOT FOUND"
            if found is None:
                detail = "nothing to look for: add evidence_quote. " + detail
        tally[kind] = tally.get(kind, 0) + 1
        print(f"  {kind:<9}  {c.get('id')}  {url}" + (f"  [{detail.strip()}]" if detail else ""))
    print("Summary: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    if tally.get("DEAD") or tally.get("NOT FOUND"):
        print("FAIL: replace the source, correct the claim, or downgrade it")
        return 1
    if tally.get("UNREACHED"):
        print("INCOMPLETE: no connection to some sources; check them another way before delivery")
        return 3
    print("PASS" + (": open the blocked pages by hand" if tally.get("BLOCKED") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
