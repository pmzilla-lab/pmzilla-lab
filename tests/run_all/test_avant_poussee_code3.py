"""
Change test-strategy-code3-touched-first (ligne 21 Golem, R-20261220-27, R-20261220-31 ; design D2, D3, D7 ; spec tooling-simple-push) : sous le code 3 du sélecteur, la porte d'avant poussée exige
les suites que le sélecteur nomme (gardes exclues), les suites protectrices et le plancher ; elle ne lance aucune autre suite (test-strategy-fill-removal). Toute réponse douteuse du sélecteur garde l'exécution complète sans coupe.

    python3 -m unittest discover -s tests/run_all -v

Faux : le sélecteur (code 3, première ligne « select_suites : exécution complète requise : », une ligne par suite sur la sortie standard), tools/ci_local.sh, la doublure de la porte du masquage,
la doublure de tools/clearance_masquage.py, la doublure de tools/echappements.py ; suites jetables à durées estimées par RUN_ALL_DURATIONS. Jamais la vraie base ni le vrai dossier de données.
Hypothèses de forme laissées à Amelia (H-1 à H-3 du rendu de Pénélope) : H-1 la ligne de mode nomme les suites séparées par « , » par des virgules ; H-2 le <nom> du fichier illisible
ou absent est le nom du fichier, sans dossier ; H-3 le lanceur lit la liste des protectrices à la base dans la branche locale main (la fausse racine a main et origin/main alignées).
"""
import json
import re
import unittest

from aide_avant_poussee import AUTRES_GARDES, DepotFaux, GARDES, LIGNE_RELEVE_VERT, MASQUAGE, PRODUIT, TOUJOURS, suite_tracee

ORACLE = "oracle_masquage"
PROTECTRICES = ("prot_a", "prot_b")
LISTE_PROTECTRICES = "tests/suites_protectrices.txt"
PREMIERE_LIGNE = "print('select_suites : exécution complète requise : tools/x.py')\n"
CLES = {"format", "arbre", "base", "branche", "categorie", "debut", "duree_s", "gardes", "produit", "masquage", "heritees", "verdict"}
COMPLETE = ": exécution complète"
DOUBLURE_ECHAPPEMENTS = """import json, sys
from pathlib import Path
ici = Path(__file__).resolve().parent
reponse = json.loads((ici / "echappements_reponse.json").read_text())
print(json.dumps({"format": 1, "socle": reponse["socle"], "duree_s": 10, "budget_s": 60, "sorties": []}))
sys.exit(0)
"""


def coupees(sortie):
    m = re.search(r"suites produit coupées au plafond : (\d+) \(([^)]*)\)", sortie)
    return set(m.group(2).split(", ")) if m else set()


def selecteur3(noms, *, premiere=True, code=3, erreur=()):
    """Le faux sélecteur sous le code 3 : première ligne (sauf premiere=False), une ligne par nom sur la sortie standard, des lignes sur l'erreur standard seulement pour `erreur`."""
    texte = "import sys\n" + (PREMIERE_LIGNE if premiere else "")
    texte += "".join(f"print('select_suites : {nom} : raison')\n" for nom in noms)
    texte += "".join(f"print('select_suites : {nom} : raison', file=sys.stderr)\n" for nom in erreur)
    return texte + f"sys.exit({code})\n"


def doublure_clearance(chemins):
    return ("import json, sys\n"
            f"chemins = {json.dumps(list(chemins))}\n"
            "print(json.dumps({'format': 1, 'paths': chemins}))\n"
            "sys.exit(1 if chemins else 0)\n")


class SousLeCode3(DepotFaux):
    """La fausse racine, plus delta (produit) et deux suites protectrices ; la liste des protectrices est à la base (main) et au sommet."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        for nom in ("delta",) + PROTECTRICES:
            self.ecrire(f"tests/{nom}/test_{nom}.py", suite_tracee(nom, self.journal))
        self.ecrire(LISTE_PROTECTRICES, "# suites protectrices de la fausse racine (R-20261220-31)\n" + "".join(f"{n}\n" for n in PROTECTRICES))
        self.ecrire("tools/clearance_masquage.py", doublure_clearance(()))
        self.valider("delta et les protectrices à la base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "feat/x")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=test", "rebase", "-q", "main")
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 40, "delta": 30, "prot_a": 5, "prot_b": 5})

    def choisir(self, exigees=("alpha",), manque=(), supplement=(), **options):
        """Le sélecteur nomme toutes les gardes, les protectrices et `exigees` (moins `manque`), plus `supplement`."""
        noms = [n for n in (*GARDES, *exigees, *PROTECTRICES) if n not in manque] + list(supplement)
        self.ecrire("tools/select_suites.py", selecteur3(noms, **options))
        self.valider("sélecteur du cas")

    def fins(self):
        return {s for (e, s) in self.evenements() if e == "fin"}

    def ligne_mode(self, sortie):
        lignes = [l for l in sortie.splitlines() if l.startswith("run_all : code 3 : ") and "suite(s) touchée(s) exigée(s)" in l]
        self.assertEqual(len(lignes), 1, sortie)
        return lignes[0]

    def gardes_du_releve(self):
        releve = self.releve()
        self.assertIsNotNone(releve)
        return {g["suite"] for g in releve["gardes"]}


class ExigeesEtReste(SousLeCode3):
    def test_scenario_les_suites_touchees_tournent_en_entier_et_seul_le_reste_est_coupe(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"alpha", *PROTECTRICES} <= self.fins(), resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertEqual(self.suites_lancees() & {"beta", "gamma", "delta"}, set())
        self.assertEqual(self.releve()["produit"]["coupees"], [])

    def test_scenario_une_suite_exigee_plus_longue_que_le_plafond_tourne_et_les_autres_sont_coupees(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="10")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"alpha", *PROTECTRICES} <= self.fins(), resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertEqual(self.suites_lancees() & {"beta", "gamma", "delta"}, set())

    def test_scenario_une_suite_exigee_en_echec_rend_la_porte_rouge(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, ok=False))
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertNotRegex(resultat.stdout, LIGNE_RELEVE_VERT)
        self.assertEqual(self.releve()["verdict"], "rouge")

    def test_scenario_la_ligne_de_mode_est_imprimee_une_fois_et_nomme_les_exigees(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        ligne = self.ligne_mode(resultat.stdout)
        m = re.fullmatch(r"run_all : code 3 : (\d+) suite\(s\) touchée\(s\) exigée\(s\) : ([\w ,]+)", ligne)
        self.assertIsNotNone(m, ligne)
        noms = set(re.split(r",\s*", m.group(2)))
        self.assertEqual(noms, {"alpha", *PROTECTRICES}, "les gardes ne sont pas des suites exigées du produit")
        self.assertEqual(int(m.group(1)), 3)

    def test_scenario_la_liste_se_lit_sur_la_sortie_standard_seule(self):
        self.choisir(erreur=("beta",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertNotIn("beta", self.ligne_mode(resultat.stdout))
        self.assertNotIn("beta", self.suites_lancees(), "beta, nommée sur l'erreur standard seulement, n'est pas exigée : elle n'est pas lancée")

    def test_scenario_le_format_du_releve_est_inchange(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        releve = self.releve()
        self.assertEqual(set(releve), CLES)
        self.assertEqual(releve["verdict"], "vert")
        self.assertEqual([f.name for f in self.dossier_releves.iterdir()], [f"{self.arbre()}.json"])


class GardesSousLeCode3(SousLeCode3):
    def test_scenario_toutes_les_gardes_tournent_en_entier_avant_le_produit(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        attendues = set(GARDES) - {ORACLE}
        self.assertTrue(attendues <= self.fins(), f"gardes absentes : {sorted(attendues - self.fins())}\n{resultat.stdout}")
        self.assertEqual(self.gardes_du_releve(), attendues)
        ev = self.evenements()
        self.assertLess(max(ev[("fin", g)] for g in attendues), min(ev[("debut", s)] for s in ("alpha", *PROTECTRICES)))

    def test_scenario_l_oracle_ne_tourne_pas_quand_la_plage_de_masquage_est_vide(self):
        self.choisir()
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn(ORACLE, self.suites_lancees())
        self.assertNotIn(ORACLE, self.gardes_du_releve())

    def test_scenario_l_oracle_tourne_quand_la_plage_de_masquage_n_est_pas_vide(self):
        self.ecrire("mothra/masquage/regle.py", "x = 1\n")
        self.ecrire("tools/clearance_masquage.py", doublure_clearance(("mothra/masquage/regle.py",)))
        self.choisir()
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(MASQUAGE) <= self.suites_lancees(), resultat.stdout)
        self.assertIn(ORACLE, self.gardes_du_releve())


class PlancherSousLeCode3(SousLeCode3):
    def plancher(self, noms, liste):
        self.ecrire("tools/echappements.py", DOUBLURE_ECHAPPEMENTS)
        self.ecrire("tools/echappements_reponse.json", json.dumps({"socle": list(noms)}))
        self.ecrire("tests/socle_poussee.txt", "# plancher\n" + "".join(n + "\n" for n in liste))
        self.valider("un plancher")

    def test_scenario_une_suite_du_plancher_est_ajoutee_et_jamais_coupee(self):
        self.choisir()
        self.plancher(["gamma"], ("gamma",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertRegex(resultat.stdout, r"run_all : socle : .*gamma")
        self.assertIn("gamma", self.fins())
        self.assertNotIn("gamma", coupees(resultat.stdout))
        self.assertNotIn("beta", self.suites_lancees(), "le reste, non exigé, est coupé")

    def test_scenario_une_suite_du_plancher_deja_exigee_tourne_une_seule_fois(self):
        self.choisir()
        self.plancher(["alpha", "beta"], ("alpha", "beta"))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        debuts = [l for l in self.journal.read_text().splitlines() if l.startswith("debut alpha ")]
        self.assertEqual(len(debuts), 1, debuts)
        self.assertIn("beta", self.suites_lancees())


class ProtectricesSousLeCode3(SousLeCode3):
    def test_scenario_une_protectrice_non_touchee_tourne_en_entier_et_n_est_pas_coupee(self):
        self.choisir(exigees=("alpha",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertTrue(set(PROTECTRICES) <= self.fins(), resultat.stdout)
        self.assertFalse(coupees(resultat.stdout) & set(PROTECTRICES), resultat.stdout)

    def test_scenario_une_protectrice_absente_de_la_liste_du_selecteur_garde_l_execution_complete(self):
        self.choisir(manque=("prot_b",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertIn(f"run_all : code 3 : suite protectrice absente de la liste : prot_b {COMPLETE}", resultat.stdout)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertTrue(set(PRODUIT) | {"delta", *PROTECTRICES} <= self.fins())

    def test_scenario_la_liste_lue_dans_l_union_de_la_base_et_du_sommet(self):
        # la branche retire prot_b de la liste ; la base (main) la porte encore : le sélecteur ne nomme que prot_a, la porte exige prot_b et retombe sur l'exécution complète
        self.ecrire(LISTE_PROTECTRICES, "# prot_b retirée sur la branche\nprot_a\n")
        self.valider("la branche retire prot_b")
        self.ecrire("tools/select_suites.py", selecteur3([*GARDES, "alpha", "prot_a"]))
        self.valider("sélecteur sans prot_b")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertIn(f"run_all : code 3 : suite protectrice absente de la liste : prot_b {COMPLETE}", resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)

    def test_scenario_la_liste_absente_au_sommet_garde_l_execution_complete_et_nomme_le_fichier(self):
        self.git("rm", "-q", LISTE_PROTECTRICES)
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertRegex(resultat.stdout, r"run_all : code 3 : suite protectrice absente de la liste : \S*suites_protectrices\.txt : exécution complète")
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_scenario_un_nom_de_la_liste_qui_n_est_pas_une_suite_du_produit_garde_l_execution_complete(self):
        self.ecrire(LISTE_PROTECTRICES, "prot_a\nprot_b\nfantome\n")
        self.choisir()
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertRegex(resultat.stdout, r"run_all : code 3 : suite protectrice absente de la liste : fantome : exécution complète")
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)


class ReponseDouteuse(SousLeCode3):
    """Chaque cas : l'exécution complète sans coupe, une ligne qui nomme la cause, toutes les gardes lancées, le plancher non ajouté (sous 480 s rien à couper de toute façon : plafond 110)."""

    def verifier(self, resultat, ligne):
        self.assertIn(ligne, resultat.stdout.splitlines())
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertTrue(({"alpha", "beta", "gamma", "delta", *PROTECTRICES} | (set(GARDES) - {ORACLE})) <= self.fins(), f"{self.fins()}\n{resultat.stdout}")
        self.assertEqual([l for l in resultat.stdout.splitlines() if "suite(s) touchée(s) exigée(s)" in l], [], "pas de ligne de mode sur un repli")

    def test_scenario_le_selecteur_sort_2(self):
        self.ecrire("tools/select_suites.py", "import sys\nsys.exit(2)\n")
        self.valider("sélecteur en code 2")
        self.verifier(self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110"), f"run_all : le sélecteur a échoué (code 2) {COMPLETE}")

    def test_scenario_code_3_sans_la_premiere_ligne(self):
        self.choisir(premiere=False)
        self.verifier(self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110"), f"run_all : code 3 sans ligne d'exécution complète {COMPLETE}")

    def test_scenario_une_garde_absente_de_la_liste(self):
        self.choisir(manque=("voie_protegee",))
        self.verifier(self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110"), f"run_all : code 3 : garde absente de la liste : voie_protegee {COMPLETE}")

    def test_une_liste_vide_tombe_sur_la_premiere_garde_du_fichier(self):
        self.ecrire("tools/select_suites.py", selecteur3([]))
        self.valider("sélecteur : première ligne seule")
        self.verifier(self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110"), f"run_all : code 3 : garde absente de la liste : {GARDES[0]} {COMPLETE}")

    def test_scenario_un_nom_inconnu_dans_la_liste(self):
        self.choisir(supplement=("zzz_inconnue",))
        self.verifier(self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110"), f"run_all : code 3 : suite inconnue dans la liste : zzz_inconnue {COMPLETE}")

    def test_l_ordre_des_controles_la_garde_absente_passe_avant_l_inconnu(self):
        self.choisir(manque=("secret_scan",), supplement=("zzz_inconnue",))
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertIn(f"run_all : code 3 : garde absente de la liste : secret_scan {COMPLETE}", resultat.stdout.splitlines())
        self.assertEqual([l for l in resultat.stdout.splitlines() if l.startswith("run_all :") and "zzz_inconnue" in l], [], "un seul constat : le premier cas qui tient")


if __name__ == "__main__":
    unittest.main()
