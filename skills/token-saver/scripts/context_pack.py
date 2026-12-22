#!/usr/bin/env python3
"""Pull the passages about one question out of a folder, inside a token budget. Stdlib only.

  context_pack.py FOLDER --query "refund limit approval" [--budget 4000] [--out pack.md]
  context_pack.py --estimate FILE [FILE...]

For AI tools that cannot search your files themselves (a chat window, an API
call). An agent that can grep should grep: it is more exact and costs less.

Common words count for little and rare ones for a lot. Passages keep their file
name and line numbers. Files that usually hold secrets are skipped and
secret-looking values are masked, but read the pack before you paste it anywhere.
Token counts are rough (about 4 characters each, 2 for non-Latin scripts).
Exit: 0 written, 1 nothing matched, 2 bad input.
"""
import argparse
import math
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", "vendor", ".next", "target"}
SKIP_FILES = re.compile(r"(^\.env)|(\.(pem|key|p12|pfx|keystore|lock|min\.js|min\.css|map)$)|(^id_(rsa|ed25519|ecdsa))"
                        r"|(^(credentials|secrets?)(\.|$))|(^(package-lock\.json|\.netrc|\.npmrc|\.pypirc)$)", re.I)
SECRET = re.compile(r"sk_live_\w{8,}|sk-[\w-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|xox[abpr]-[\w-]{10,}|eyJ[\w-]{20,}\.[\w-]+\.[\w-]+"
                    r"|(?<=://)[^/\s:@]+:[^/\s@]+(?=@)|(?i:(?<=password=)|(?<=password: )|(?<=api_key=)|(?<=secret=)|(?<=token=))[^\s\"'&]{6,}")
STOP = set("the and for with from that this what when where which how does are was were you your our can not but has have into its it's is in of to a an on or do we be by at as if".split())
AROUND = 4


def estimate(text):
    wide = sum(1 for c in text if ord(c) > 127)
    return math.ceil((len(text) - wide) / 4 + wide / 2)


def words_of(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower()
    return [stem(w) for w in re.findall(r"[^\W_]+", text)]


def stem(word):
    """Enough to match limit/limits, approve/approved/approval. English only."""
    for end in ("ing", "als", "al", "ed", "es", "s", "e"):
        if word.isascii() and word.endswith(end) and len(word) - len(end) >= 4:
            return word[:-len(end)]
    return word


def load(folder):
    files, skipped = [], []
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            path = Path(root, name)
            rel = path.relative_to(folder).as_posix()
            if SKIP_FILES.search(name):
                skipped.append(rel)
                continue
            try:
                if path.is_symlink() or path.stat().st_size > 1_000_000:
                    continue
                files.append((rel, path.read_text(encoding="utf-8").splitlines()))
            except (OSError, UnicodeDecodeError):
                continue  # binary or unreadable
    return files, skipped


def passages(files, terms):
    """Return ([(score, tokens, rel, start, end)], terms never seen)."""
    line_words = {rel: [set(words_of(x)) for x in lines] for rel, lines in files}
    seen_in = {t: sum(any(t in w for w in per) for per in line_words.values()) for t in terms}
    weight = {t: math.log(1 + len(files) / n) for t, n in seen_in.items() if n}
    out = []
    for rel, lines in files:
        in_path = set(words_of(rel)) & set(weight)
        hits = [i for i, w in enumerate(line_words[rel]) if w & set(weight)]
        spans = []
        for i in hits:
            a, b = max(0, i - AROUND), min(len(lines), i + AROUND + 1)
            if spans and a <= spans[-1][1] and b - spans[-1][0] <= 40:
                spans[-1][1] = b
            else:
                spans.append([max(a, spans[-1][1]) if spans else a, b])
        for a, b in spans:
            found = set().union(*line_words[rel][a:b]) & set(weight)
            tight = max(sum(weight[t] for t in line_words[rel][i] & found) for i in range(a, b))
            score = sum(weight[t] for t in found) + tight + 0.5 * sum(weight[t] for t in in_path)
            size = estimate("\n".join(lines[a:b]))
            out.append((score / (1 + size / 800), size, rel, a, b))
    return sorted(out, key=lambda p: (-p[0], p[2], p[3])), [t for t in terms if not seen_in[t]]


def pack(folder, query, budget):
    """Return (text, stats) or (None, stats) when nothing matches."""
    files, skipped = load(folder)
    terms = list(dict.fromkeys(w for w in words_of(query) if len(w) > 1 and w not in STOP))
    ranked, missing = passages(files, terms) if files and terms else ([], terms)
    stats = {"files": len(files), "missing": missing, "skipped": skipped, "masked": 0, "used": 0, "chosen": 0}
    if not ranked:
        return None, stats
    lines = dict(files)
    head = f"# Passages about: {query}\nFrom {len(files)} files. Line numbers are real: ask for more lines by file and number.\n"
    room, chosen = budget - estimate(head) - 60, []
    for _score, size, rel, a, b in ranked:
        cost = size + estimate(rel) + 12
        if cost <= room:
            chosen.append((rel, a, b))
            room -= cost
    order = {rel: i for i, rel in reversed(list(enumerate(r for r, _a, _b in chosen)))}
    parts = [head]
    for rel, a, b in sorted(chosen, key=lambda c: (order[c[0]], c[1])):
        body, n = SECRET.subn("[MASKED]", "\n".join(lines[rel][a:b]))
        stats["masked"] += n
        parts.append(f"## {rel}:{a + 1}-{b}\n{body}\n")
    left = list(dict.fromkeys(p[2] for p in ranked if p[2] not in order))[:10]
    if left:
        parts.append("Also mentions it, not included: " + ", ".join(left))
    text = "\n".join(parts) + "\n"
    stats.update(used=estimate(text), chosen=len(chosen))
    return text, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--query")
    ap.add_argument("--budget", type=int, default=4000)
    ap.add_argument("--out")
    ap.add_argument("--estimate", nargs="+", metavar="FILE")
    a = ap.parse_args(argv)
    if a.estimate:
        for f in a.estimate:
            try:
                print(f"~{estimate(Path(f).read_text(encoding='utf-8')):,} tokens  {f}")
            except (OSError, UnicodeDecodeError) as exc:
                print(f"ERROR: {f}: {exc}", file=sys.stderr)
                return 2
        return 0
    if not a.folder or not a.query or not Path(a.folder).is_dir() or a.budget < 300:
        ap.error("give an existing FOLDER, --query, and a --budget of at least 300")
    text, s = pack(a.folder, a.query, a.budget)
    if text is None:
        print("Nothing in the folder matches those words. Try the words the files would use.", file=sys.stderr)
        return 1
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    notes = [f"~{s['used']:,} tokens, {s['chosen']} passages from {s['files']} files"]
    if s["missing"]:
        notes.append("not found anywhere: " + ", ".join(s["missing"]))
    if s["skipped"]:
        notes.append(f"{len(s['skipped'])} secret or generated file(s) skipped")
    if s["masked"]:
        notes.append(f"{s['masked']} secret-looking value(s) masked")
    print("; ".join(notes), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
