"""
Change train-proof-time-tooling-family, tâche 2.9, DN1 et DN4 (niveau U, design D3) : `ensemble_court` ne reporte jamais une suite de masquage, que la plage touche un chemin de masquage ou non ; une plage qui ne change qu'une aide
d'un autre dossier de tests importée par une suite de la famille garde la suite, `reportees` vide. Scénarios de la spec : « Masking suite selected by a mention », « A helper of another test folder ».
Rouges avant le code de la tâche 2.10 : le code ne lit les fichiers de test du masquage que lorsque la plage touche un chemin de masquage.

    bash tests/run_all.sh preuve_arbre
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_famille_courte import GARDES, RAISON_MENTION, AvecFamille, sortie_raisons  # noqa: E402

import preuve_arbre  # noqa: E402

# le contrôle de masquage double : la plage ne touche aucun chemin de masquage (`paths` vide), mais l'ensemble de masquage du sommet compte ces fichiers de test
MASQUAGE_SANS_CHEMIN = (json.dumps({"format": 1, "paths": [], "tests": ["tests/alpha/test_a.py", "tests/famille_m/test_a.py"]}), 0)


class SuiteDeMasquageJamaisReportee(AvecFamille):
    def court(self, sommet, raisons, **doubles):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie_raisons(raisons), 0), **doubles))

    def test_scenario_suite_de_masquage_de_la_famille_nommee_par_mention_sans_chemin_de_masquage_reste(self):
        # scénario « Masking suite selected by a mention » : alpha est dans la liste de famille (aide de ce test) et dans l'ensemble de masquage
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"alpha": RAISON_MENTION}, masquage=MASQUAGE_SANS_CHEMIN)
        self.assertIsNone(raison)
        self.assertIn("alpha", court.conteneur)
        self.assertNotIn("alpha", court.reportees)

    def test_la_suite_de_masquage_reste_et_une_suite_ordinaire_de_la_famille_est_toujours_reportee(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"alpha": RAISON_MENTION, "famille_a": RAISON_MENTION}, masquage=MASQUAGE_SANS_CHEMIN)
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["alpha", *GARDES]))
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_une_suite_de_masquage_du_mac_reste_dans_la_partie_du_mac(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, raison = self.court(sommet, {"famille_m": RAISON_MENTION}, masquage=MASQUAGE_SANS_CHEMIN)
        self.assertIsNone(raison)
        self.assertIn("famille_m", court.mac)
        self.assertNotIn("famille_m", court.reportees)

    def test_la_suite_de_masquage_reste_meme_avec_un_masquage_sans_chemin_ni_mention_de_son_dossier(self):
        # la raison du sélecteur ne nomme aucun chemin du masquage : la décision tient à l'ensemble de masquage, jamais à la plage
        sommet = self.branche({"tools/copie.py": "z\n"})
        court, _ = self.court(sommet, {"alpha": "tools/copie.py (nommé par un fichier de test)"}, masquage=MASQUAGE_SANS_CHEMIN)
        self.assertIn("alpha", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_un_masquage_sans_chemin_et_sans_suite_de_masquage_dans_la_selection_ne_change_rien(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": RAISON_MENTION}, masquage=MASQUAGE_SANS_CHEMIN)
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_un_fichier_de_test_du_masquage_sans_dossier_de_suite_ne_fait_rien_reporter_de_plus(self):
        # un fichier de l'ensemble dont la suite ne se nomme pas : la règle d'avant (calcul impossible quand un chemin est touché) est conservée par les tests de test_courte.py ; sans chemin touché, aucune suite n'est visée
        sommet = self.branche({"tools/produit.py": "z\n"})
        masquage = (json.dumps({"format": 1, "paths": [], "tests": ["hors/dossier/test_x.py"]}), 0)
        court, raison = self.court(sommet, {"famille_a": RAISON_MENTION}, masquage=masquage)
        self.assertIsNone(raison)
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})


class AideDUnAutreDossierDeTests(AvecFamille):
    def court(self, sommet, raisons):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie_raisons(raisons), 0)))

    def aide_et_suite(self):
        self.ajouter_suite_de_famille("famille_c", {
            "tools/copie_c.py": "x = 1\n",
            "tests/aide_commune/aide_c.py": "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\nCOPIES = ('copie_c.py',)\n\n\n"
                                            "def poser(d):\n    for nom in COPIES:\n        shutil.copy(OUTILS / nom, d / nom)\n",
            "tests/famille_c/test_a.py": "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_commune'))\nimport aide_c\n"},
            "aide d'un autre dossier de tests")

    def test_scenario_une_branche_qui_ne_change_que_l_aide_d_un_autre_dossier_garde_la_suite_qui_l_importe(self):
        # scénario « A helper of another test folder » : l'aide n'est pas dans le dossier de tests de la suite, elle est dans son ensemble de lectures
        self.aide_et_suite()
        sommet = self.branche({"tests/aide_commune/aide_c.py": "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\nCOPIES = ('copie_c.py',)  # modifiée\n\n\n"
                               "def poser(d):\n    for nom in COPIES:\n        shutil.copy(OUTILS / nom, d / nom)\n"})
        court, raison = self.court(sommet, {"famille_c": "tests/aide_commune/aide_c.py (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["famille_c", *GARDES]))
        self.assertEqual(court.reportees, {})

    def test_un_fichier_copie_par_l_aide_d_un_autre_dossier_garde_la_suite(self):
        self.aide_et_suite()
        sommet = self.branche({"tools/copie_c.py": "x = 2\n"})
        court, raison = self.court(sommet, {"famille_c": "tools/copie_c.py (nommé par un fichier de test)"})
        self.assertIsNone(raison)
        self.assertIn("famille_c", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_une_mention_seule_d_un_autre_fichier_reste_reportee_apres_l_ajout_de_l_aide(self):
        self.aide_et_suite()
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_c": RAISON_MENTION})
        self.assertEqual(court.reportees, {"famille_c": "tools/produit.py"})


if __name__ == "__main__":
    unittest.main()
