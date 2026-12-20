"""
Change test-strategy-escapes, revue d'Argus (argus-314-bd1ee9434.md, B3 / P3) : une suite remise au plancher apres une sortie de 14 jours compte 14 jours depuis sa remise
(spec tooling-test-escapes, « counted from its entry in the list »), pas depuis son tout premier ajout. Niveau suite (echappements). Depot jetable aux commits dates ; jamais le vrai depot.

    bash tests/run_all.sh echappements
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import Banc, installer_socle  # noqa: E402

SUITES = ["manual", "outils_figes", "select_suites"]


class RemiseAuPlancher(unittest.TestCase):
    def valider_liste(self, suites, date, message):
        self.b.ecrire(self.b.depot / "tests" / "socle_poussee.txt", "# plancher\n" + "".join(s + "\n" for s in suites))
        self.b.git("add", "-A")
        d = date + "T12:00:00+0100"
        self.b.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message, env={"GIT_AUTHOR_DATE": d, "GIT_COMMITTER_DATE": d})

    def installer(self):
        self.b = Banc(self)
        installer_socle(self.b, SUITES, "2026-12-01")                                  # outils_figes ajoutee le 1er
        self.valider_liste(["manual", "select_suites"], "2026-12-15", "retrait 14 jours")  # sortie le 15
        self.valider_liste(SUITES, "2026-12-20", "remise")                              # remise le 20
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})

    def socle(self, jour):
        r = self.b.socle(jour)
        self.assertEqual(r.code, 0, r.texte)
        return r.json()

    def test_scenario_remise_apres_sortie_la_suite_ne_ressort_pas_au_calcul_suivant(self):
        self.installer()
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        j = self.socle("2027-01-02")      # 13 jours depuis la remise du 20 (32 depuis le premier ajout)
        self.assertEqual(j["sorties"], [], "le compte part de la derniere remise, 20/12")
        self.assertEqual(j["socle"], SUITES)

    def test_quatorze_jours_apres_la_remise_la_suite_sort(self):
        self.installer()
        self.b.prises(("2027-01-03", "manual"), ("2027-01-03", "select_suites"))
        self.assertEqual(self.socle("2027-01-03")["sorties"], [{"suite": "outils_figes", "raison": "14 jours"}])


if __name__ == "__main__":
    unittest.main()
