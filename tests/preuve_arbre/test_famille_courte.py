"""
Change train-proof-time-tooling-family, design D3 et interface I2 (niveau U, parties conteneur puis Mac) : `ensemble_court` garde une suite de la famille de l'outillage seulement quand la plage touche son dossier de tests, un fichier qu'elle lit
vraiment (`famille_outillage.lectures`), ou un chemin de la liste de l'outillage protégé ; sinon il la reporte (`EnsembleCourt.reportees`). Scénarios de la spec `tooling-test-runner` : « Product file mentioned only »,
« Family suite of the Mac list mentioned only », « Product file copied », « Read set undetermined », « Tooling touched ». Vrais enfants : Git sur un dépôt jetable et le vrai module des lectures ; faux sélecteur
et faux contrôle de masquage (dossier d'outils jetable).

    bash tests/run_all.sh preuve_arbre
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_famille_courte import GARDES, GARDE_RAISON, RAISON_MENTION, AvecFamille, sortie_raisons  # noqa: E402

import preuve_arbre  # noqa: E402

AUTRE = "tools/produit.py (nommé par un fichier de test)"


class Conteneur(AvecFamille):
    def court(self, sommet, raisons, **doubles):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie_raisons(raisons), 0), **doubles))

    def test_scenario_fichier_produit_seulement_cite_la_suite_de_famille_est_reportee_les_autres_restent(self):
        # scénario « Product file mentioned only »
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"famille_a": RAISON_MENTION, "zeta": RAISON_MENTION})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["zeta", *GARDES]))
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_scenario_fichier_produit_copie_la_suite_de_famille_reste(self):
        # scénario « Product file copied »
        sommet = self.branche({"tools/copie.py": "z\n"})
        court, raison = self.court(sommet, {"famille_a": "tools/copie.py (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["famille_a", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_scenario_script_lance_par_son_chemin_la_branche_qui_le_change_garde_la_suite(self):
        # scénario « A script run by its repository path » (seconde moitié) : une suite de la famille lance tools/script_z.sh par un chemin littéral ; la plage le change : la suite reste, rien n'est reporté
        self.ajouter_suite_de_famille("famille_c", {
            "tools/script_z.sh": "#!/bin/bash\n",
            "tests/famille_c/aide_c.py": "import subprocess\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                                         "def lancer():\n    return subprocess.run(['bash', str(RACINE / 'tools' / 'script_z.sh')])\n",
            "tests/famille_c/test_a.py": "from aide_c import lancer\n"}, "lance un script par son chemin")
        sommet = self.branche({"tools/script_z.sh": "#!/bin/bash\necho modifié\n"})
        court, raison = self.court(sommet, {"famille_c": "tools/script_z.sh (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["famille_c", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_scenario_lectures_non_determinees_la_suite_reste(self):
        # scénario « Read set undetermined »
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"famille_b": RAISON_MENTION})
        self.assertIsNone(raison)
        self.assertIn("famille_b", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_scenario_dossier_de_tests_touche_la_suite_reste(self):
        # scénario « Tooling touched » : le dossier de tests de la suite
        sommet = self.branche({"tests/famille_a/test_b.py": "x = 1\n"})
        court, raison = self.court(sommet, {"famille_a": "tests/famille_a/test_b.py (dans le dossier de la suite)"})
        self.assertIsNone(raison)
        self.assertIn("famille_a", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_scenario_dossier_de_tests_d_une_suite_de_famille_touche_garde_chaque_suite_de_famille_qu_il_selectionne(self):
        # scénario « Tooling touched » : WHEN a branch changes a file under the test folder of a family suite, THEN every family suite selected by that path stays
        self.ajouter_suite_de_famille("famille_c", {"tests/famille_c/test_a.py": "x = 1\n"}, "suite sans lecture de tools/")
        sommet = self.branche({"tests/famille_a/aide_a.py": "x = 2\n"})
        court, raison = self.court(sommet, {"famille_c": "tests/famille_a/aide_a.py (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["famille_c", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_scenario_chemin_de_l_outillage_protege_touche_chaque_suite_de_famille_selectionnee_reste(self):
        # scénario « Tooling touched » : un chemin de tools/finish_protected.txt
        sommet = self.branche({"tools/garde_y.py": "z\n"})
        court, raison = self.court(sommet, {"famille_a": "tools/garde_y.py (nommé par un fichier de test)", "famille_b": "tools/garde_y.py (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["famille_a", "famille_b", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_une_suite_du_masquage_n_est_jamais_reportee(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": ["tests/alpha/test_a.py"]}), 0)
        court, raison = self.court(sommet, {}, masquage=masquage)
        self.assertIsNone(raison)
        self.assertIn("alpha", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_une_suite_du_masquage_nommee_aussi_par_simple_mention_n_est_pas_reportee(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": ["tests/alpha/test_a.py"]}), 0)
        court, _ = self.court(sommet, {"alpha": "db/m.sql (nommé par un fichier de test)"}, masquage=masquage)
        self.assertIn("alpha", court.conteneur)
        self.assertNotIn("alpha", court.reportees)

    def test_une_garde_toujours_selectionnee_de_la_famille_n_est_jamais_reportee(self):
        # secret_scan est dans la liste de famille : une garde reste, quelle que soit la plage
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": RAISON_MENTION, "secret_scan": RAISON_MENTION})
        self.assertIn("secret_scan", court.conteneur)
        self.assertNotIn("secret_scan", court.reportees)

    def test_reportees_nomme_le_premier_chemin_de_la_plage_dans_l_ordre_des_octets_que_la_raison_nomme(self):
        sommet = self.branche({"tools/produit.py": "z\n", "tools/copie_zz.py": "z\n", "tools/aaa_autre.py": "z\n"})
        raison = "tools/produit.py (nommé par un fichier de test) ; tools/copie_zz.py (nommé par un fichier de test)"
        court, _ = self.court(sommet, {"famille_a": raison})
        self.assertEqual(court.reportees, {"famille_a": "tools/copie_zz.py"})

    def test_un_chemin_de_la_raison_hors_de_la_plage_n_est_pas_retenu(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": "tools/absent_de_la_plage.py (nommé) ; tools/produit.py (nommé)"})
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_aucune_suite_reportee_donne_un_dictionnaire_vide_jamais_none(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, _ = self.court(sommet, {"zeta": "tools/x.py (nommé)"})
        self.assertEqual(court.reportees, {})

    def test_aucune_suite_n_est_a_la_fois_reportee_et_dans_un_ensemble(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": RAISON_MENTION, "famille_m": RAISON_MENTION, "zeta": RAISON_MENTION})
        self.assertTrue(set(court.reportees))
        self.assertEqual(set(court.reportees) & (set(court.conteneur) | set(court.mac)), set())

    def test_la_construction_a_deux_champs_reste_valide_et_reportees_vaut_none(self):
        court = preuve_arbre.EnsembleCourt(["a"], ["b"])
        self.assertEqual((court.conteneur, court.mac, court.reportees), (["a"], ["b"], None))
        self.assertEqual(preuve_arbre.EnsembleCourt._fields, ("conteneur", "mac", "reportees"))

    def test_sans_famille_selectionnee_l_ensemble_est_celui_d_avant(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, raison = self.court(sommet, {"zeta": "tools/x.py (nommé)", "backlog": "tools/x.py (nommé)"})   # deux suites absentes de la liste de famille
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["zeta", "backlog", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_la_liste_de_famille_illisible_au_sommet_est_un_calcul_impossible(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        self.git("rm", "-q", "tests/suites_outillage.txt")
        self.valider("sans liste")
        sommet = self.git("rev-parse", "HEAD")
        self.assertEqual(self.court(sommet, {"famille_a": RAISON_MENTION}), (None, "calcul impossible"))

    def test_la_liste_de_l_outillage_protege_illisible_au_sommet_est_un_calcul_impossible(self):
        # la liste des chemins du runner est retirée avec l'ancien (test-strategy-old-removal) : seule reste la liste protégée
        for liste in ("tools/finish_protected.txt",):
            with self.subTest(liste=liste):
                self.git("checkout", "-q", "-B", "br", self.base)
                self.git("rm", "-q", liste)
                self.valider("sans " + liste)
                sommet = self.git("rev-parse", "HEAD")
                self.assertEqual(self.court(sommet, {"famille_a": RAISON_MENTION}), (None, "calcul impossible"))


class PartieMac(AvecFamille):
    def court(self, sommet, raisons):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie_raisons(raisons), 0)))

    def test_scenario_suite_de_famille_du_mac_citee_seulement_quitte_la_partie_mac_et_est_reportee(self):
        # scénario « Family suite of the Mac list mentioned only »
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"famille_m": RAISON_MENTION, "hooks": RAISON_MENTION})
        self.assertIsNone(raison)
        self.assertNotIn("famille_m", court.mac)
        self.assertNotIn("famille_m", court.conteneur)
        self.assertEqual(court.mac, ["hooks"], "une suite du Mac hors famille reste")
        self.assertEqual(court.reportees, {"famille_m": "tools/produit.py"})

    def test_une_suite_de_famille_du_mac_dont_le_dossier_de_tests_est_touche_reste_dans_la_partie_mac(self):
        sommet = self.branche({"tests/famille_m/test_b.py": "x = 1\n"})
        court, _ = self.court(sommet, {"famille_m": "tests/famille_m/test_b.py (dans le dossier de la suite)"})
        self.assertEqual(court.mac, ["famille_m"])
        self.assertEqual(court.reportees, {})

    def test_la_suite_du_mac_reportee_et_la_suite_du_conteneur_reportee_sont_dans_le_meme_dictionnaire(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_m": RAISON_MENTION, "famille_a": RAISON_MENTION})
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py", "famille_m": "tools/produit.py"})
        self.assertEqual(court.mac, [])


class LigneDeCommande(AvecFamille):
    """`--courte` avec le vrai sélecteur (les mots « produit » et « copie » des fichiers de test nomment tools/produit.py et tools/copie.py)."""

    def test_la_deuxieme_ligne_reportees_est_triee_par_suite_et_nomme_le_chemin(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        r = self.cli_lab("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["courte : identifiants_personnels secret_scan · mac aucune",
                                                 "reportees : famille_a=tools/produit.py,famille_m=tools/produit.py"])

    def test_sans_suite_reportee_une_seule_ligne(self):
        sommet = self.branche({"tools/copie.py": "z\n"})
        r = self.cli_lab("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1, r.stdout)
        self.assertNotIn("reportees", r.stdout)

    def test_avec_arbre_pas_de_deuxieme_ligne(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, "identifiants_personnels,secret_scan")
        r = self.cli_lab("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout), (0, "courte\n"), r.stderr)

    def test_une_ligne_d_index_qui_couvre_plus_que_l_ensemble_court_est_valable_avec_une_suite_reportee_en_plus(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, "identifiants_personnels,secret_scan,famille_a")   # couvre plus que l'ensemble court : valable
        r = self.cli_lab("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout), (0, "courte\n"), r.stderr)


if __name__ == "__main__":
    unittest.main()
