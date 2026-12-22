#!/usr/bin/env python3
"""Call every tool once against the real internet and report what works today.

  python3 mcp/live_check.py

Offline tests live in tests/. This one depends on other people's servers:
search and trends may be refused, and that is reported, not hidden.
Exit: 0 the dependable tools work, 1 one of them does not.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

CALLS = (  # (tool, arguments, may be refused by the provider)
    ("fetch_page", {"url": "https://example.com"}, False),
    ("check_url", {"url": "https://example.com"}, False),
    ("watch_page", {"url": "https://example.com"}, False),
    ("currency_convert", {"amount": 100, "from": "USD", "to": "BDT"}, False),
    ("country_data", {"country": "BD", "indicators": ["population"]}, False),
    ("domain_info", {"domain": "example.com"}, False),
    ("wikipedia_summary", {"topic": "Dhaka"}, False),
    ("search_suggest", {"seed": "invoice template"}, True),
    ("web_search", {"query": "small business invoice template", "max_results": 3}, True),
    ("google_trends", {"keyword": "invoice template"}, True),
)


def main():
    lines = [json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": t, "arguments": a}})
             for i, (t, a, _r) in enumerate(CALLS)]
    with tempfile.TemporaryDirectory() as folder:

        done = subprocess.run([sys.executable, str(Path(__file__).with_name("server.py"))], input="\n".join(lines) + "\n",
                              capture_output=True, text=True, encoding="utf-8", timeout=600, env={**os.environ, "NORVALE_DATA_DIR": folder})
    failed = 0
    for line, (name, _a, may_refuse) in zip(done.stdout.splitlines(), CALLS):
        result = json.loads(line)["result"]
        body = json.loads(result["content"][0]["text"])
        word = "OK" if not result["isError"] else "REFUSED" if may_refuse else "FAIL"
        failed += word == "FAIL"
        print(f"{word:<8}{name:<20}{body.get('error') or body['source']}")
    return 1 if failed or len(done.stdout.splitlines()) != len(CALLS) else 0


if __name__ == "__main__":
    sys.exit(main())
