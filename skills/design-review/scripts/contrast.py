#!/usr/bin/env python3
"""WCAG contrast, measured instead of eyeballed. Stdlib only.

  contrast.py "#99aaaa" "#ffffff"      ratio, pass/fail, nearest passing text colour
  contrast.py --css styles.css         every rule that sets both color and background

The CSS scan reads hex and rgb() values and simple var() tokens inside one rule.
It does not follow inheritance, so a clean scan is not proof the page passes.
Exit: 0 passes AA for body text, 1 something fails, 2 bad input.
"""
import argparse
import colorsys
import re
import sys
from pathlib import Path

NAMED = {"white": "#ffffff", "black": "#000000"}


def parse(text):
    text = text.strip().lower()
    text = NAMED.get(text, text)
    m = re.fullmatch(r"#?([0-9a-f]{3}|[0-9a-f]{6})", text)
    if m:
        h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgb\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)\s*\)", text)
    if m and all(int(v) < 256 for v in m.groups()):
        return tuple(int(v) for v in m.groups())
    return None


def luminance(rgb):
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def suggest(fg, bg, need=4.5):
    """Same hue and saturation, lightness moved as little as possible."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in fg))
    for step in range(1, 256):
        for sign in (-1, 1):
            light = l + sign * step / 255
            if 0 <= light <= 1:
                c = tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, light, s))
                if ratio(c, bg) >= need:
                    return "#%02x%02x%02x" % c
    return None


def scan(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    tokens = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;}]+)", css))

    def resolve(value, depth=0):
        m = re.match(r"var\(\s*(--[\w-]+)", value.strip())
        return resolve(tokens.get(m[1], ""), depth + 1) if m and depth < 5 else parse(value)
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        props = dict((k.strip().lower(), v.strip()) for k, v in (d.split(":", 1) for d in body.split(";") if ":" in d))
        fg, bg = props.get("color"), props.get("background-color") or props.get("background")
        if fg and bg:
            fg, bg = (resolve(re.sub(r"\s*!important", "", v)) for v in (fg, bg))
            if fg and bg:
                yield " ".join(selector.split()), fg, bg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?")
    ap.add_argument("background", nargs="?")
    ap.add_argument("--css")
    a = ap.parse_args(argv)
    if a.css:
        try:
            pairs = list(scan(Path(a.css).read_text(encoding="utf-8")))
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        print(f"{len(pairs)} rule(s) set both colours")
    else:
        pairs = [("text", parse(a.text or ""), parse(a.background or ""))]
        if None in pairs[0]:
            print("ERROR: give two colours as #hex or rgb(r,g,b), or --css FILE", file=sys.stderr)
            return 2
    failed = False
    for name, fg, bg in pairs:
        r = ratio(fg, bg)
        ok = r >= 4.5
        failed |= not ok
        note = "pass" if ok else ("large text only" if r >= 3 else "FAIL") + f"; use {suggest(fg, bg) or 'a different background'}"
        print(f"{int(r * 100) / 100:.2f}:1  {name}  #%02x%02x%02x on #%02x%02x%02x  {note}" % (*fg, *bg))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
