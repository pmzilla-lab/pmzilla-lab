"""gestes_du_jour : la méthode de mesure du change reduire-gestes-auteur appliquée à un jour de Paris (design D3), sur des textes et des listes de fichiers.

    python3 -m unittest discover -s tests/mesures_auteur -v
"""
import datetime as dt
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_mesures import ma, JOUR  # noqa: E402

FIN_ESSAI = "===== fin du train : code 0 (essai), 2026-12-05 09:00:30 Paris =====\n"
FIN_FUSION = "===== fin du train : code 0 (fusionné), 2026-12-05 10:00:30 Paris =====\n"
RAPPORT = ("# Fusions automatiques\n\n| Heure (Paris) | Code (sens) | main |\n|---|---|---|\n"
           "| 2026-12-05 03:15 | 0 (fusionné) | aaaaaaaaaaaa -> bbbbbbbbbbbb |\n")


def nom(heure, minute, seconde=0):
    return f"train-fin-20261205-{heure:02d}{minute:02d}{seconde:02d}.log"


class Gestes(unittest.TestCase):
    def compter(self, journaux=None, rapport=RAPPORT, scripts=None, logs_g6=(), reponses=()):
        return ma.compter_gestes(JOUR, journaux or {}, rapport, scripts or {}, list(logs_g6), list(reponses))

    def test_essai_automatique_auteur(self):
        r = self.compter({
            nom(9, 0): "essai\n" + FIN_ESSAI,
            nom(3, 16): "train\n" + FIN_FUSION,          # la minute après la ligne du rapport : automatique
            nom(3, 15, 40): "train\n" + FIN_FUSION,      # la même minute : automatique
            nom(10, 0): "train manuel car : route R2\n(o/n)\n" + FIN_FUSION,
            nom(11, 0): "train\n" + FIN_FUSION})
        self.assertEqual((r["trains"], r["questions"], r["scripts"], r["reponses"], r["total"]), (2, 1, 0, 0, 3))
        self.assertEqual(dict(r["regles"]), {})   # la ligne « train manuel car » n'est plus lue (retrait de l'ancien, g bis) : regles reste vide

    def test_minute_avant_la_ligne_n_est_pas_automatique(self):
        r = self.compter({nom(3, 14): "train\n" + FIN_FUSION})
        self.assertEqual(r["trains"], 1)

    def test_en_cours(self):
        r = self.compter({nom(12, 0): "train commencé\n"})
        self.assertEqual(r["trains"], 1)
        self.assertEqual(r["details"][0]["sens"], "en cours")
        self.assertIsNone(r["details"][0]["code"])

    def test_code_et_sens_lus(self):
        r = self.compter({nom(12, 0): "===== fin du train : code 61 (refusé), 2026-12-05 12:00:30 Paris =====\n"})
        self.assertEqual((r["details"][0]["code"], r["details"][0]["sens"]), (61, "refusé"))

    def test_questions_comptees_une_fois_et_regles_vides(self):
        r = self.compter({nom(10, 0): "train manuel car : route R2\ntrain manuel car : données réelles\n(o/n)\n(o/n)\n" + FIN_FUSION})
        self.assertEqual(r["questions"], 1)
        self.assertEqual(dict(r["regles"]), {})   # idem : les deux lignes « train manuel car » ne sont plus lues

    def test_jour_hors_du_jour_ignore(self):
        r = self.compter({"train-fin-20261204-235959.log": "x\n", "train-fin-20261206-000000.log": "x\n"})
        self.assertEqual(r["trains"], 0)

    def test_nom_de_journal_inconnu_ignore(self):
        r = self.compter({"autre-chose.log": "x\n", "train-fin-hier.log": "x\n"})
        self.assertEqual(r["trains"], 0)

    def test_scripts_par_journaux_g6(self):
        r = self.compter(scripts={"geste-a": "2026-12-01"}, logs_g6=["geste-a-2026-12-05.log", "geste-a-2026-12-05.log"])
        self.assertEqual(r["scripts"], 1)

    def test_scripts_par_date_de_changement(self):
        r = self.compter(scripts={"geste-b": "2026-12-05", "geste-c": "2026-12-04"})
        self.assertEqual(r["scripts"], 1)

    def test_script_compte_une_fois_avec_les_deux_signaux(self):
        r = self.compter(scripts={"geste-d": "2026-12-05"}, logs_g6=["geste-d-2026-12-05.log"])
        self.assertEqual(r["scripts"], 1)

    def test_journal_sans_script_pas_compte(self):
        r = self.compter(scripts={}, logs_g6=["orphelin-2026-12-05.log", "train-fin-20261205-100000.log"])
        self.assertEqual(r["scripts"], 0)

    def test_journal_g6_d_un_autre_jour(self):
        r = self.compter(scripts={"geste-e": "2026-12-01"}, logs_g6=["geste-e-2026-12-04.log"])
        self.assertEqual(r["scripts"], 0)

    def test_reponses_racine_et_archive(self):
        r = self.compter(reponses=["2026-12-05-reponses-a.md", "2026-12-05-reponses-b.md", "2026-12-04-reponses-c.md", "notes.md"])
        self.assertEqual(r["reponses"], 2)

    def test_total(self):
        r = self.compter({nom(10, 0): "(o/n)\n" + FIN_FUSION}, scripts={"g": "2026-12-05"}, reponses=["2026-12-05-reponses-a.md"])
        self.assertEqual((r["trains"], r["questions"], r["scripts"], r["reponses"], r["total"]), (1, 1, 1, 1, 4))

    def test_rien_de_nominatif(self):
        r = self.compter({nom(10, 0): "branche feat/secrete\ntrain manuel car : route R2\n" + FIN_FUSION})
        self.assertNotIn("secrete", repr(r))


class DossierDesEtapes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "decisions" / "archive" / "2026-12").mkdir(parents=True)

    def test_lecture_du_dossier(self):
        (self.tmp / nom(10, 0)).write_text("(o/n)\n" + FIN_FUSION, encoding="utf-8")
        (self.tmp / "fusions-auto.md").write_text(RAPPORT, encoding="utf-8")
        (self.tmp / "geste.zsh").write_text("#!/bin/zsh\n", encoding="utf-8")
        midi = dt.datetime(2026, 12, 5, 12, 0).timestamp()
        os.utime(self.tmp / "geste.zsh", (midi, midi))
        (self.tmp / "decisions" / "2026-12-05-reponses-a.md").write_text("x", encoding="utf-8")
        (self.tmp / "decisions" / "archive" / "2026-12" / "2026-12-05-reponses-b.md").write_text("x", encoding="utf-8")
        r = ma.gestes_du_jour(JOUR, self.tmp)
        self.assertEqual((r["trains"], r["questions"], r["scripts"], r["reponses"], r["total"]), (1, 1, 1, 2, 5))

    def test_dossier_illisible(self):
        with self.assertRaises(ma.MesureImpossible):
            ma.gestes_du_jour(JOUR, self.tmp / "absent")


if __name__ == "__main__":
    unittest.main()
