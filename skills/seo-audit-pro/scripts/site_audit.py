#!/usr/bin/env python3
"""Crawl one small site and report what is actually wrong with it. Stdlib only.

  site_audit.py https://example.com [--max-pages 50] [--json out.json]
  site_audit.py --folder ./dist          audit built HTML files, no network

Obeys robots.txt, stays on one host, waits between requests, names itself.
It reads HTML as served; content added later by JavaScript is not seen, and
it knows nothing about rankings or traffic. Exit: 0 no critical, 1 critical, 2 failed.
"""
import argparse
import gzip
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from html.parser import HTMLParser
from pathlib import Path

UA = "norvale-site-audit/2.0"
LEVELS = ("critical", "high", "medium", "low")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.description, self.canonical, self.robots, self.lang = "", None, None, "", None
        self.viewport, self.base = False, None
        self.h1, self.links, self.jsonld, self.words = [], [], [], 0
        self.images = self.images_no_alt = 0
        self._in, self._svg = None, 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "svg":
            self._svg += 1
        elif tag == "html":
            self.lang = a.get("lang")
        elif tag == "title" and not self._svg:
            self._in = "title"
        elif tag == "h1":
            self._in = "h1"
            self.h1.append("")
        elif tag == "script":
            self._in = "jsonld" if a.get("type", "").lower() == "application/ld+json" else "skip"
            if self._in == "jsonld":
                self.jsonld.append("")
        elif tag in ("style", "noscript", "template"):
            self._in = "skip"
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description":
                self.description = a.get("content", "").strip()
            elif name in ("robots", "googlebot"):
                self.robots += " " + a.get("content", "").lower()
            elif name == "viewport":
                self.viewport = True
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href", "").strip()
        elif tag == "base":
            self.base = a.get("href")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"].strip())
        elif tag == "img":
            self.images += 1
            self.images_no_alt += "alt" not in a

    def handle_endtag(self, tag):
        if tag == "svg" and self._svg:
            self._svg -= 1
        if tag in ("title", "h1", "script", "style", "noscript", "template"):
            self._in = None

    def handle_data(self, data):
        if self._in == "title":
            self.title += data
        elif self._in == "jsonld":
            self.jsonld[-1] += data
        elif self._in != "skip":
            if self._in == "h1":
                self.h1[-1] += data
            self.words += len(data.split())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(url, timeout=15, limit=3_000_000):
    """Return (status, headers, body). Raises OSError when the host cannot be reached."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml;q=0.9,*/*;q=0.5"})
    try:
        with OPENER.open(req, timeout=timeout) as resp:
            body = resp.read(limit)
            if resp.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            return resp.status, resp.headers, body
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, b""


def clean(url):
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(p.path or "/"), safe="/:@!$&'()*+,;=~-._")
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))


def text_of(body, headers):
    charset = (headers.get_content_charset() if hasattr(headers, "get_content_charset") else None) or "utf-8"
    try:
        return body.decode(charset, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


def sitemap_urls(starts, wait):
    seen, urls, queue = set(), [], deque(starts)
    while queue and len(seen) < 20:
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        time.sleep(wait)
        try:
            status, _h, body = get(url)
            if status != 200 or b"<!ENTITY" in body[:5000]:
                continue
            tree = ET.fromstring(body)
        except (OSError, ET.ParseError, EOFError):
            continue
        locs = [e.text.strip() for e in tree.iter() if e.tag.endswith("}loc") or e.tag == "loc" if e.text]
        if tree.tag.endswith("sitemapindex"):
            queue.extend(locs)
        else:
            urls.extend(clean(u) for u in locs)
    return urls


def crawl(start, max_pages, wait):
    start = clean(start)
    status, headers, _b = get(start)
    hops = 0
    while status in (301, 302, 303, 307, 308) and headers.get("Location") and hops < 5:
        start = clean(urllib.parse.urljoin(start, headers["Location"]))
        status, headers, _b = get(start)
        hops += 1
    root = urllib.parse.urlsplit(start)
    origin = f"{root.scheme}://{root.netloc}"
    site = {"start": start, "robots": None, "sitemap": [], "pages": {}, "blocked": [], "left": 0}
    robots = urllib.robotparser.RobotFileParser()
    code, _h, body = get(origin + "/robots.txt")
    site["robots"] = code
    robots.parse(body.decode("utf-8", "replace").splitlines() if code == 200 else [])
    wait = max(wait, float(robots.crawl_delay(UA) or 0))
    site["sitemap"] = sitemap_urls(robots.site_maps() or [origin + "/sitemap.xml"], wait)
    queue, queued = deque([start]), {start}
    for u in site["sitemap"]:
        if u not in queued and urllib.parse.urlsplit(u).netloc == root.netloc:
            queue.append(u)
            queued.add(u)
    while queue and len(site["pages"]) < max_pages:
        url = queue.popleft()
        if not robots.can_fetch(UA, url):
            site["blocked"].append(url)
            continue
        time.sleep(wait)
        try:
            status, headers, body = get(url)
        except (OSError, EOFError) as exc:
            site["pages"][url] = {"status": 0, "error": str(exc)}
            continue
        info = {"status": status, "location": None}
        if 300 <= status < 400 and headers.get("Location"):
            info["location"] = clean(urllib.parse.urljoin(url, headers["Location"]))
            found = [info["location"]]
        elif status == 200 and "html" in headers.get("Content-Type", ""):
            found = examine(info, text_of(body, headers), url, headers.get("X-Robots-Tag", ""))
        else:
            found = []
        site["pages"][url] = info
        for link in found:
            if urllib.parse.urlsplit(link).netloc == root.netloc and link not in queued:
                queued.add(link)
                queue.append(link)
    site["left"] = len(queue)
    return site


def examine(info, markup, url, header_robots=""):
    page = Page()
    page.feed(markup)
    page.close()
    base = urllib.parse.urljoin(url, page.base or "")
    links = []
    for href in page.links:
        try:
            full = urllib.parse.urljoin(base, href)
            if urllib.parse.urlsplit(full).scheme in ("http", "https", "file"):
                links.append(clean(full))
        except ValueError:
            continue
    bad = []
    for block in page.jsonld:
        try:
            json.loads(block)
        except ValueError as exc:
            bad.append(str(exc))
    info.update(html=True, title=" ".join(page.title.split()), description=page.description, lang=page.lang,
                canonical=clean(urllib.parse.urljoin(base, page.canonical)) if page.canonical else None,
                noindex="noindex" in page.robots + header_robots.lower() or "none" in (page.robots + header_robots.lower()).replace(",", " ").split(),
                h1=[" ".join(h.split()) for h in page.h1], viewport=page.viewport, words=page.words, images=page.images,
                images_no_alt=page.images_no_alt, jsonld=len(page.jsonld), jsonld_bad=bad, links=sorted(set(links)))
    return links


def read_folder(folder):
    root = Path(folder).resolve()
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() in (".html", ".htm"))
    if not files:
        raise OSError(f"no HTML files in {folder}")
    origin, pages = "http://folder.local", {}
    for f in files:
        rel = f.relative_to(root).as_posix()
        url = clean(f"{origin}/{rel[:-10] if rel.endswith('index.html') else rel}")
        pages[url] = {"status": 200, "location": None}
        examine(pages[url], f.read_text(encoding="utf-8", errors="replace"), url)
    on_disk = {clean(f"{origin}/{p.relative_to(root).as_posix()}") for p in root.rglob("*") if p.is_file()}
    for info in list(pages.values()):  # links to files that do not exist
        for link in info["links"]:
            if link.startswith(origin) and link not in pages and link not in on_disk:
                if link.rstrip("/") + "/" not in pages and link + ".html" not in on_disk \
                        and not (link.endswith("/index.html") and link[:-10] in pages):
                    pages[link] = {"status": 404, "location": None}
    return {"start": origin + "/", "robots": None, "sitemap": [], "pages": pages, "blocked": [], "left": 0, "folder": True}


def findings(site):
    """Return [(level, problem, fix, [urls])]."""
    out, pages = [], site["pages"]
    linked_from = defaultdict(set)
    for url, p in pages.items():
        for link in p.get("links", []):
            linked_from[link].add(url)

    def add(level, problem, fix, urls):
        urls = sorted(set(urls))
        if urls:
            out.append((level, problem, fix, urls))

    html = {u: p for u, p in pages.items() if p.get("html")}
    index = {u: p for u, p in html.items() if not p["noindex"] and p["canonical"] in (None, u)}
    start = pages.get(site["start"], {})
    if site["start"] in site["blocked"]:
        add("critical", "robots.txt blocks the home page", "Remove the Disallow rule", [site["start"]])
    if start.get("noindex"):
        add("critical", "Home page is set to noindex", "Remove the noindex tag or header", [site["start"]])
    add("critical", "Server errors", "Fix the failing route", [u for u, p in pages.items() if p["status"] >= 500])
    add("high", "Pages that could not be reached", "Check DNS, TLS and timeouts", [u for u, p in pages.items() if p["status"] == 0])
    add("high", "Broken internal links", "Repair the link or redirect the address; linking pages are in the JSON",
        [u for u, p in pages.items() if p["status"] in (404, 410) and linked_from[u]])
    in_map = set(site["sitemap"])
    add("high", "Sitemap lists pages that redirect, fail or are noindex", "List only live, indexable addresses",
        [u for u in in_map if u in pages and (pages[u]["status"] != 200 or pages[u].get("noindex"))])
    add("medium", "Page is canonicalised to another address", "Correct if they are duplicates; otherwise point it at itself",
        [u for u, p in html.items() if p["canonical"] not in (None, u)])
    add("medium", "Internal links go through a redirect", "Link straight to the final address",
        [u for u, p in pages.items() if p.get("location") and linked_from[u]])
    add("medium", "Redirect chains", "Redirect once, to the final page",
        [u for u, p in pages.items() if p.get("location") and pages.get(p["location"], {}).get("location")])
    for field, label in (("title", "title"), ("description", "meta description")):
        add("high" if field == "title" else "low", f"Missing {label}", f"Write a unique {label}", [u for u, p in index.items() if not p[field]])
        count = Counter(p[field] for p in index.values() if p[field])
        add("medium" if field == "title" else "low", f"Duplicate {label}", "Make each one specific to its page",
            [u for u, p in index.items() if count[p[field]] > 1])
    add("low", "Title over 65 characters, likely cut off in results", "Put the key words first", [u for u, p in index.items() if len(p["title"]) > 65])
    add("medium", "No H1", "Add one heading that states the topic", [u for u, p in index.items() if not any(p["h1"])])
    add("medium", "No mobile viewport tag", "Add the viewport meta tag", [u for u, p in index.items() if not p["viewport"]])
    add("medium", "Broken JSON-LD", "Fix the JSON syntax", [u for u, p in html.items() if p["jsonld_bad"]])
    add("medium", "Under 100 words in the served HTML", "Thin page, or content that needs JavaScript: check which", [u for u, p in index.items() if p["words"] < 100])
    add("low", "Images without an alt attribute", "Describe the image, or alt=\"\" if decorative", [u for u, p in html.items() if p["images_no_alt"]])
    add("low", "No lang attribute", "Set <html lang>", [u for u, p in html.items() if not p["lang"]])
    if not site.get("folder"):
        add("medium", "In the sitemap but no internal link found", "Link to it from a relevant page" + (" (crawl was cut short, so verify)" if site["left"] else ""),
            [u for u in in_map if u in index and u != site["start"] and not linked_from[u] - {u}])
        if not in_map:
            add("medium", "No readable sitemap", "Publish one and name it in robots.txt", [site["start"]])
        if site["start"].startswith("http://"):
            add("high", "Site is served without HTTPS", "Install a certificate and redirect", [site["start"]])
    return sorted(out, key=lambda f: LEVELS.index(f[0]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--folder")
    ap.add_argument("--max-pages", type=int, default=50)
    ap.add_argument("--wait", type=float, default=0.5, help="seconds between requests (default 0.5)")
    ap.add_argument("--json", metavar="FILE", help="also write every page and finding")
    a = ap.parse_args(argv)
    if bool(a.url) == bool(a.folder):
        ap.error("give a URL or --folder")
    if a.url and urllib.parse.urlsplit(a.url).scheme not in ("http", "https"):
        ap.error("the URL must start with http:// or https://")
    try:
        site = read_folder(a.folder) if a.folder else crawl(a.url, a.max_pages, a.wait)
    except OSError as exc:
        print(f"ERROR: could not audit: {exc}", file=sys.stderr)
        return 2
    found = findings(site)
    print(f"{site['start']}: {len(site['pages'])} addresses checked, {len(site['blocked'])} skipped for robots.txt"
          + (f", {site['left']} more found but not visited (raise --max-pages)" if site["left"] else ""))
    for level, problem, fix, urls in found:
        print(f"\n[{level.upper()}] {problem}: {len(urls)}\n  Fix: {fix}")
        for u in urls[:5]:
            print(f"  - {u}")
        if len(urls) > 5:
            print(f"  - and {len(urls) - 5} more")
    if not found:
        print("No problems found by these checks.")
    if a.json:
        Path(a.json).write_text(json.dumps({**site, "findings": [
            {"level": lv, "problem": p, "fix": f, "urls": u} for lv, p, f, u in found]}, indent=2, ensure_ascii=False), encoding="utf-8")
    return 1 if any(f[0] == "critical" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
