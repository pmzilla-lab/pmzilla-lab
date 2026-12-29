"""
golem/run-all-durees-suites (R-20261221-31 : une mesure, pas un contrôle) : le lancement avant poussée écrit, pour chaque suite lancée, son nom, sa phase, son début,
sa durée en secondes et son code, dans un fichier à part : <dossier de données>/ci/avant-poussee-suites/<arbre>.json (dossier voisin, pas le dossier du relevé : le test existant test_le_releve_est_ecrit_d_un_bloc exige que ci/avant-poussee ne contienne que <arbre>.json).

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_durees_suites.py' -v

Forme fixée ici (Amelia, à dire à Ulysse si elle choisit autrement) :
  {"format": 1, "arbre": <arbre>, "suites": [{"suite": nom, "phase": "gardes"|"exigees"|"produit", "debut": <instant ISO>, "duree_s": nombre >= 0, "code": entier}, ...]}
  (le dossier du relevé ne contient toujours que <arbre>.json)
  une entrée par suite réellement lancée (une suite non lancée n'y figure pas) ; écrit aussi pour un run vert ; le relevé <arbre>.json garde exactement ses champs
  (format, arbre, base, debut, duree_s, gardes, produit, masquage, verdict, plus ceux qu'il a déjà) : aucun champ de durée par suite n'y est ajouté ; ni seuil, ni coupure, ni ordre changés.
"""
import json
import unittest
from datetime import datetime, timezone

from aide_avant_poussee import DepotFaux, LIGNE_NON_ECRIT, LIGNE_RELEVE_ROUGE, LIGNE_RELEVE_VERT, selecteur, suite_tracee

CHAMPS = {"suite", "phase", "debut", "duree_s", "code"}


class DureesParSuite(DepotFaux):
    @property
    def dossier_suites(self):
        return self.donnees / "ci" / "avant-poussee-suites"

    def fichier(self):
        return self.dossier_suites / f"{self.arbre()}.json"

    def lu(self):
        self.assertTrue(self.fichier().exists(), "fichier des durées par suite absent")
        return json.loads(self.fichier().read_text(encoding="utf-8"))

    def par_nom(self):
        return {e["suite"]: e for e in self.lu()["suites"]}

    def test_run_vert_ecrit_une_entree_par_suite_lancee_avec_phase_debut_duree_et_code(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        donnees = self.lu()
        self.assertEqual((donnees["format"], donnees["arbre"]), (1, self.arbre()))
        noms = [e["suite"] for e in donnees["suites"]]
        self.assertEqual(len(noms), len(set(noms)), "une entrée par suite")
        self.assertEqual(set(noms), self.suites_lancees())
        for entree in donnees["suites"]:
            self.assertEqual(set(entree), CHAMPS, entree)
            self.assertIn(entree["phase"], ("gardes", "exigees", "produit"))
            self.assertRegex(entree["debut"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
            self.assertIsInstance(entree["duree_s"], (int, float))
            self.assertGreaterEqual(entree["duree_s"], 0)
            self.assertEqual(entree["code"], 0)

    def test_phases_gardes_exigees_et_produit(self):
        self.ecrire_durees({"alpha": 5, "beta": 3, "gamma": 2})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        par = self.par_nom()
        self.assertEqual({par["secret_scan"]["phase"], par["identifiants_personnels"]["phase"]}, {"gardes"})
        self.assertEqual(par["alpha"]["phase"], "exigees")
        self.assertFalse({"beta", "gamma"} & set(par), par)

    def test_la_duree_mesure_le_temps_reel_de_la_suite(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, pause=1.2))
        self.valider("alpha lente")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        par = self.par_nom()
        self.assertGreaterEqual(par["alpha"]["duree_s"], 1.0)
        self.assertLess(par["identifiants_personnels"]["duree_s"], par["alpha"]["duree_s"])

    def test_run_rouge_ecrit_aussi_le_fichier_avec_le_code_non_nul_de_la_suite_rouge(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, ok=False))
        self.valider("alpha rouge")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertRegex(resultat.stdout, LIGNE_RELEVE_ROUGE)
        par = self.par_nom()
        self.assertNotEqual(par["alpha"]["code"], 0)
        self.assertEqual(par["secret_scan"]["code"], 0)

    def test_le_releve_garde_sa_forme_et_ne_recoit_aucun_champ_de_duree_par_suite(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertRegex(resultat.stdout, LIGNE_RELEVE_VERT)
        releve = self.releve()
        self.assertEqual(releve["format"], 2)
        self.assertTrue({"arbre", "base", "debut", "duree_s", "gardes", "produit", "masquage", "verdict"} <= set(releve))
        self.assertFalse({"suites", "durees", "durees_suites"} & set(releve), "la durée par suite vit dans le fichier à part")
        self.assertEqual(releve["verdict"], "vert")
        self.assertEqual([f.name for f in self.dossier_releves.iterdir()], [f"{self.arbre()}.json"])

    def test_le_fichier_est_lisible_du_seul_proprietaire(self):
        self.lancer("--avant-poussee")
        self.assertTrue(self.fichier().exists())
        self.assertEqual(self.fichier().stat().st_mode & 0o077, 0)

    def test_pas_de_fichier_quand_le_releve_n_est_pas_ecrit(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, effet="open('notes.txt', 'w').write('change')"))
        self.valider("alpha salit l'arbre")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn(LIGNE_NON_ECRIT, resultat.stdout)
        self.assertEqual(list(self.dossier_suites.glob("*")) if self.dossier_suites.exists() else [], [])

    def test_aucun_fichier_pour_un_refus_de_forme(self):
        self.ecrire("notes.txt", "modifié\n")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 2, resultat.stdout)
        self.assertEqual(list(self.dossier_releves.glob("*")) + (list(self.dossier_suites.glob("*")) if self.dossier_suites.exists() else []), [])

    def test_la_selection_et_l_ordre_sont_ceux_d_avant(self):
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha", "beta", "gamma")))
        self.valider("sélection de trois suites")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        evenements = self.evenements()
        self.assertLess(max(evenements[("fin", s)] for s in ("secret_scan", "identifiants_personnels")), min(evenements[("debut", s)] for s in ("alpha", "beta", "gamma")))
        self.assertEqual(set(self.par_nom()), {"secret_scan", "identifiants_personnels", "alpha", "beta", "gamma"})

    def test_le_debut_d_une_suite_rapide_declaree_apres_une_lente_est_son_depart_reel(self):
        # P1 de la revue d'Argus : le début est le départ réel de la suite, pas l'instant où le lanceur l'affiche (dans l'ordre déclaré, après la lente)
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha", "beta")))
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, pause=3.0))
        self.valider("alpha lente, beta rapide")
        self.ecrire_durees({"alpha": 5, "beta": 3})
        resultat = self.lancer("--avant-poussee", RUN_ALL_JOBS="3", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        evenements = self.evenements()
        # beta part avant la fin d'alpha : les deux tournent bien en parallèle
        self.assertLess(evenements[("debut", "beta")], evenements[("fin", "alpha")], "les deux suites devaient tourner en parallèle")
        debut = datetime.fromisoformat(self.par_nom()["beta"]["debut"].replace("Z", "+00:00"))
        if debut.tzinfo is None:
            debut = debut.replace(tzinfo=timezone.utc)
        reel_s = evenements[("debut", "beta")] / 1e9
        self.assertLessEqual(debut.timestamp(), reel_s + 1.0, "le début de beta est postérieur à son départ réel (instant d'affichage ?)")

    def test_une_panne_d_ecriture_des_durees_ne_change_ni_le_releve_ni_le_code(self):
        # P2 de la revue d'Argus : un fichier ordinaire à la place du dossier des durées : l'écriture échoue, la mesure seule est perdue
        self.dossier_suites.parent.mkdir(parents=True, exist_ok=True)
        self.dossier_suites.write_text("pas un dossier\n", encoding="utf-8")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertRegex(resultat.stdout, LIGNE_RELEVE_VERT)
        self.assertEqual(self.releve()["verdict"], "vert")
        self.assertEqual([f.name for f in self.dossier_releves.iterdir()], [f"{self.arbre()}.json"])
        self.assertTrue(self.dossier_suites.is_file(), "le fichier ordinaire est resté en place")


if __name__ == "__main__":
    unittest.main()
