"""
Change test-strategy-escapes (design D3, D4, D5 ; spec tooling-test-escapes, « The floor stays within its measured budget », « A quiet floor suite is withdrawn by itself »).
Niveau suite (echappements). Scenarios : « Floor within budget », « Budget exceeded », « Fourteen quiet days », « A catch keeps the suite », plus : suite sans mesure, budget et jours configurables,
retrait par suite, echappement qui garde la suite, historique illisible (clone superficiel, depot casse) qui garde la suite.
Doublures : depot jetable aux commits dates, fichier de durees jetable, prises jetables ; jamais le vrai dossier de donnees. Interface : aide_echappements.py (--jour et --configuration sont des hypotheses).

    bash tests/run_all.sh echappements
"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import Banc, installer_socle  # noqa: E402

SUITES = ["manual", "outils_figes", "select_suites"]


class AvecSocle(unittest.TestCase):
    def installer(self, durees=None, entree="2026-12-20", suites=SUITES):
        self.b = Banc(self)
        installer_socle(self.b, suites, entree)
        self.b.durees(durees if durees is not None else {"manual": 10, "outils_figes": 20, "select_suites": 15})

    def socle(self, jour="2026-12-25"):
        r = self.b.socle(jour)
        self.assertEqual(r.code, 0, r.texte)
        return r.json()

    @staticmethod
    def sorties(j):
        return sorted((s["suite"], s["raison"]) for s in j["sorties"])


class Budget(AvecSocle):
    def test_scenario_dans_le_budget_les_trois_suites_et_aucune_sortie(self):
        self.installer()
        j = self.socle()
        self.assertEqual(j["format"], 1)
        self.assertEqual(j["socle"], SUITES)
        self.assertEqual(j["sorties"], [])
        self.assertEqual((j["duree_s"], j["budget_s"]), (45, 60))

    def test_scenario_budget_depasse_la_plus_lente_sort(self):
        self.installer({"manual": 57, "outils_figes": 20, "select_suites": 15})
        j = self.socle()
        self.assertEqual(j["sorties"], [{"suite": "manual", "raison": "budget"}])
        self.assertEqual(j["socle"], ["outils_figes", "select_suites"])

    def test_la_suivante_sort_aussi_tant_que_la_somme_depasse(self):
        self.installer({"manual": 50, "outils_figes": 40, "select_suites": 30})   # 120 s : manual (50) sort, 70 s > 60 s : outils_figes (40) sort, 30 s
        j = self.socle()
        self.assertEqual(self.sorties(j), [("manual", "budget"), ("outils_figes", "budget")])
        self.assertEqual(j["socle"], ["select_suites"])

    def test_une_suite_sans_mesure_sort_avec_sa_raison(self):
        self.installer({"manual": 10, "select_suites": 15})
        j = self.socle()
        self.assertEqual(j["sorties"], [{"suite": "outils_figes", "raison": "sans mesure"}])
        self.assertEqual(j["socle"], ["manual", "select_suites"])

    def test_le_budget_se_regle_par_la_cle_socle_budget_s(self):
        self.installer({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.configuration(socle_budget_s=30)   # 45 s > 30 s : outils_figes (20) sort, 25 s
        j = self.socle()
        self.assertEqual(j["budget_s"], 30)
        self.assertEqual(j["sorties"], [{"suite": "outils_figes", "raison": "budget"}])
        self.b.configuration(socle_budget_s=100)
        self.assertEqual(self.socle()["sorties"], [])

    def test_le_fichier_de_durees_absent_toutes_les_suites_sont_sans_mesure(self):
        self.installer()
        (self.b.donnees / "mesures" / "run_all-durees.tsv").unlink()
        j = self.socle()
        self.assertEqual(self.sorties(j), [(s, "sans mesure") for s in SUITES])
        self.assertEqual(j["socle"], [])

    def test_socle_n_ecrit_rien(self):
        self.installer({"manual": 57, "outils_figes": 20, "select_suites": 15})
        avant = self.b.instantane()
        tete = self.b.git("rev-parse", "HEAD")
        self.socle()
        self.assertEqual(self.b.instantane(), avant)
        self.assertEqual(self.b.git("rev-parse", "HEAD"), tete)
        self.assertEqual(self.b.git("status", "--porcelain"), "")


class QuatorzeJours(AvecSocle):
    def avec_prises_des_autres(self, jour="2027-01-02"):
        self.b.prises((jour, "manual"), (jour, "select_suites"))

    def test_scenario_quatorze_jours_sans_prise_ni_echappement_la_suite_sort(self):
        self.installer()
        self.avec_prises_des_autres()
        j = self.socle("2027-01-03")
        self.assertEqual(j["sorties"], [{"suite": "outils_figes", "raison": "14 jours"}])
        self.assertEqual(j["socle"], ["manual", "select_suites"], "par suite : les deux autres, prises la veille, restent")

    def test_treize_jours_la_suite_reste(self):
        self.installer()
        self.avec_prises_des_autres("2027-01-01")
        j = self.socle("2027-01-02")
        self.assertEqual(j["sorties"], [])

    def test_scenario_une_prise_garde_la_suite(self):
        self.installer()
        self.b.prises(("2026-12-30", "outils_figes"), ("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        j = self.socle("2027-01-03")
        self.assertIn("outils_figes", j["socle"])
        self.assertEqual(j["sorties"], [])

    def test_le_compte_part_de_la_derniere_prise(self):
        self.installer()
        self.b.prises(("2026-12-21", "outils_figes"), ("2027-01-03", "manual"), ("2027-01-03", "select_suites"))
        self.assertIn("outils_figes", self.socle("2027-01-03")["socle"], "21/12 + 14 jours = 04/01")
        self.assertEqual(self.sorties(self.socle("2027-01-04")), [("outils_figes", "14 jours")])

    def test_un_echappement_appris_garde_la_suite(self):
        self.installer()
        self.avec_prises_des_autres()
        self.b.en_attente("2026-12-30", [("tools/a.py", "outils_figes")])
        self.assertIn("outils_figes", self.socle("2027-01-03")["socle"])

    def test_les_jours_se_reglent_par_la_cle_socle_jours(self):
        self.installer()
        self.b.configuration(socle_jours=5)
        self.b.prises(("2026-12-24", "manual"), ("2026-12-24", "select_suites"))
        self.assertEqual(self.socle("2026-12-24")["sorties"], [])
        self.assertEqual(self.sorties(self.socle("2026-12-25")), [("outils_figes", "14 jours")])

    def test_l_entree_est_le_premier_commit_de_la_ligne_de_la_suite(self):
        self.installer(entree="2026-12-01", suites=["manual", "select_suites"])   # deux suites entrees le 1er
        self.b.ecrire(self.b.depot / "tests" / "socle_poussee.txt", "# plancher\nmanual\nselect_suites\noutils_figes\n")
        self.b.git("add", "-A")
        date = "2026-12-20T12:00:00+0100"
        self.b.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "outils_figes entre", env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        j = self.socle("2027-01-03")
        self.assertEqual(j["sorties"], [{"suite": "outils_figes", "raison": "14 jours"}], "manual et select_suites ont des prises ; outils_figes compte depuis le 20/12")

    def test_historique_illisible_clone_superficiel_la_suite_est_gardee(self):
        self.installer(entree="2026-12-01")
        self.b.valider("tools/plus_tard.py", message="un commit qui ne touche pas la liste")
        clone = self.b.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + str(self.b.depot), str(clone)], check=True, capture_output=True)
        r = self.b.outil("socle", "--donnees", self.b.donnees, "--root", clone, "--jour", "2027-01-03", "--configuration", self.b.conf, "--json")
        self.assertEqual(r.code, 0, r.texte)
        j = r.json()
        self.assertEqual(j["socle"], SUITES, "aucun commit de la ligne visible : jamais retiree par defaut")
        self.assertEqual(j["sorties"], [])

    def test_historique_illisible_depot_casse_la_suite_est_gardee(self):
        self.installer(entree="2026-12-01")
        casse = self.b.tmp / "casse"
        shutil.copytree(self.b.depot / "tests", casse / "tests")
        (casse / ".git").mkdir()   # un dossier .git vide : git log echoue
        r = self.b.outil("socle", "--donnees", self.b.donnees, "--root", casse, "--jour", "2027-01-03", "--configuration", self.b.conf, "--json")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(r.json()["socle"], SUITES)
        self.assertEqual(r.json()["sorties"], [])


class Liste(AvecSocle):
    def test_liste_du_socle_illisible_code_4(self):
        self.installer()
        (self.b.depot / "tests" / "socle_poussee.txt").unlink()
        r = self.b.socle("2026-12-25")
        self.assertEqual(r.code, 4, r.texte)

    def test_les_commentaires_et_lignes_vides_de_la_liste_sont_ignores(self):
        self.installer()
        self.b.ecrire(self.b.depot / "tests" / "socle_poussee.txt", "# plancher\n\nmanual # le manuel\n\noutils_figes\nselect_suites\n")
        self.assertEqual(self.socle()["socle"], SUITES)


if __name__ == "__main__":
    unittest.main()
