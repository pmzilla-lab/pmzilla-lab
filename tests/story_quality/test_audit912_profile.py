"""Audit R-912, second pass, N-5: a link to a profile page outside Jira (/people/) loses its label. Invented names.

    bash tests/run_all.sh story_quality </dev/null
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import story_quality_scrub as scrub  # noqa: E402

ADDRESS = "https://exemple.zz/wiki/people/712020abc?ref=x"


class ProfilePage(unittest.TestCase):
    def setUp(self):
        self.cleaner = scrub.Nettoyeur(["zzname"])

    def test_wiki_markup(self):
        for markup in (f"[Prenom Autre|{ADDRESS}]", f"[Prenom Autre|{ADDRESS}|smart-link]"):
            with self.subTest(markup=markup):
                self.assertEqual(self.cleaner.nettoyer(f"see {markup} now"), ("see [person] now", 1))

    def test_rich_text_link_and_card(self):
        for node in ({"type": "text", "text": "Prenom Autre", "marks": [{"type": "link", "attrs": {"href": ADDRESS}}]},
                     {"type": "inlineCard", "attrs": {"url": ADDRESS}}):
            with self.subTest(node=node["type"]):
                document = {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [node]}]}
                self.assertEqual(self.cleaner.nettoyer(document), ("[person]", 1))


if __name__ == "__main__":
    unittest.main()
