import json
import subprocess
import sys
import unittest
from datetime import date, timedelta
from decimal import Decimal

from helpers import ROOT, SKILLS, TempCase, load, script

S = "skills/business-os/scripts/"
sys.path.insert(0, str(SKILLS / "business-os/scripts"))
import approval_check  # noqa: E402
import brief  # noqa: E402
import cashflow  # noqa: E402
import common  # noqa: E402
import gate_hook  # noqa: E402

TODAY = date.today()


def day(n):
    return (TODAY + timedelta(days=n)).isoformat()


class Business(TempCase):
    def setUp(self):
        super().setUp()
        self.run_ok("init_business.py", "--name", "Test Studio", "--currency", "USD")
        self.root = self.tmp / "business"
        self.edit("business-state.json", business={"name": "Test Studio", "offer_summary": "x", "market": "y", "stage": "launched",
                                                   "currency": "USD"},
                  targets=[{"metric": "revenue", "target": 1000, "start": day(-10), "by": day(80)}],
                  offer={"packages": [{"name": "A", "price": 100, "currency": "USD", "excludes": ["z"]}]})

    def cmd(self, name, *args):
        return script(S + name, *args, cwd=self.tmp)

    def run_ok(self, name, *args):
        done = self.cmd(name, *args)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def edit(self, name, **changes):
        path = self.root / name
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(changes)
        path.write_text(json.dumps(data), encoding="utf-8")

    def gate(self, *args):
        done = self.cmd("approval_check.py", *args)
        verdict = done.stdout.split(":")[0]
        self.assertEqual(done.returncode, {"AUTO": 0, "ASK": 2, "NEVER": 3}[verdict], done.stdout)
        return verdict


class Gate(Business):
    def lane(self, **changes):
        self.edit("policy.json", lanes=[{"id": "blog", "action": "publish", "max_per_day": 1, "expires": day(5), **changes}])

    def test_default_is_locked(self):
        for args in (("spend", "--amount", "0.01", "--currency", "USD"), ("publish",), ("price_change",), ("unheard_of",),
                     ("send_email", "--to", "a@b.example")):
            self.assertEqual(self.gate("--action", *args), "ASK", args)

    def test_v1_bypasses_are_closed(self):
        self.lane()
        self.assertEqual(self.gate("--action", "outreach", "--lane", "blog", "--to", "a@b.example"), "ASK")
        for amount in ("-500", "0", "nan", "inf", "abc", "1.999"):
            self.assertEqual(self.gate("--action", "spend", f"--amount={amount}", "--currency", "USD"), "ASK", amount)
        for name in ("Spam", " SPAM ", "buy-reviews"):
            self.assertEqual(self.gate("--action", name), "NEVER")

    def test_missing_or_broken_policy_grants_nothing(self):
        for text in (None, "{bad", "[]", '{"currency":"USD","spend_auto_limit":true}'):
            path = self.root / "policy.json"
            path.unlink() if text is None else path.write_text(text)
            self.assertEqual(self.gate("--action", "spend", "--amount", "1", "--currency", "USD"), "ASK", text)

    def test_repeated_small_spends_hit_the_cap(self):
        self.edit("policy.json", spend_auto_limit=50, spend_auto_cap_30d=100)
        spend = ("--action", "spend", "--amount", "50", "--currency", "USD")
        self.assertEqual([self.gate(*spend) for _ in range(3)], ["AUTO", "AUTO", "ASK"])

    def test_cap_defaults_to_one_limit(self):
        self.edit("policy.json", spend_auto_limit=50)
        policy = json.loads((self.root / "policy.json").read_text())
        del policy["spend_auto_cap_30d"]
        (self.root / "policy.json").write_text(json.dumps(policy))
        spend = ("--action", "spend", "--amount", "30", "--currency", "USD")
        self.assertEqual([self.gate(*spend) for _ in range(2)], ["AUTO", "ASK"])

    def test_other_currency_asks(self):
        self.edit("policy.json", spend_auto_limit=50, spend_auto_cap_30d=100)
        self.assertEqual(self.gate("--action", "spend", "--amount", "5", "--currency", "EUR"), "ASK")
        self.assertEqual(self.gate("--action", "spend", "--amount", "5"), "ASK")

    def test_parallel_checks_cannot_share_the_last_slot(self):
        self.lane(max_per_day=3)
        jobs = [subprocess.Popen([sys.executable, str(ROOT / S / "approval_check.py"), "--action", "publish", "--lane", "blog"],
                                 cwd=self.tmp, stdout=subprocess.PIPE) for _ in range(8)]
        out = [j.communicate()[0].decode() for j in jobs]
        self.assertEqual(sum(o.startswith("AUTO") for o in out), 3)

    def test_lane_expires_and_dry_run_is_free(self):
        self.lane()
        lane = ("--action", "publish", "--lane", "blog")
        self.assertEqual([self.gate(*lane, "--dry-run"), self.gate(*lane, "--dry-run"), self.gate(*lane), self.gate(*lane)],
                         ["AUTO", "AUTO", "AUTO", "ASK"])
        self.lane(expires=day(-1), id="old")
        self.assertEqual(self.gate("--action", "publish", "--lane", "old"), "ASK")

    def test_message_lane_needs_listed_recipients(self):
        self.edit("policy.json", lanes=[{"id": "news", "action": "send_email", "max_per_day": 2, "expires": day(5), "audience_file": "list.txt"}])
        send = ("--action", "send_email", "--lane", "news", "--to")
        self.assertEqual(self.gate(*send, "a@b.example"), "ASK")
        (self.root / "list.txt").write_text("a@b.example\nc@d.example\n")
        self.assertEqual(self.gate(*send, "x@y.example"), "ASK")
        self.assertEqual(self.gate(*send, "A@B.example", "--to", "c@d.example"), "AUTO")
        self.assertEqual(self.gate(*send, "a@b.example"), "ASK")

    def test_do_not_contact_beats_everything(self):
        self.run_ok("pipeline.py", "dnc", "add", "Stop@Example.com")
        self.run_ok("pipeline.py", "dnc", "add", "@blocked.example")
        for to in ("stop@example.com", "mailto:STOP@example.com", "anyone@blocked.example"):
            self.assertEqual(self.gate("--action", "send_email", "--to", to), "NEVER", to)
        self.run_ok("pipeline.py", "dnc", "add", "+880 1711-000111")
        self.assertEqual(self.gate("--action", "send_dm", "--to", "01711000111"), "NEVER")
        self.assertEqual(self.gate("--action", "send_dm", "--to", "01711000112"), "ASK")

    def test_stop_file_and_stop_list(self):
        self.lane()
        self.edit("policy.json", stops=["blog"])
        self.assertEqual(self.gate("--action", "publish", "--lane", "blog"), "NEVER")
        (self.root / "STOP").touch()
        self.assertEqual(self.gate("--action", "spend", "--amount", "1", "--currency", "USD"), "NEVER")
        self.assertEqual(self.gate("--action", "draft"), "AUTO")

    def test_discount(self):
        self.edit("policy.json", max_discount_percent=10)
        self.assertEqual(self.gate("--action", "discount", "--amount", "11"), "NEVER")
        self.assertEqual(self.gate("--action", "discount", "--amount", "10"), "ASK")

    def test_approval_fits_one_exact_action_once(self):
        draft = self.tmp / "msg.txt"
        draft.write_text("hello")
        action = ("--action", "send_email", "--to", "a@b.example", "--file", draft)
        self.run_ok("approvals.py", "request", *action, "--summary", "reply")
        use = (*action, "--approval", "A-0001")
        self.assertEqual(self.gate(*use), "ASK")  # not granted yet
        self.run_ok("approvals.py", "grant", "A-0001", "--words", "yes")
        self.assertEqual(self.gate("--action", "send_email", "--to", "z@b.example", "--file", draft, "--approval", "A-0001"), "ASK")
        draft.write_text("hello, plus a new promise")
        self.assertEqual(self.gate(*use), "ASK")
        draft.write_text("hello")
        self.assertEqual([self.gate(*use), self.gate(*use)], ["AUTO", "ASK"])

    def test_approval_limits_the_amount(self):
        self.run_ok("approvals.py", "request", "--action", "spend", "--amount", "80", "--currency", "USD", "--summary", "ads")
        self.run_ok("approvals.py", "grant", "A-0001", "--words", "ok")
        use = ("--action", "spend", "--currency", "USD", "--approval", "A-0001", "--amount")
        self.assertEqual([self.gate(*use, "81"), self.gate(*use, "80")], ["ASK", "AUTO"])

    def test_edited_log_is_refused(self):
        self.gate("--action", "publish")
        self.gate("--action", "publish")
        log = self.root / "gate_log.jsonl"
        log.write_text(log.read_text().replace('"ASK"', '"AUTO"', 1))
        done = self.cmd("approval_check.py", "--action", "publish")
        self.assertNotEqual(done.returncode, 0)


class Hook(Business):
    def ask(self, tool, **tool_input):
        done = script(S + "gate_hook.py", stdin=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(self.tmp)}))
        return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] if done.stdout else None

    def test_outside_actions_reach_the_owner(self):
        for command in ("curl -X POST https://x.example -d a=1", "git push origin main", "npm publish", "cd a && git push",
                        "vercel --prod", "echo hi | mail -s x a@b.example", "python3 S/approvals.py grant A-0001 --words yes",
                        "echo '{}' > business/policy.json", "sed -i s/0/9/ business/policy.json", "rm business/STOP",
                        "python3 S/ledger.py summary\ngit push", "python3 S/ledger.py summary $(git push)",
                        "python3 -c 'open(\"business/ledger.jsonl\",\"w\")'"):
            self.assertEqual(self.ask("Bash", command=command), "ask", command)
        for tool in ("mcp__gmail__send_message", "mcp__cms__publishPost", "mcp__plugin_x_y__create_and_send_invoice", "mcp__drive__delete_file"):
            self.assertEqual(self.ask(tool), "ask", tool)

    def test_ordinary_work_is_left_alone(self):
        for command in ("ls -la", "curl https://example.com", "git status", "git commit -m 'push button copy'", "cat business/policy.json",
                        "python3 /a/skills/business-os/scripts/ledger.py summary", "python3 S/approval_check.py --action spend --amount 5"):
            self.assertIsNone(self.ask("Bash", command=command), command)
        for tool in ("mcp__gmail__search_threads", "mcp__gmail__create_draft", "mcp__shop__list_orders", "Read"):
            self.assertIsNone(self.ask(tool), tool)
        self.assertIsNone(self.ask("Write", file_path=str(self.tmp / "draft.md")))

    def test_files(self):
        self.assertEqual(self.ask("Write", file_path=str(self.root / "ledger.jsonl")), "deny")
        self.assertEqual(self.ask("Edit", file_path=str(self.root / "policy.json")), "ask")

    def test_stop_denies(self):
        (self.root / "STOP").touch()
        self.assertEqual(self.ask("mcp__gmail__send_message"), "deny")

    def test_allow_list_and_garbage(self):
        self.edit("policy.json", hook_allow_tools=["mcp__cms__publish_post"])
        self.assertIsNone(self.ask("mcp__cms__publish_post"))
        self.assertIn('"ask"', script(S + "gate_hook.py", stdin="not json").stdout)

    def test_silent_without_a_business(self):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(self.tmp.parent)})
        self.assertEqual(script(S + "gate_hook.py", stdin=event).stdout, "")


class Money(Business):
    def test_bad_entries_are_refused(self):
        add = ("ledger.py", "add", "--type", "income", "--category", "sales")
        for extra in (("--amount", "nan", "--currency", "USD"), ("--amount=-5", "--currency", "USD"), ("--amount", "0.001", "--currency", "USD"),
                      ("--amount", "5", "--currency", "dollars"), ("--amount", "5", "--currency", "USD", "--date", "soon"),
                      ("--amount", "5", "--currency", "USD", "--date", day(2))):
            self.assertEqual(self.cmd(*add, *extra).returncode, 1, extra)
        self.assertFalse((self.root / "ledger.jsonl").exists())

    def test_parallel_adds_all_survive(self):
        jobs = [subprocess.Popen([sys.executable, str(ROOT / S / "ledger.py"), "add", "--type", "income", "--amount", "1", "--currency", "USD",
                                  "--category", "sales", "--note", str(n)], cwd=self.tmp, stdout=subprocess.DEVNULL) for n in range(12)]
        self.assertEqual([j.wait() for j in jobs], [0] * 12)
        self.assertIn("12 entries intact", self.run_ok("ledger.py", "verify"))

    def test_tampering_duplicates_reversal(self):
        add = ("ledger.py", "add", "--type", "income", "--amount", "100", "--currency", "USD", "--category", "sales")
        self.run_ok(*add)
        self.assertEqual(self.cmd(*add).returncode, 1)
        self.run_ok("ledger.py", "add", "--type", "expense", "--amount", "0.10", "--currency", "USD", "--category", "fees")
        self.run_ok("ledger.py", "add", "--type", "expense", "--amount", "0.20", "--currency", "USD", "--category", "fees")
        self.run_ok("ledger.py", "add", "--type", "income", "--amount", "9000", "--currency", "BDT", "--category", "sales")
        self.assertIn("99.70", self.run_ok("ledger.py", "summary"))
        self.run_ok("ledger.py", "reverse", "L-0001", "--note", "mistake")
        self.assertEqual(self.cmd("ledger.py", "reverse", "L-0001", "--note", "again").returncode, 1)
        self.assertIn("-0.30", self.run_ok("ledger.py", "summary"))
        path = self.root / "ledger.jsonl"
        path.write_text(path.read_text().replace('"100.00"', '"999.00"', 1))
        self.assertEqual(self.cmd("ledger.py", "verify").returncode, 1)

    def test_invoice_to_ledger_to_bank(self):
        self.run_ok("invoices.py", "create", "--client", "Ada <b>", "--amount", "300", "--currency", "USD", "--issued", day(-40), "--due", day(-10), "--for", "Site")
        self.assertIn("10d late", self.run_ok("invoices.py", "aging"))
        self.assertEqual(self.cmd("invoices.py", "pay", "INV-0001", "--amount", "301").returncode, 1)
        self.run_ok("invoices.py", "pay", "INV-0001", "--amount", "100", "--date", day(-1))
        bank = self.tmp / "bank.csv"
        bank.write_text(f"date,amount,text\n{day(0)},100.00,ADA\n")
        self.run_ok("ledger.py", "reconcile", bank, "--currency", "USD")
        bank.write_text(f"date,amount,text\n{day(0)},100.00,ADA\n{day(0)},-12.00,HOSTING\n")
        done = self.cmd("ledger.py", "reconcile", bank, "--currency", "USD")
        self.assertEqual(done.returncode, 1)
        self.assertIn("HOSTING", done.stdout)
        self.run_ok("invoices.py", "render", "INV-0001", "--out", self.tmp / "i.html")
        page = (self.tmp / "i.html").read_text(encoding="utf-8")
        self.assertIn("Ada &lt;b&gt;", page)
        self.assertIn("200.00", page)

    def test_export_defuses_formulas(self):
        self.run_ok("ledger.py", "add", "--type", "income", "--amount", "5", "--currency", "USD", "--category", "sales", "--note", "=HYPERLINK(1)")
        self.run_ok("ledger.py", "export", "--out", self.tmp / "l.csv")
        self.assertIn("'=HYPERLINK", (self.tmp / "l.csv").read_text())

    def test_cash_forecast(self):
        self.edit("business-state.json", recurring=[{"name": "Rent", "type": "expense", "amount": 100, "currency": "USD", "every": "weekly", "next": day(0)}])
        rows, _ = cashflow.forecast(self.root, Decimal(250), "USD", TODAY, 4)
        self.assertEqual([r["cash"] for r in rows], [150, 50, -50, -150])
        self.assertEqual(self.cmd("cashflow.py", "--cash", "250", "--currency", "USD").returncode, 1)
        ends = [d.isoformat() for d in cashflow.occurrences(date(2027, 1, 31), "monthly", date(2027, 4, 30))]
        self.assertEqual(ends, ["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30"])

    def test_pricing(self):
        out = self.run_ok("pricing.py", "--price", "100", "--variable", "40", "--target-margin", "50", "--fixed-monthly", "600")
        for text in ("60.00", "Price floor       80.00", "Largest discount  20.0%", "Break-even        10 sales"):
            self.assertIn(text, out)
        self.assertIn("never", self.run_ok("pricing.py", "--price", "10", "--variable", "40", "--fixed-monthly", "5"))


class Sales(Business):
    ADD = ("pipeline.py", "add", "--name", "D", "--source", "site", "--problem", "p", "--contact")

    def backdate(self, days):
        deals = json.loads((self.root / "pipeline.json").read_text())
        for t in deals[0]["touches"]:
            t["date"] = (date.fromisoformat(t["date"]) - timedelta(days=days)).isoformat()
        (self.root / "pipeline.json").write_text(json.dumps(deals))

    def test_follow_up_limits(self):
        self.run_ok(*self.ADD, "a@b.example")
        self.assertEqual(self.cmd(*self.ADD, "A@b.example").returncode, 1)
        sent = ("pipeline.py", "touch", "P-0001", "--outcome", "sent")
        self.run_ok(*sent)
        self.assertEqual(self.cmd(*sent).returncode, 1)  # too soon
        for _ in range(2):
            self.backdate(3)
            self.run_ok(*sent)
        self.backdate(30)
        self.assertEqual(self.cmd(*sent).returncode, 1)  # 1 + 2 is the limit
        self.assertIn("Nothing due", self.run_ok("pipeline.py", "due"))

    def test_a_no_is_permanent(self):
        self.run_ok(*self.ADD, "a@b.example")
        self.run_ok("pipeline.py", "touch", "P-0001", "--outcome", "no")
        self.assertEqual(self.cmd("pipeline.py", "dnc", "check", "a@b.example").returncode, 3)
        self.assertEqual(self.gate("--action", "outreach", "--to", "a@b.example"), "NEVER")
        self.assertIn("too few", self.run_ok("pipeline.py", "stats"))


class Records(Business):
    def test_valid_then_invalid(self):
        self.run_ok("validate_state.py", "--strict")
        bad = ({"business": []}, {"targets": [{"metric": "x", "target": "lots"}]}, {"policy": {"spend_auto_limit": 5}},
               {"log": [{"note": "password is hunter2"}]}, {"kpis": [{"metric": "m", "value": 1, "date": "soon", "source": "s"}]},
               {"projects": ["x"]}, {"notes": {"api_key": "abc"}})
        original = (self.root / "business-state.json").read_text()
        for change in bad:
            self.edit("business-state.json", **change)
            self.assertEqual(self.cmd("validate_state.py").returncode, 1, change)
            self.assertEqual(self.cmd("brief.py", "--weekly").returncode, 0, change)  # still reports
            (self.root / "business-state.json").write_text(original)
        self.edit("business-state.json", design_tokens={"token": "blue"})
        self.run_ok("validate_state.py")

    def test_brief_orders_and_measures(self):
        self.edit("business-state.json", projects=[{"client": "Acme", "stage": "production", "deadline": day(-1)}],
                  watchlist=[{"item": "Domain", "date": day(20)}])
        self.run_ok("invoices.py", "create", "--client", "Late Co", "--amount", "50", "--currency", "USD", "--issued", day(-20), "--due", day(-8), "--for", "x")
        self.run_ok("ledger.py", "add", "--type", "income", "--amount", "500", "--currency", "USD", "--category", "sales")
        found, ctx = brief.gather(self.root, TODAY)
        self.assertEqual([f[1] for f in found], ["delivery", "money", "renewal"])
        self.assertEqual(ctx["targets"][0]["status"], "on pace")
        self.assertIn("500.00 of 1,000", self.run_ok("brief.py", "--weekly"))
        json.loads(self.run_ok("brief.py", "--json"))

    def test_unknown_is_said(self):
        self.edit("business-state.json", targets=[{"metric": "subscribers", "target": 5, "start": day(-1), "by": day(9)}])
        self.assertIn("never measured", self.run_ok("brief.py"))

    def test_init_never_overwrites(self):
        self.assertEqual(self.cmd("init_business.py", "--name", "x").returncode, 1)


if __name__ == "__main__":
    unittest.main()
