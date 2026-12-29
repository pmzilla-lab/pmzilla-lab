"""Audit R-912, second pass, S2-3: a listed name written without its accents, or with accents the list lacks, is replaced. Invented names.

    bash tests/run_all.sh story_quality </dev/null
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import story_quality_scrub as scrub  # noqa: E402


class AccentsOfAListedName(unittest.TestCase):
    def test_listed_with_accents_written_without(self):
        cleaner = scrub.Nettoyeur(["Zoé Zzquarante"])
        for written in ("Zoe Zzquarante", "ZOE ZZQUARANTE"):
            with self.subTest(written=written):
                self.assertEqual(cleaner.nettoyer(f"relu à côté de {written} hier"), ("relu à côté de [name] hier", 1))

    def test_listed_without_accents_written_with(self):
        cleaner = scrub.Nettoyeur(["Zoe Zzquarante"])
        self.assertEqual(cleaner.nettoyer("relu à côté de Zoé Zzquarante hier"), ("relu à côté de [name] hier", 1))

    def test_a_longer_word_is_not_a_name(self):
        cleaner = scrub.Nettoyeur(["Zzré"])
        self.assertEqual(cleaner.nettoyer("le mot Zzreveur reste"), ("le mot Zzreveur reste", 0))


if __name__ == "__main__":
    unittest.main()
