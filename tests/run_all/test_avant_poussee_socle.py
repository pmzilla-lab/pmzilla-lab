"""
Change test-strategy-escapes (design D3 ; spec tooling-test-escapes, « The floor runs before every push ») : le plancher dans `bash tests/run_all.sh --avant-poussee`.
Scenarios : « Floor added and catch recorded », « Floor unavailable », plus : jamais coupe au plafond, le plancher n'ajoute rien dans le repli complet du code 3 (liste douteuse, D3 de test-strategy-code3-touched-first ; sous une liste valide il s'applique, voir test_avant_poussee_code3.py), aucune prise pour une suite que le selecteur a choisie, releve inchange.

    python3 -m unittest discover -s tests/run_all -v

Vrais enfants : le lanceur copie, Git et unittest sur une fausse racine jetable (aide_avant_poussee.py) ; faux : le selecteur, tools/ci_local.sh, la doublure de la porte du masquage et une doublure de
tools/echappements.py (note ses arguments, imprime le JSON du design, rend le code voulu). Le vrai dossier de donnees n'est jamais touche (PMZILLA_LAB_DATA est celui de la fausse racine).
Hypotheses de forme laissees a Amelia (a dire a Ulysse si elle choisit autrement) : le lanceur appelle `python3 -I tools/echappements.py socle --donnees <donnees> --root <racine> --json`
de la racine du lanceur ; les suites du plancher sont dites sur la ligne `run_all : socle : <noms>` (separateur libre) ; la prise est une ligne `<AAAA-MM-JJ>\t<suite>\t<arbre court>`.
Le plancher et le plafond s'expriment avec les suites jetables alpha (choisie par le selecteur), beta et gamma (le reste du produit).
"""
import json
import re
import unittest

from aide_avant_poussee import DepotFaux, selecteur, suite_tracee

DOUBLURE = """import json, sys
from pathlib import Path
ici = Path(__file__).resolve().parent
with open(ici.parent.parent / "echappements_appels", "a") as f:    # hors du depot : le dossier temporaire du test, jamais un fichier non suivi dans la fausse racine
    f.write(" ".join(sys.argv[1:]) + "\\n")
reponse = json.loads((ici / "echappements_reponse.json").read_text())
if reponse["code"] == 0:
    print(json.dumps({"format": 1, "socle": reponse["socle"], "duree_s": 10, "budget_s": 60, "sorties": []}))
sys.exit(reponse["code"])
"""
CLES = {"format", "arbre", "base", "branche", "categorie", "debut", "duree_s", "gardes", "produit", "masquage", "heritees", "verdict"}


class AvecPlancher(DepotFaux):
    def plancher(self, noms, code=0, liste=("beta", "gamma")):
        self.ecrire("tools/echappements.py", DOUBLURE)
        self.ecrire("tools/echappements_reponse.json", json.dumps({"code": code, "socle": list(noms)}))
        self.ecrire("tests/socle_poussee.txt", "# plancher de la fausse racine\n" + "".join(n + "\n" for n in liste))
        self.valider("un plancher")

    def appels_echappements(self):
        f = self.base / "echappements_appels"
        return f.read_text().splitlines() if f.exists() else []

    def prises(self):
        f = self.donnees / "echappements" / "socle.tsv"
        return [l.split("\t") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


class PlancherAjoute(AvecPlancher):
    def test_scenario_plancher_ajoute_apres_les_gardes_et_prise_enregistree(self):
        self.ecrire("tests/beta/test_beta.py", suite_tracee("beta", self.journal, ok=False))
        self.plancher(["beta", "gamma"])
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertTrue({"alpha", "beta", "gamma"} <= self.suites_lancees(), resultat.stdout)
        self.assertRegex(resultat.stdout, r"run_all : socle : .*beta.*gamma|run_all : socle : .*gamma.*beta")
        evenements = self.evenements()
        fin_gardes = max(evenements[("fin", s)] for s in ("secret_scan", "identifiants_personnels"))
        self.assertLess(fin_gardes, min(evenements[("debut", s)] for s in ("beta", "gamma")), "le plancher vient apres les gardes")
        releve = self.releve()
        self.assertEqual(releve["verdict"], "rouge")
        self.assertEqual(set(releve), CLES, "le relevé garde ses cles")
        prises = self.prises()
        self.assertEqual(len(prises), 1, prises)
        date, suite, arbre = prises[0]
        self.assertEqual(suite, "beta")
        self.assertRegex(date, r"^\d{4}-\d{2}-\d{2}$")
        self.assertGreaterEqual(len(arbre), 7)
        self.assertTrue(self.arbre().startswith(arbre))

    def test_le_lanceur_interroge_echappements_socle_avec_les_donnees_et_la_racine(self):
        self.plancher(["beta"])
        self.lancer("--avant-poussee")
        appels = self.appels_echappements()
        self.assertEqual(len(appels), 1, appels)
        self.assertTrue(appels[0].startswith("socle "), appels[0])
        self.assertIn("--json", appels[0])
        self.assertIn(f"--donnees {self.donnees}", appels[0])
        self.assertIn(f"--root {self.racine}", appels[0])

    def test_une_suite_du_plancher_verte_ne_laisse_aucune_prise(self):
        self.plancher(["beta", "gamma"])
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"beta", "gamma"} <= self.suites_lancees())
        self.assertEqual(self.prises(), [])

    def test_une_suite_du_plancher_deja_choisie_par_le_selecteur_n_est_pas_une_prise(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, ok=False))
        self.plancher(["alpha", "beta"], liste=("alpha", "beta"))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.prises(), [], "le selecteur avait choisi alpha : ce n'est pas une prise du plancher")

    def test_le_plancher_n_est_jamais_coupe_au_plafond(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.plancher(["gamma"], liste=("gamma",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("gamma", {s for (e, s) in self.evenements() if e == "fin"}, "gamma, du plancher, va a son terme")
        self.assertNotIn("beta", self.suites_lancees(), "le reste, non exige, est coupe")

    def test_le_releve_garde_ses_cles_et_son_dossier(self):
        self.plancher(["beta"])
        self.lancer("--avant-poussee")
        self.assertEqual(set(self.releve()), CLES)
        self.assertEqual([f.name for f in self.dossier_releves.iterdir()], [f"{self.arbre()}.json"])


class PlancherSousLeCode3(AvecPlancher):
    def test_dans_le_repli_complet_du_code_3_le_plancher_n_ajoute_rien(self):
        # tâche 0 (R-20261220-27) : avant le change « sous le code 3, rien » ; maintenant seul le repli complet (ce faux sélecteur ne nomme aucune garde : liste douteuse) n'ajoute rien. Assertions inchangées.
        self.ecrire("tools/select_suites.py", selecteur((), 3))
        self.plancher(["beta"])
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotRegex(resultat.stdout, r"run_all : socle :")
        self.assertEqual(self.prises(), [])


class PlancherIndisponible(AvecPlancher):
    def test_scenario_echappements_socle_en_code_4_toute_la_liste_est_ajoutee(self):
        self.plancher([], code=4)
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("socle : liste entière (calcul impossible)", resultat.stdout)
        self.assertTrue({"alpha", "beta", "gamma"} <= self.suites_lancees(), "toute la liste du plancher est lancee")

    def test_outil_absent_toute_la_liste_est_ajoutee(self):
        self.ecrire("tests/socle_poussee.txt", "beta\n")
        self.valider("un plancher sans l'outil")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("socle : liste entière (calcul impossible)", resultat.stdout)
        self.assertIn("beta", self.suites_lancees())


class ExigeeEtPlancher(AvecPlancher):
    def test_scenario_une_suite_exigee_et_au_plancher_tourne_une_fois_et_rien_d_autre(self):
        self.plancher(["alpha", "beta"], liste=("alpha", "beta"))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        debuts = [l.split()[1] for l in self.journal.read_text().splitlines() if l.startswith("debut ")]
        self.assertEqual((debuts.count("alpha"), debuts.count("beta"), debuts.count("gamma")), (1, 1, 0), resultat.stdout)


if __name__ == "__main__":
    unittest.main()
