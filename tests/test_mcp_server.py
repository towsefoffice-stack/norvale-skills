"""Offline tests: the server talks to a small site on this machine instead of the internet."""
import gzip
import http.server
import json
import os
import subprocess
import sys
import threading
import unittest
import urllib.request
from unittest import mock

from helpers import ROOT, TempCase, load

server = load("mcp/server.py", "norvale_server")
MODERN = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}


class Site(http.server.BaseHTTPRequestHandler):
    pages = {}

    def do_GET(self):
        status, headers, body = self.pages.get(self.path, (404, {}, b"gone"))
        if self.command == "HEAD" and self.path == "/nohead":
            status = 405
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


HTML = {"Content-Type": "text/html; charset=utf-8"}


def rpc(*messages, raw=None):
    text = raw if raw is not None else "".join(json.dumps(m) + "\n" for m in messages)
    done = subprocess.run([sys.executable, str(ROOT / "mcp/server.py")], input=text.encode(), capture_output=True, timeout=30)
    return [json.loads(x) for x in done.stdout.splitlines()]


class Protocol(unittest.TestCase):
    def test_older_clients(self):
        out = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                  {"jsonrpc": "2.0", "method": "notifications/initialized"},
                  {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "ping"})
        self.assertEqual([m["id"] for m in out], [1, 2, 3])
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(out[1]["result"]["tools"]), 10)
        self.assertNotIn("resultType", out[1]["result"])

    def test_unknown_version_gets_a_real_one(self):
        out = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-banana"}})
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-11-25")

    def test_current_clients(self):
        out = rpc({"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": MODERN},
                  {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": MODERN},
                  {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": "1900-01-01"}}})
        self.assertIn("2026-07-28", out[0]["result"]["supportedVersions"])
        for m in out[:2]:
            self.assertEqual(m["result"]["resultType"], "complete")
            self.assertIn("ttlMs", m["result"])
        self.assertEqual(out[2]["error"]["code"], -32022)
        self.assertIn("2026-07-28", out[2]["error"]["data"]["supported"])

    def test_bad_messages_are_answered(self):
        out = rpc(raw='{oops\n[]\n"x"\n{"jsonrpc":"2.0","id":7,"method":"tools/call","params":["x"]}\n'
                      '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"nope"}}\n{"jsonrpc":"2.0","id":9,"method":"zzz"}\n')
        self.assertEqual([m["error"]["code"] for m in out], [-32700, -32600, -32600, -32602, -32602, -32601])

    def test_bad_arguments_are_errors_not_crashes(self):
        for name, args in (("fetch_page", {}), ("fetch_page", {"url": 5}), ("web_search", {"query": "x", "max_results": "many"}),
                           ("currency_convert", {"amount": float("nan"), "from": "USD", "to": "BDT"}), ("country_data", {"country": "../x"}),
                           ("domain_info", {"domain": "not a domain"}), ("wikipedia_summary", {"topic": "x", "lang": "en/evil"})):
            body, failed = server.call_tool(name, args)
            self.assertTrue(failed, name)
            self.assertNotIn("internal error", body["error"], name)


class Safety(unittest.TestCase):
    def test_private_addresses_are_blocked(self):
        for host in ("127.0.0.1", "10.0.0.1", "192.168.1.1", "169.254.169.254", "100.100.100.200", "2130706433", "0.0.0.0", "localhost",
                     "[::1]", "[::]", "[::ffff:127.0.0.1]", "[::ffff:10.0.0.1]", "[fd00::1]", "[2002:7f00:1::]", "[64:ff9b::7f00:1]", "x.internal"):
            with self.assertRaises(server.ToolError, msg=host), mock.patch.object(server, "uses_proxy", return_value=False):
                server.check_url(f"http://{host}/")

    def test_other_schemes_and_logins(self):
        for url in ("file:///etc/passwd", "ftp://example.com", "http://user:pw@example.com", "//example.com", "http://[bad", "example.com"):
            with self.assertRaises(server.ToolError, msg=url):
                server.check_url(url)

    def test_the_connection_checks_the_address_again(self):
        """A name that answered with a public address first and a private one later."""
        private = [(2, 1, 6, "", ("127.0.0.1", 80))]
        with mock.patch.object(server.socket, "getaddrinfo", return_value=private), self.assertRaises(server.ToolError):
            server.SafeHTTP("rebind.example", 80, timeout=1).connect()


class Tools(TempCase):
    """Runs with the local address allowed, so the rest of the network path is real."""

    @classmethod
    def setUpClass(cls):
        cls.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.http.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def setUp(self):
        super().setUp()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), server.SafeHTTPHandler, server.SafeHTTPSHandler, server.NoRedirect)
        for p in (mock.patch.object(server, "BLOCKED", [n for n in server.BLOCKED if str(n) != "127.0.0.0/8"]),
                  mock.patch.object(server, "OPENER", opener), mock.patch.object(server, "uses_proxy", return_value=False),
                  mock.patch.object(server.time, "sleep"), mock.patch.dict(os.environ, {"NORVALE_DATA_DIR": str(self.tmp)})):
            p.start()
            self.addCleanup(p.stop)
        server._cache.clear()
        Site.pages.clear()

    def call(self, name, **args):
        return server.call_tool(name, args)

    def test_page_text_and_dates(self):
        Site.pages["/p"] = (200, HTML, "<!doctype html><title>Plans</title><meta property='article:modified_time' content='2026-12-01'>"
                                       "<script>var x='<p>no</p>'</script><h1>মূল্য</h1><table><tr><td>Pro<td>$20/mo</table>".encode())
        body, failed = self.call("fetch_page", url=self.base + "/p")
        self.assertFalse(failed, body)
        self.assertEqual((body["title"], body["dates"]["modified"]), ("Plans", "2026-12-01"))
        self.assertIn("মূল্য", body["text"])
        self.assertIn("$20/mo", body["text"])
        self.assertNotIn("no", body["text"].split())

    def test_gzip_paging_binary_and_errors(self):
        Site.pages["/z"] = (200, {**HTML, "Content-Encoding": "gzip"}, gzip.compress(b"<p>" + b"word " * 400))
        first, _ = self.call("fetch_page", url=self.base + "/z", max_chars=500)
        self.assertEqual(first["next_start"], 500)
        Site.pages["/f.pdf"] = (200, {"Content-Type": "application/pdf"}, b"%PDF-1.7 \x00\x01")
        self.assertIn("not a readable page", self.call("fetch_page", url=self.base + "/f.pdf")[0]["error"])
        Site.pages["/no"] = (403, HTML, b"")
        self.assertIn("refuses", self.call("fetch_page", url=self.base + "/no")[0]["fallback"])

    def test_links(self):
        Site.pages.update({"/a": (301, {"Location": "/nohead"}, b""), "/nohead": (200, HTML, b"ok"), "/loop": (302, {"Location": "/loop"}, b""),
                           "/evil": (302, {"Location": "http://10.0.0.1/"}, b""), "/deny": (403, {}, b"")})
        body, _ = self.call("check_url", url=self.base + "/a")
        self.assertEqual((body["state"], len(body["chain"])), ("live", 2))
        self.assertEqual(self.call("check_url", url=self.base + "/gone")[0]["state"], "dead")
        self.assertEqual(self.call("check_url", url=self.base + "/deny")[0]["state"], "blocked")
        self.assertIn("redirects", self.call("check_url", url=self.base + "/loop")[0]["error"])
        self.assertIn("blocked", self.call("check_url", url=self.base + "/evil")[0]["error"])

    def test_watch_page_reports_a_price_change(self):
        Site.pages["/w"] = (200, HTML, b"<p>Pro $20</p><p>Team $50</p>")
        self.assertTrue(self.call("watch_page", url=self.base + "/w")[0]["first_visit"])
        self.assertFalse(self.call("watch_page", url=self.base + "/w")[0]["changed"])
        Site.pages["/w"] = (200, HTML, b"<p>Pro $25</p><p>Team $50</p>")
        body, _ = self.call("watch_page", url=self.base + "/w")
        self.assertEqual((body["prices_added"], body["prices_removed"]), (["$25"], ["$20"]))
        Site.pages["/w"] = (200, HTML, b"<script>app()</script>")
        self.assertTrue(self.call("watch_page", url=self.base + "/w")[1])  # an empty page must not replace the snapshot
        Site.pages["/w"] = (200, HTML, b"<p>Pro $25</p><p>Team $50</p>")
        self.assertFalse(self.call("watch_page", url=self.base + "/w")[0]["changed"])

    def answers(self, *replies):
        return mock.patch.object(server, "fetch_json", side_effect=list(replies))

    def test_currency_falls_back(self):
        with self.answers(server.ToolError("down"), {"base": "USD", "date": "2026-12-18", "rates": {"EUR": 0.9}}):
            body, failed = self.call("currency_convert", amount=10, **{"from": "usd", "to": "EUR"})
        self.assertEqual((failed, body["source"], body["converted"], body["rate_date"]), (False, "frankfurter.dev", 9.0, "2026-12-18"))
        with self.answers({"rates": {}}, {"rates": {}}):
            self.assertTrue(self.call("currency_convert", amount=1, **{"from": "USD", "to": "XXX"})[1])

    def test_country_data_takes_newest_known_year(self):
        rows = [{"date": "2025", "value": None}, {"date": "2023", "value": 7}, {"date": "2024", "value": 8}]
        with self.answers([{"page": 1}, rows]):
            body, _ = self.call("country_data", country="bd", indicators=["population"])
        self.assertEqual((body["data"]["population"]["value"], body["data"]["population"]["year"]), (8, "2024"))
        with self.answers([{"message": [{"id": "120"}]}]):
            self.assertTrue(self.call("country_data", country="zz", indicators=["population"])[1])

    def test_search_reports_failure(self):
        page = server.Reply("u", 200, {"Content-Type": "text/html"}, b"<h2 class=\"result__title\"><a class=\"result__a\" "
                            b"href=\"//duckduckgo.com/l/?uddg=https%3A%2F%2Fa.example%2Fx\">A <b>title</b></a></h2><a class=\"result__snippet\">text</a>", [])
        with mock.patch.object(server, "fetch", return_value=page):
            body, _ = self.call("web_search", query="q")
        self.assertEqual(body["results"], [{"title": "A title", "url": "https://a.example/x", "snippet": "text"}])
        with mock.patch.object(server, "fetch", return_value=server.Reply("u", 200, {}, b"challenge", [])):
            body, failed = self.call("web_search", query="q")
        self.assertTrue(failed)
        self.assertIn("Do not answer from memory", body["fallback"])


if __name__ == "__main__":
    unittest.main()
