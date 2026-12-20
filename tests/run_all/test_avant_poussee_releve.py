"""
test-strategy-simple-push, tâche 1.4 (design D3 ; R-20261216-16, Q3) : le relevé avant poussée, écrit par le lancement `--avant-poussee` lui-même, pour l'arbre exact de HEAD :
vert, garde rouge, mesure du masquage différente de sa prédiction, arbre changé pendant le lancement, un seul écrivain.

    python3 -m unittest discover -s tests/run_all -v

Le relevé est `<dossier de données du compte>/ci/avant-poussee/<arbre>.json` (40 caractères de l'arbre de HEAD), écrit en une fois (aucun reste temporaire), lisible du seul propriétaire ;
clés : format, arbre, base, debut, duree_s, gardes ([{suite, code}]), produit ({lancees, coupees}), masquage (null hors plage de masquage, sinon {etat, sommet, raisons} ; spec 8022593b9, D3), verdict (vert|rouge).
Le champ masquage est recopié de la sortie de la doublure de `python3 -I tools/porte_masquage.py verifier <branche> --json` : etat (conforme|refuse|impossible), sommet (40 caractères), raisons ;
une sortie illisible ou un code ni 0, 1 ni 4 donne {"etat": "impossible", "sommet": null, "raisons": []} ; seul « conforme » donne un relevé vert.
"""
import json
import re
import stat
import unittest

from aide_avant_poussee import (DepotFaux, LIGNE_NON_ECRIT, LIGNE_RELEVE_ROUGE, LIGNE_RELEVE_VERT, MASQUAGE, RACINE_DEPOT, doublure_porte_masquage, selecteur, suite_tracee)

CLES = {"format", "arbre", "base", "debut", "duree_s", "gardes", "produit", "heritees", "masquage", "verdict"}


class ReleveDeLArbre(DepotFaux):
    def test_relevé_vert_avec_une_suite_coupee(self):
        # ordre fixe (R-20261216-41) : le sélecteur par défaut nomme alpha seule ; beta et gamma sont le reste, seul coupable
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        m = re.search(LIGNE_RELEVE_VERT, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        arbre = self.arbre()
        self.assertTrue(arbre.startswith(m.group(1)))
        releve = self.releve()
        self.assertIsNotNone(releve, "un relevé nommé par l'arbre de HEAD")
        self.assertEqual(set(releve), CLES)
        self.assertEqual((releve["verdict"], releve["arbre"]), ("vert", arbre))
        self.assertEqual(releve["produit"], {"lancees": ["alpha"], "coupees": ["gamma", "beta"]})   # coupées par durée estimée décroissante (70 puis 60)
        self.assertEqual({g["suite"]: g["code"] for g in releve["gardes"]}, {"secret_scan": 0, "identifiants_personnels": 0})
        self.assertIsNone(releve["masquage"], "la plage ne touche pas la liste de masquage")
        self.assertGreaterEqual(releve["duree_s"], 0)
        self.assertFalse(self.appels_porte.exists(), "la doublure de la porte n'est appelée que pour une plage de masquage")

    def test_le_releve_est_ecrit_d_un_bloc_et_lisible_du_seul_proprietaire(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(self.dossier_releves.is_dir(), resultat.stdout)
        fichiers = list(self.dossier_releves.iterdir())
        self.assertEqual([f.name for f in fichiers], [f"{self.arbre()}.json"], "aucun reste temporaire")
        self.assertEqual(stat.S_IMODE(fichiers[0].stat().st_mode) & 0o077, 0)

    def test_garde_rouge_releve_rouge_et_code_1(self):
        self.ecrire("tests/identifiants_personnels/test_identifiants_personnels.py", suite_tracee("identifiants_personnels", self.journal, ok=False))
        self.valider("une garde rouge")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertRegex(resultat.stdout, LIGNE_RELEVE_ROUGE)
        releve = self.releve()
        self.assertIsNotNone(releve, "un relevé rouge est écrit aussi")
        self.assertEqual(releve["verdict"], "rouge")
        codes = {g["suite"]: g["code"] for g in releve["gardes"]}
        self.assertNotEqual(codes["identifiants_personnels"], 0)
        self.assertEqual(codes["secret_scan"], 0)

    def test_une_suite_de_produit_rouge_rend_le_releve_rouge(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, ok=False))
        self.valider("un produit rouge")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.releve()["verdict"], "rouge")


class ReleveDeMasquage(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("mothra/masquage/regle.py", "x = 1\n")
        self.valider("un chemin du masquage")

    def test_porte_conforme_releve_vert_avec_etat_sommet_raisons(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        releve = self.releve()
        self.assertIsNotNone(releve, resultat.stdout)
        self.assertEqual(releve["verdict"], "vert")
        self.assertEqual(set(releve["masquage"]), {"etat", "sommet", "raisons"})
        self.assertEqual(releve["masquage"], {"etat": "conforme", "sommet": "0" * 40, "raisons": []})
        self.assertTrue(set(MASQUAGE) <= {g["suite"] for g in releve["gardes"]})
        appels = self.appels_porte.read_text().splitlines() if self.appels_porte.exists() else []
        self.assertEqual(len(appels), 1, appels)
        self.assertRegex(appels[0], r"^verifier feat/x --json$")

    def test_porte_refusee_releve_rouge_avec_etat_sommet_raisons(self):
        self.ecrire("tools/porte_masquage.py", doublure_porte_masquage(self.appels_porte, etat="refuse"))
        self.valider("la porte refuse : la mesure diffère de la prédiction")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        releve = self.releve()
        self.assertEqual(releve["verdict"], "rouge")
        self.assertEqual(releve["masquage"], {"etat": "refuse", "sommet": "0" * 40, "raisons": ["masquage-mesure-ecart"]})
        self.assertTrue(all(g["code"] == 0 for g in releve["gardes"]), "les gardes sont vertes : seul l'écart de mesure rend rouge")

    def _porte_illisible(self, corps):
        self.ecrire("tools/porte_masquage.py", corps)
        self.valider("la porte ne répond pas comme prévu")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        releve = self.releve()
        self.assertIsNotNone(releve, resultat.stdout)
        self.assertEqual(releve["verdict"], "rouge")
        self.assertEqual(releve["masquage"], {"etat": "impossible", "sommet": None, "raisons": []})

    def test_sortie_illisible_de_la_porte_releve_rouge_impossible(self):
        self._porte_illisible("import sys\nprint('pas du json')\nsys.exit(0)\n")

    def test_code_inattendu_de_la_porte_releve_rouge_impossible(self):
        self._porte_illisible("import sys\nprint('{}')\nsys.exit(7)\n")


class ReleveNonEcrit(DepotFaux):
    def test_un_fichier_suivi_change_pendant_le_lancement_n_ecrit_aucun_releve(self):
        effet = f"open({str(self.racine / 'notes.txt')!r}, 'w').write('change pendant le lancement')"
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, effet=effet))
        self.valider("une suite qui modifie un fichier suivi")
        arbre = self.arbre()
        resultat = self.lancer("--avant-poussee")
        self.assertIn(LIGNE_NON_ECRIT, resultat.stdout)
        self.assertFalse((self.dossier_releves / f"{arbre}.json").exists())
        self.assertNotRegex(resultat.stdout, r"relevé avant poussée écrit")

    def test_un_fichier_non_suivi_cree_pendant_le_lancement_n_ecrit_aucun_releve(self):
        effet = f"open({str(self.racine / 'sali.txt')!r}, 'w').write('x')"
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, effet=effet))
        self.valider("une suite qui salit le worktree")
        resultat = self.lancer("--avant-poussee")
        self.assertIn(LIGNE_NON_ECRIT, resultat.stdout)
        self.assertIsNone(self.releve())

    def test_un_ancien_releve_du_meme_arbre_n_est_ni_efface_ni_remplace_par_un_lancement_refuse(self):
        self.ecrire("notes.txt", "sale\n")
        self.dossier_releves.mkdir(parents=True)
        (self.dossier_releves / f"{self.arbre()}.json").write_text("{}")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 2, resultat.stdout)
        self.assertEqual((self.dossier_releves / f"{self.arbre()}.json").read_text(), "{}")


if __name__ == "__main__":
    unittest.main()
