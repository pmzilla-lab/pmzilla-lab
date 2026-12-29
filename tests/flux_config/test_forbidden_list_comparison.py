"""Shared comparison of the project bans and its phrase (change jira-flow-forbidden-list-refusal, ticket R-1045). Invented bans SUPX and SUPY only; no real data.

Names fixed here for the code, in flux_config:
  - missing_forbidden_projects(settings_bans, database_bans) -> (missing, database, settings), numbers of distinct bans;
  - forbidden_not_in_settings_phrase(missing, database, settings, language) -> the refusal phrase. The caller refuses when missing > 0.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flux_config  # noqa: E402

REFUSAL_EN = ("project bans in the database but not in the settings (forbidden_projects): {} (database: {}, settings: {}); "
              "nothing written; put the missing bans back in the settings")
REFUSAL_FR = ("interdictions de projet en base mais absentes du réglage (forbidden_projects) : {} (base : {}, réglage : {}) ; "
              "rien n'est écrit ; à remettre dans le réglage")


def compare(settings, database):
    return flux_config.missing_forbidden_projects(settings, database)


class Comparison(unittest.TestCase):
    def check_phrase(self, counts, language, expected):
        phrase = flux_config.forbidden_not_in_settings_phrase(*counts, language)
        self.assertEqual(phrase, expected.format(*counts))
        self.assertNotIn("SUP", phrase)

    def test_one_ban_missing_from_the_setting(self):
        counts = compare(["SUPX"], ["SUPX", "SUPY"])
        self.assertEqual(tuple(counts), (1, 2, 1))
        self.check_phrase(counts, "en", REFUSAL_EN)
        self.assertEqual(flux_config.CODE_PROJET_INTERDIT, 6)

    def test_several_bans_missing_in_french(self):
        counts = compare(["SUPZ"], ["SUPX", "SUPY"])
        self.assertEqual(tuple(counts), (2, 2, 1))
        self.check_phrase(counts, "fr", REFUSAL_FR)

    def test_same_bans_on_both_sides(self):
        self.assertEqual(tuple(compare(["SUPY", "SUPX"], ["SUPX", "SUPY"])), (0, 2, 2))

    def test_other_case_and_spaces(self):
        self.assertEqual(tuple(compare([" SUPX "], ["supx"])), (0, 1, 1))

    def test_ban_written_twice_in_the_setting(self):
        self.assertEqual(tuple(compare(["SUPX", "supx"], ["SUPX", "SUPY"])), (1, 2, 1))

    def test_ban_only_in_the_setting(self):
        self.assertEqual(tuple(compare(["SUPX", "SUPY"], ["SUPX"])), (0, 1, 2))

    def test_empty_database_list(self):
        self.assertEqual(tuple(compare(["SUPX"], [])), (0, 0, 1))


if __name__ == "__main__":
    unittest.main()
