"""Values of the night settings of this project (workshop connection, group 3, step A; design D5): tools/night_settings.json keeps every value the identical version held.

One value, files.deliveries, differs in the published tree: it is not compared here, a suite that is not published checks it.

    python3 -m unittest discover -s tests/night_settings -v
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "tools/night_settings.json"
sys.path.insert(0, str(ROOT / "tools"))

EXPECTED = {
    "time_zone": "Europe/Paris",
    "place": "Paris",
    "night_start": 22,
    "deadline": "06:30",
    "late_until": "07:10",
    "morning_hour": "05:00",
    "code_branches": ["feat/", "fix/", "test/", "chore/"],
    "proof_phases": ["portable", "base", "e2e"],
    "lane_days": {"S": 2, "M": 5, "L": 10},
    "push_target": 600,
    "files": {
        "steps": "etapes",
        "heavy_proof": "portables-mac/preuve-lourde.tsv",
        "night_conf": "portables-mac/nuit-trunk.conf",
        "pass_reports": "ci",
        "push_records": "ci/avant-poussee",
        "push_journal": "trunk/poussees.tsv",
    },
    "notes": {
        "fr": {
            "proofs_note": "Source : rapports par passage de ci_local.sh. Vert : phases portable, base et e2e vertes, code 0 ; rouge : code non nul ou phase rouge ; autres : le reste. Le rejeu, --index et --travail n'écrivent pas de rapport (non comptés) ; la preuve du train sur l'arbre combiné n'est pas comptée (à reprendre avec #772).",
            "wt_lane": "Voie S, M ou L : lue dans le champ « voie » de l'entrée du backlog dont le change porte le nom de la branche ; sinon « voie non lue », aucun redécoupage n'est proposé (R-20261201-11 (8), (9) : S 2 jours, M 5 jours, L 10 jours, affichage seulement).",
        },
        "en": {
            "proofs_note": "Source: ci_local.sh per-pass reports. Green: portable, base and e2e phases green, code 0; red: non-zero code or a red phase; others: the rest. The replay, --index and --travail write no report (not counted); the train's proof on the combined tree is not counted (to be taken up with #772).",
            "wt_lane": "Lane S, M or L: read from the \"voie\" field of the backlog entry whose change carries the branch name; otherwise \"lane not read\" and no re-slicing is proposed (R-20261201-11 (8), (9): S 2 days, M 5 days, L 10 days, display only).",
        },
    },
}


def compared(values):
    """The values without files.deliveries, the one the published tree changes."""
    return {**values, "files": {key: value for key, value in values["files"].items() if key != "deliveries"}}


class ValuesOfTheProject(unittest.TestCase):
    def test_every_value_is_the_one_of_the_identical_version(self):
        self.assertEqual(compared(json.loads(SETTINGS.read_text(encoding="utf-8"))), EXPECTED)

    def test_the_push_target_is_the_rule_of_ten_minutes(self):
        self.assertEqual(json.loads(SETTINGS.read_text(encoding="utf-8"))["push_target"], 600)

    def test_the_laid_reader_accepts_the_file(self):
        import night_settings

        self.assertEqual(compared(night_settings.read()), EXPECTED)


if __name__ == "__main__":
    unittest.main()
