import http.server
import json
import sys
import threading
import unittest
import unittest.mock
from datetime import date, timedelta

from helpers import ROOT, SKILLS, TempCase, load, script
from test_mcp_server import HTML, Site

experiment = load("skills/marketing-os/scripts/experiment.py")
contrast = load("skills/design-review/scripts/contrast.py")
edit = load("skills/humanizer-plus/scripts/check_edit.py")
audit = load("skills/seo-audit-pro/scripts/site_audit.py")
MRE = "skills/market-research-engine/"


def ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


class Research(TempCase):
    def ledger(self, **changes):
        claim = {"id": "C1", "claim": "p", "claim_type": "price", "confidence": "verified", "accessed": ago(1), "source_url": "https://e.example",
                 "publisher": "E", "source_tier": 1, "value": 20, "currency": "USD", "evidence_quote": "Pro plan $20", **changes.pop("claim", {})}
        doc = {"schema_version": "2.1.0", "question": "q", "mode": ["pricing"], "as_of": ago(1), "operating_tier": "T1-full-web", "claims": [claim],
               "unknowns": [], "verdict": {"action": "a", "evidence_claim_ids": ["C1"], "biggest_unknown": "u", "cheapest_test": "t"}, **changes}
        path = self.tmp / "l.json"
        path.write_text(json.dumps(doc))
        return path

    def check(self, *args, **changes):
        return script(MRE + "scripts/validate_ledger.py", self.ledger(**changes), *args).returncode

    def test_ledger_rules(self):
        self.assertEqual(self.check("--strict"), 0)
        self.assertEqual(self.check(claims=[]), 1)
        self.assertEqual(self.check(claim={"accessed": ago(200)}, as_of=ago(200)), 1)  # old report, checked today
        self.assertEqual(self.check(claim={"confidence": "estimated", "derivation": "guess"}), 1)
        self.assertEqual(self.check(claim={"confidence": "estimated", "derivation": "a x b", "assumptions": ["a"]}), 1)  # verdict on estimates only
        self.assertEqual(self.check(operating_tier="T3-offline"), 1)
        self.assertEqual(self.check(claim={"evidence_quote": "$20"}), 1)

    def test_bundled_examples(self):
        ex = MRE + "references/examples/"
        self.assertEqual(script(MRE + "scripts/validate_ledger.py", ROOT / ex / "sample-ledger.json", "--as-of", "2026-12-22").returncode, 0)
        self.assertEqual(script(MRE + "scripts/validate_ledger.py", ROOT / ex / "invalid-ledger.json").returncode, 1)
        self.assertIn("TEST", script(MRE + "scripts/score_opportunity.py", ROOT / ex / "opportunity.json").stdout)
        self.assertIn("TAM", script(MRE + "scripts/market_math.py", ROOT / ex / "market-math.json").stdout)

    def test_scores_without_evidence_are_capped(self):
        out = script(MRE + "scripts/score_opportunity.py", "-", "--json", stdin='{"scores":{"demand":5,"competition":5,"margin":5,"speed":5}}')
        self.assertEqual((json.loads(out.stdout)["total"], json.loads(out.stdout)["verdict"]), (8, "PARK"))

    def test_sensitivity_looks_past_tam(self):
        spec = '{"tam":{"buyers":[10,20],"annual_spend_each":[1,2]},"sam":{"share_of_tam":0.5},"som":{"share_of_sam":[0.01,0.5]}}'
        self.assertIn("SOM share (x50.0", script(MRE + "scripts/market_math.py", "-", stdin=spec).stdout)
        self.assertEqual(script(MRE + "scripts/market_math.py", "-", stdin='{"total_market_size":5e10,"capture_percent":1}').returncode, 2)


class Local(TempCase):
    @classmethod
    def setUpClass(cls):
        cls.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.http.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def test_sources_must_contain_the_evidence(self):
        Site.pages.clear()
        Site.pages.update({"/p": (200, HTML, b"<script>999</script><p>Pro <b>plan</b>: $1,200 a year</p>"), "/no": (403, {}, b"")})

        def run(url, **claim):
            path = self.tmp / "l.json"
            path.write_text(json.dumps([{"id": "C1", "source_url": url, **claim}]))
            return script(MRE + "scripts/check_sources.py", path, env={"no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"})
        page = self.base + "/p"
        self.assertEqual(run(page, evidence_quote="Pro plan $1,200 a year").returncode, 0)
        self.assertEqual(run(page, value=1200).returncode, 0)
        self.assertEqual(run(page, evidence_quote="Pro plan $900 a year").returncode, 1)
        self.assertEqual(run(page, value=999).returncode, 1)
        self.assertEqual(run(self.base + "/gone").returncode, 1)
        self.assertEqual(run(self.base + "/no").returncode, 0)
        self.assertEqual(run("http://127.0.0.1:9/").returncode, 3)

    def test_site_audit(self):
        def page(title, links="", head=""):
            body = "".join(f'<a href="{x}">x</a>' for x in links.split())
            return 200, HTML, f'<html lang="en"><title>{title}</title><meta name="viewport" content="x">{head}<h1>H</h1>{body}{"word " * 120}'.encode()
        Site.pages.clear()
        Site.pages.update({
            "/": page("Home", "/a /b /old /missing /private/x https://other.example/"), "/a": page("Same"), "/b": page("Same", head="<script type='application/ld+json'>{bad</script>"),
            "/old": (301, {"Location": "/a"}, b""), "/hidden": page("Hidden", head='<meta name="robots" content="noindex">'), "/lonely": page("Lonely"),
            "/robots.txt": (200, {"Content-Type": "text/plain"}, f"User-agent: *\nDisallow: /private\nSitemap: {self.base}/map.xml".encode()),
            "/map.xml": (200, {"Content-Type": "text/xml"}, ("<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>" + "".join(
                f"<url><loc>{self.base}{u}</loc></url>" for u in ("/", "/hidden", "/lonely")) + "</urlset>").encode())})
        with unittest.mock.patch.object(audit, "OPENER", audit.urllib.request.build_opener(audit.urllib.request.ProxyHandler({}), audit.NoRedirect)):
            site = audit.crawl(self.base, 50, 0)
        got = {p: [u.replace(self.base, "") for u in urls] for _l, p, _f, urls in audit.findings(site)}
        self.assertEqual(got["Broken internal links"], ["/missing"])
        self.assertEqual(got["Duplicate title"], ["/a", "/b"])
        self.assertEqual(got["Internal links go through a redirect"], ["/old"])
        self.assertEqual(got["Broken JSON-LD"], ["/b"])
        self.assertEqual(got["Sitemap lists pages that redirect, fail or are noindex"], ["/hidden"])
        self.assertEqual(got["In the sitemap but no internal link found"], ["/lonely"])
        self.assertEqual([u.replace(self.base, "") for u in site["blocked"]], ["/private/x"])

    def test_audit_folder(self):
        (self.tmp / "index.html").write_text('<title>Hi</title><a href="about.html">a</a><a href="nope.html">n</a><a href="s.css">c</a>')
        (self.tmp / "about.html").write_text('<title>About</title><meta name="robots" content="noindex">')
        (self.tmp / "s.css").write_text("")
        done = script("skills/seo-audit-pro/scripts/site_audit.py", "--folder", self.tmp)
        self.assertIn("nope.html", done.stdout)
        self.assertNotIn("s.css", done.stdout)


class Checks(TempCase):
    def test_experiment_maths(self):
        self.assertAlmostEqual(experiment.sample_size(0.03, 0.2), 13914, delta=20)  # textbook two-proportion formula
        self.assertAlmostEqual(experiment.chance_of_this_few(0, 3), 0.0498, places=3)
        exp = "skills/marketing-os/scripts/experiment.py"
        self.assertIn("TOO EARLY", script(exp, "read", "--a", "3/100", "--b", "9/100", "--planned", "5000").stdout)
        self.assertIn("INVALID", script(exp, "read", "--a", "30/1000", "--b", "30/2000", "--planned", "900").stdout)
        self.assertIn("B WINS", script(exp, "read", "--a", "310/14000", "--b", "402/14010", "--planned", "13914").stdout)
        self.assertEqual(script(exp, "ads", "--spend", "nan", "--conversions", "0", "--target-cpa", "5").returncode, 2)

    def test_contrast(self):
        self.assertAlmostEqual(contrast.ratio((0, 0, 0), (255, 255, 255)), 21, places=5)
        self.assertGreater(contrast.ratio((0x76,) * 3, (255,) * 3), 4.5)
        self.assertLess(contrast.ratio((0x77,) * 3, (255,) * 3), 4.5)
        fixed = contrast.parse(contrast.suggest(contrast.parse("#9aa"), (255, 255, 255)))
        self.assertGreaterEqual(contrast.ratio(fixed, (255, 255, 255)), 4.5)
        pairs = list(contrast.scan(":root{--t:#777} .a{color:var(--t);background:#fff} .b{color:red}"))
        self.assertEqual([p[0] for p in pairs], [".a"])

    def test_edit_keeps_facts(self):
        a = 'Acme Dental served 1,200 patients, up 40%, for $99. "We were surprised," said Dr Karim. See https://a.example/x.'
        self.assertEqual(edit.facts(a), edit.facts(a.replace("served", "treated").replace("1,200", "1200")))
        self.assertIn("40%", edit.facts(a) - edit.facts(a.replace("40%", "45%")))
        self.assertEqual(edit.facts("দাম ৫০০ টাকা"), {"500"})
        self.assertIn("leverage", edit.tells("We leverage tools."))

    def test_skill_validator(self):
        folder = self.tmp / "bad-skill"
        folder.mkdir()
        (folder / "SKILL.md").write_text("---\nname: other\ndescription: short\n---\n[x](../../y.md)")
        (folder / "a.py").write_text("import requests")
        out = script("skills/skill-forge/scripts/validate.py", self.tmp)
        self.assertEqual(out.returncode, 1)
        expected = ["name must match", "characters; needs", "broken link"]
        if sys.version_info >= (3, 10):  # the list of standard modules is new in 3.10
            expected.append("imports requests")
        for text in expected:
            self.assertIn(text, out.stdout)
        self.assertEqual(script("skills/skill-forge/scripts/validate.py", self.tmp / "nothing").returncode, 1)
        self.assertEqual(script("skills/skill-forge/scripts/validate.py", SKILLS).returncode, 0)


if __name__ == "__main__":
    unittest.main()
