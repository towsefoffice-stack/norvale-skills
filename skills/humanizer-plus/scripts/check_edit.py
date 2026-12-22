#!/usr/bin/env python3
"""Prove an edit kept the facts, and show what still reads like a machine. Stdlib only.

  check_edit.py before.txt after.txt     facts lost or invented, plus tells in both
  check_edit.py --tells draft.txt        tells only

Facts are numbers, prices, dates, links, emails, quoted text and names (runs of
capitalised words). Reworded facts such as "twelve" for "12" are flagged, so
read the list; do not obey it blindly. Word and rhythm checks suit English;
fact checks work in any script, Bangla digits included.
Exit: 0 facts match, 1 something was lost or added, 2 bad input.
This measures style. It is not an AI detector and predicts nothing about one.
"""
import argparse
import re
import statistics
import sys
import unicodedata
from pathlib import Path

WORDS = ("delve", "leverage", "utilize", "robust", "seamless", "seamlessly", "pivotal", "landscape", "realm", "tapestry",
         "underscore", "underscores", "showcase", "foster", "intricate", "vibrant", "crucial", "furthermore", "moreover",
         "testament", "game-changer", "unlock", "elevate", "streamline", "cutting-edge", "ever-evolving", "holistic")
PHRASES = {
    "not just X, it's Y": r"\b(?:not (?:just|only|merely)|isn['’]t just|more than just)\b[^.?!]{1,80}?(?:,|;|—|–|\bbut\b)",
    "stock opener": r"\b(?:in today['’]s|in the world of|when it comes to|it['’]s (?:important|worth) (?:to note|noting)|at the end of the day)\b",
    "unnamed source": r"\b(?:studies show|experts (?:believe|agree|say)|research (?:shows|suggests)|it is widely)\b",
    "list of three": r"\b\w+, \w+,? and \w+\b",
    "em dash": r"—",
}


def facts(text):
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)
    found = set()
    for pattern in (r"https?://[^\s)>\]\"']+", r"[\w.+-]+@[\w-]+\.[\w.-]+"):
        for hit in re.findall(pattern, text):
            found.add(hit.rstrip(".,;"))
        text = re.sub(pattern, " ", text)
    for quote in re.findall(r"[\"“]([^\"”]{3,200})[\"”]", text):
        found.add('"' + " ".join(quote.split()).rstrip(".,") + '"')
    for number in re.findall(r"[$€£¥৳₹]?\s?\d[\d,]*(?:[.:/-]\d+)*\s?%?", text):
        found.add(re.sub(r"[\s,]", "", number))
    # Two or more capitalised words together, or one inside a sentence.
    for name in re.findall(r"\b[A-Z][\w&'’]*(?:[ -][A-Z][\w&'’]*)+|(?<=[a-z,;:] )[A-Z][\w&'’]+", text):
        found.add(re.sub(r"['’]s$", "", name))
    return found - {"I", "I'm", "I’m", "I've", "I’ve", "I'll", "I’ll"}


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?।])\s+|\n+", text) if len(s.split()) > 1]


def tells(text):
    out = {}
    lower = text.lower()
    for word in WORDS:
        n = len(re.findall(rf"\b{re.escape(word)}\b", lower))
        if n:
            out[word] = n
    for name, pattern in PHRASES.items():
        n = len(re.findall(pattern, lower))
        if n > (2 if name in ("list of three", "em dash") else 0):
            out[name] = n
    lengths = [len(s.split()) for s in sentences(text)]
    if len(lengths) >= 6 and statistics.pstdev(lengths) / statistics.mean(lengths) < 0.35:
        out["sentences all one length"] = len(lengths)
    return out


def show(label, text):
    t = tells(text)
    words = max(1, len(text.split()))
    print(f"{label}: {words} words, {sum(t.values()) * 1000 / words:.0f} tells per 1,000 words"
          + (": " + ", ".join(f"{k} x{v}" for k, v in sorted(t.items(), key=lambda x: -x[1])) if t else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--tells", action="store_true")
    a = ap.parse_args(argv)
    if len(a.files) != (1 if a.tells else 2):
        ap.error("give BEFORE and AFTER, or --tells and one file")
    try:
        texts = [Path(f).read_text(encoding="utf-8") for f in a.files]
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if a.tells:
        show("Text", texts[0])
        return 0
    before, after = (facts(t) for t in texts)
    show("Before", texts[0])
    show("After ", texts[1])
    lost = sorted(f for f in before - after if f.strip('"') not in texts[1])
    added = sorted(f for f in after - before if f.strip('"') not in texts[0])
    for f in lost:
        print(f"  LOST   {f}")
    for f in added:
        print(f"  ADDED  {f}")
    print("PASS: facts match" if not lost and not added else "CHECK: explain or fix every line above")
    return 1 if lost or added else 0


if __name__ == "__main__":
    sys.exit(main())
