"""
Audit R-912, I-7 : l'adresse d'une carte qui porte un nom listé, sous une autre écriture, ne reste pas dans le texte nettoyé.
Données inventées.

    bash tests/run_all.sh story_quality </dev/null
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import story_quality_scrub as scrub  # noqa: E402

NAMES = ["Zoé Zzquarante"]
ADDRESSES = ("https://exemple.zz/wiki/zoé-zzquarante", "https://exemple.zz/wiki/zoe.zzquarante",
             "https://exemple.zz/wiki/Zoe+Zzquarante", "https://exemple.zz/wiki/Zo%C3%A9%20Zzquarante")


class CardAddress(unittest.TestCase):
    def test_card_address_is_replaced_by_a_marker(self):
        cleaner = scrub.Nettoyeur(NAMES)
        for address in ADDRESSES:
            for kind in ("inlineCard", "blockCard", "embedCard"):
                with self.subTest(address=address, kind=kind):
                    document = {"type": "doc", "version": 1, "content": [
                        {"type": "paragraph", "content": [{"type": kind, "attrs": {"url": address}}]}]}
                    text, count = cleaner.nettoyer(document)
                    self.assertNotIn("zzquarante", text.lower())
                    self.assertNotIn("http", text)
                    self.assertEqual(count, 1)


class WikiLinkAddress(unittest.TestCase):
    """Wiki markup: an address carrying a listed name is not kept, the visible label stays (author decision of 28/12)."""

    def check(self, markup, kept):
        text, count = scrub.Nettoyeur(NAMES).nettoyer(f"see {markup} now")
        self.assertNotIn("zzquarante", text.lower())
        self.assertNotIn("http", text)
        self.assertIn(kept, text)
        self.assertEqual(count, 1)

    def test_address_of_a_labelled_link_is_not_kept(self):
        for address in ADDRESSES:
            for markup in (f"[the page|{address}]", f"[the page|{address}|smart-link]"):
                with self.subTest(markup=markup):
                    self.check(markup, "the page")

    def test_link_without_a_label_is_not_kept(self):
        for address in ADDRESSES:
            for markup in (f"[{address}]", f"[{address}|{address}|smart-link]"):
                with self.subTest(markup=markup):
                    self.check(markup, "see ")


if __name__ == "__main__":
    unittest.main()
