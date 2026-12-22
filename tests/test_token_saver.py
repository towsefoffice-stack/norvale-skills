import unittest

from helpers import SKILLS, TempCase, load, script

packer = load("skills/token-saver/scripts/context_pack.py")
PACK = "skills/token-saver/scripts/context_pack.py"
QUESTIONS = (  # question, text a right answer needs
    ("how long before a price claim expires", "| price | 30 days |"),
    ("which address blocks a whole company from contact", "@company.com"),
    ("when can an ad be stopped after no sales", "about 5%"),
    ("minimum touch target size", "44px"),
    ("how is a wrong ledger entry corrected", "ledger.py reverse"),
    ("retention of prospect personal data", "purge prospect rows"),
    ("positions worth improving first for ranking", "4 to 15"),
    ("maximum length of a skill description", "1,024"),
)


class Pack(TempCase):
    def test_pack_contains_the_answer(self):
        missed = []
        for question, answer in QUESTIONS:
            text, stats = packer.pack(SKILLS, question, 4000)
            self.assertLessEqual(stats["used"], 4000)
            if answer not in text:
                missed.append(question)
        self.assertLessEqual(len(missed), 1, missed)

    def test_nonsense_finds_nothing(self):
        self.assertEqual(script(PACK, SKILLS, "--query", "walrus xylophone nebula").returncode, 1)

    def test_secrets_stay_out(self):
        (self.tmp / ".env").write_text("STRIPE=abc123secretvalue")
        (self.tmp / "notes.md").write_text("stripe key is sk_live_abcdefgh12345678 and postgres://bob:hunter2pw@db/x")
        out = script(PACK, self.tmp, "--query", "stripe key postgres")
        self.assertIn("[MASKED]", out.stdout)
        for secret in ("sk_live", "hunter2pw", "abc123secretvalue"):
            self.assertNotIn(secret, out.stdout)

    def test_other_alphabets(self):
        (self.tmp / "a.md").write_text("ফেরত নীতি: ১৪ দিনের মধ্যে", encoding="utf-8")
        self.assertIn("১৪", script(PACK, self.tmp, "--query", "ফেরত নীতি").stdout)


if __name__ == "__main__":
    unittest.main()
