"""Unit test: a wiki user link whose identifier holds a listed name is still replaced whole, label included. Invented names.

    bash tests/run_all.sh story_quality </dev/null
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import story_quality_scrub as scrub  # noqa: E402


class UserLinkWithListedName(unittest.TestCase):
    def test_label_is_removed_with_the_identifier(self):
        cleaner = scrub.Nettoyeur(["zzname"])
        for markup in ("[Prenom Autre|~p.zzname]", "[Prenom Autre|~p.zzname|smart-link]", "[~p.zzname]"):
            with self.subTest(markup=markup):
                self.assertEqual(cleaner.nettoyer(f"see {markup} now"), ("see [person] now", 1))


if __name__ == "__main__":
    unittest.main()
