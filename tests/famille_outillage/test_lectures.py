"""
Change train-proof-time-tooling-family, design D2 (R-20261206-89), interface I1 : `famille_outillage.lectures(repo, tip, suite)` rend les chemins du dépôt qu'une suite lit vraiment au sommet, ou
`lectures non déterminées` ; jamais d'exception. Un test par scénario de la spec `tooling-test-runner` (nommé dans le nom du test), puis les précisions de la règle 4 du design.
Vrais enfants : Git sur un dépôt jetable ; les fichiers du faux arbre sont lus au sommet, sans être exécutés.

    bash tests/run_all.sh famille_outillage
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_arbre import AIDE_FORME_REELLE, RAISON, AvecArbre, module  # noqa: E402


class ScenariosDeLaSpec(AvecArbre):
    def test_scenario_module_copie_declaration_lue_sans_liste_a_la_main(self):
        # scénario « A copied product module »
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tools/jamais_copie.py", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n"
                    "COPIES = ('copie_a.py',)\n\n\ndef poser(destination):\n    for nom in COPIES:\n        shutil.copy(OUTILS / nom, destination / nom)\n")
        self.ecrire("tests/famille_a/test_a.py", "import unittest\nfrom aide_a import poser\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_scenario_script_lance_par_son_chemin_depuis_la_racine(self):
        # scénario « A script run by its repository path »
        self.ecrire("tools/script_z.sh", "#!/bin/bash\n")
        self.ecrire("tests/famille_a/aide_a.py", "import subprocess\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                    "def lancer():\n    return subprocess.run(['bash', str(RACINE / 'tools' / 'script_z.sh')])\n")
        self.ecrire("tests/famille_a/test_a.py", "from aide_a import lancer\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/script_z.sh"}), None))

    def test_scenario_boucle_sur_la_declaration_par_un_copieur_de_la_classe(self):
        # scénario « A loop over the copy declaration » : la forme d'une aide de suite de tests
        for nom in ("copie_a.py", "sous/copie_b.sh", "copie_c.py", "hors_declaration.py"):
            self.ecrire(f"tools/{nom}", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", AIDE_FORME_REELLE)
        self.ecrire("tests/famille_a/test_a.py", "from aide_a import Depot\n")
        self.valider()
        lu, raison = self.lectures("famille_a")
        self.assertIsNone(raison, "la boucle sur la déclaration n'est jamais « lectures non déterminées »")
        self.assertEqual(lu, frozenset({"tools/copie_a.py", "tools/sous/copie_b.sh", "tools/copie_c.py"}))

    def test_scenario_copie_dont_la_source_n_est_pas_un_litteral(self):
        # scénario « A copy whose source is not a literal »
        self.ecrire("tests/famille_a/test_a.py", "import os\nimport shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                    "def copier_choisi(destination):\n    nom = os.environ['NOM_A_COPIER']\n    shutil.copy(RACINE / 'tools' / nom, destination)\n")
        self.valider()
        self.indetermine("famille_a")

    def test_scenario_declaration_construite_par_un_appel(self):
        # scénario « A declaration not made of literals »
        self.ecrire("tests/famille_a/aide_a.py", "import os\nCOPIES = tuple(sorted(os.listdir('.')))\n")
        self.ecrire("tests/famille_a/test_a.py", "import aide_a\n")
        self.valider()
        self.indetermine("famille_a")


class DeclarationsEtImports(AvecArbre):
    def test_toute_variable_de_module_dont_le_nom_contient_copies_et_ses_concatenations(self):
        for nom in ("copie_a.py", "copie_b.py", "copie_c.py", "copie_d.py"):
            self.ecrire(f"tools/{nom}", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "COPIES_SCRIPT = ('copie_a.py',)\nCOPIES_MODULE = ('copie_b.py',) + ('copie_c.py',)\nOUTILS_COPIES = COPIES_SCRIPT + ('copie_d.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import aide_a\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({f"tools/copie_{x}.py" for x in "abcd"}), None))

    def test_imports_de_tools_transitifs_depuis_les_tests_et_depuis_les_modules_copies(self):
        self.ecrire("tools/outil_a.py", "import outil_b\n")
        self.ecrire("tools/outil_b.py", "x = 1\n")
        self.ecrire("tools/copie_a.py", "from outil_f import g\n")
        self.ecrire("tools/outil_f.py", "def g():\n    pass\n")
        self.ecrire("tools/non_importe.py", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "COPIES = ('copie_a.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import os\nimport unittest\nimport aide_a\nfrom outil_a import quelque_chose\n")
        self.valider()
        lu, raison = self.lectures("famille_a")
        self.assertIsNone(raison)
        self.assertEqual(lu, frozenset({"tools/outil_a.py", "tools/outil_b.py", "tools/copie_a.py", "tools/outil_f.py"}))

    def test_une_aide_d_un_autre_dossier_de_tests_importee_apres_un_sys_path_est_resolue(self):
        # la forme des suites qui importent une aide commune
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/aide_commune/aide_c.py", "COPIES = ('copie_a.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_commune'))\nfrom aide_c import COPIES\n")
        self.valider()
        # DN4 (R-20261207-79) : l'aide elle-même est dans l'ensemble, avec ce qu'elle copie
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tests/aide_commune/aide_c.py", "tools/copie_a.py"}), None))

    def homonymes(self, avec_aide_propre):
        """Deux aides homonymes (aide_depot.py) dans deux dossiers de tests, aux COPIES différentes ; la suite insère l'un des deux dans sys.path puis l'importe."""
        for nom in ("copie_a.py", "copie_b.py", "copie_c.py"):
            self.ecrire(f"tools/{nom}", "x = 1\n")
        self.ecrire("tests/aide_x/aide_depot.py", "COPIES = ('copie_a.py',)\n")
        self.ecrire("tests/aide_y/aide_depot.py", "COPIES = ('copie_b.py',)\n")
        if avec_aide_propre:
            self.ecrire("tests/famille_a/aide_depot.py", "COPIES = ('copie_c.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_y'))\nimport aide_depot\n")
        self.valider()

    def assertUnionOuIndetermine(self, union):
        lu, raison = self.lectures("famille_a")
        if raison is not None:
            self.assertEqual((lu, raison), (None, RAISON))
        else:
            self.assertEqual(lu, union, "deux aides homonymes : l'union des lectures, jamais celle d'un seul homonyme")

    def test_deux_aides_homonymes_dans_deux_dossiers_de_tests_donnent_l_union_ou_lectures_non_determinees(self):
        # l'inventaire relève deux aide_depot.py (finish_checks, preuve_mecanique), chacune importée par l'autre suite : choisir le mauvais homonyme sous-estime les lectures
        self.homonymes(avec_aide_propre=False)
        # DN4 : les deux aides homonymes, fichiers compris, sont dans l'ensemble
        self.assertUnionOuIndetermine(frozenset({"tools/copie_a.py", "tools/copie_b.py", "tests/aide_x/aide_depot.py", "tests/aide_y/aide_depot.py"}))

    def test_un_homonyme_dans_le_dossier_de_la_suite_et_un_autre_ailleurs_donnent_l_union_ou_lectures_non_determinees(self):
        self.homonymes(avec_aide_propre=True)
        self.assertUnionOuIndetermine(frozenset({"tools/copie_a.py", "tools/copie_b.py", "tools/copie_c.py", "tests/aide_x/aide_depot.py", "tests/aide_y/aide_depot.py"}))

    def test_un_dossier_copie_en_entier_met_chaque_fichier_dessous_dans_l_ensemble(self):
        self.ecrire("tools/hooks/pre-commit", "x\n")
        self.ecrire("tools/hooks/sous/reference", "x\n")
        self.ecrire("tools/hooks_autres/intrus", "x\n")
        self.ecrire("tests/famille_a/test_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                    "def poser(d):\n    shutil.copytree(RACINE / 'tools' / 'hooks', d)\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/hooks/pre-commit", "tools/hooks/sous/reference"}), None))

    def test_un_chemin_litteral_construit_depuis_la_racine_dans_un_fichier_de_test(self):
        self.ecrire("tools/lisez.sh", "x\n")
        self.ecrire("tests/famille_a/test_a.py", "from pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nTEXTE = (RACINE / 'tools' / 'lisez.sh').read_text()\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/lisez.sh"}), None))

    def test_un_nom_seulement_cite_dans_un_texte_n_est_pas_une_lecture(self):
        # la mention seule (chaîne, commentaire) n'est jamais une lecture : c'est ce que la règle de contact du court reporte à la nuit
        self.ecrire("tools/produit.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", '"""Cite tools/produit.py et produit sans le lire."""\n# tools/produit.py\nNOM = "tools/produit.py"\n')
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))


class CopiesEtPrecisions(AvecArbre):
    def test_une_source_sans_nom_de_racine_n_est_pas_une_lecture_du_depot(self):
        self.ecrire("tests/famille_a/test_a.py", "import shutil\nimport tempfile\nfrom pathlib import Path\n\n\n"
                    "def poser(d):\n    source = Path(tempfile.mkdtemp()) / 'fixture.txt'\n    shutil.copy(source, d)\n    shutil.copy(d / 'x', d / 'y')\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_un_copieur_d_un_niveau_est_juge_a_chaque_appel_sur_l_argument_donne(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n\n\n"
                    "class Depot:\n    def copier(self, source, chemin):\n        shutil.copy(source, chemin)\n\n    def poser(self):\n        self.copier(OUTILS / 'copie_a.py', 'ici')\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_un_copieur_d_un_copieur_donne_lectures_non_determinees(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n\n\n"
                    "class Depot:\n    def copier(self, source, chemin):\n        shutil.copy(source, chemin)\n\n"
                    "    def copier_deux(self, source, chemin):\n        self.copier(source, chemin)\n\n    def poser(self):\n        self.copier_deux(OUTILS / 'copie_a.py', 'ici')\n")
        self.valider()
        self.indetermine("famille_a")

    def test_un_appel_cp_dont_la_source_est_un_litteral_est_une_lecture(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", "import subprocess\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n\n\n"
                    "def poser(d):\n    subprocess.run(['cp', str(RACINE / 'tools' / 'copie_a.py'), str(d)])\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_le_texte_d_un_script_ecrit_par_une_aide_n_est_pas_analyse(self):
        self.ecrire("tests/famille_a/test_a.py", "SCRIPT = '''#!/bin/bash\ncp tools/$1 dest\n'''\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_une_boucle_sur_un_tuple_litteral_ajoute_ses_fichiers(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tools/copie_b.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n\n\n"
                    "def poser(d):\n    for nom in ('copie_a.py', 'copie_b.py'):\n        shutil.copy(OUTILS / nom, d)\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py", "tools/copie_b.py"}), None))


class ReponseFermee(AvecArbre):
    def test_un_fichier_qui_ne_se_lit_pas_donne_lectures_non_determinees(self):
        self.ecrire("tests/famille_a/test_a.py", "def casse(:\n")
        self.valider()
        self.indetermine("famille_a")

    def test_un_import_qui_ne_se_resout_ni_dans_tools_ni_dans_tests_ni_dans_la_bibliotheque_standard(self):
        self.ecrire("tests/famille_a/test_a.py", "import os\nimport unittest\nimport module_introuvable_xyz\n")
        self.valider()
        self.indetermine("famille_a")

    def test_la_bibliotheque_standard_se_resout(self):
        self.ecrire("tests/famille_a/test_a.py", "import os\nimport re\nimport shutil\nimport subprocess\nimport sys\nimport unittest\nfrom pathlib import Path\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_une_suite_sans_dossier_au_sommet_donne_lectures_non_determinees_sans_exception(self):
        self.ecrire("tests/autre/test_a.py", "x = 1\n")
        self.valider()
        self.indetermine("famille_inconnue")

    def test_un_depot_illisible_ou_un_sommet_inconnu_donne_lectures_non_determinees_sans_exception(self):
        self.ecrire("tests/famille_a/test_a.py", "x = 1\n")
        self.valider()
        self.assertEqual(module().lectures(self.dossier / "absent", "HEAD", "famille_a"), (None, RAISON))
        self.indetermine("famille_a", tip="0" * 40)

    def test_la_lecture_se_fait_au_sommet_jamais_dans_le_dossier_de_travail(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "COPIES = ('copie_a.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import aide_a\n")
        ancien = self.valider("avant")
        self.ecrire("tools/copie_b.py", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "COPIES = ('copie_a.py', 'copie_b.py')\n")   # non validé : ne compte pas
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))
        self.valider("apres")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py", "tools/copie_b.py"}), None))
        self.assertEqual(self.lectures("famille_a", tip=ancien), (frozenset({"tools/copie_a.py"}), None))

    def test_la_fonction_ne_consulte_pas_la_liste_de_famille(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/suites_outillage.txt", "# famille\nune_autre # raison\n")
        self.ecrire("tests/hors_famille/aide_a.py", "COPIES = ('copie_a.py',)\n")
        self.ecrire("tests/hors_famille/test_a.py", "import aide_a\n")
        self.valider()
        self.assertEqual(self.lectures("hors_famille"), (frozenset({"tools/copie_a.py"}), None))

    def test_l_ensemble_est_un_frozenset_de_chemins_relatifs_a_la_racine(self):
        self.ecrire("tools/sous/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", "COPIES = ('sous/copie_a.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import aide_a\n")
        self.valider()
        lu, _ = self.lectures("famille_a")
        self.assertIsInstance(lu, frozenset)
        self.assertEqual(lu, frozenset({"tools/sous/copie_a.py"}))


class ListeDeFamille(AvecArbre):
    def test_la_liste_lue_au_sommet_sans_commentaires_ni_lignes_vides_triee(self):
        self.ecrire("tests/suites_outillage.txt", "# la famille de l'outillage\n\nzeta # raison z\n  alpha # raison a  \n\n# fin\nmilieu # raison m\n")
        self.valider()
        self.assertEqual(module().famille(self.depot, "HEAD"), (("alpha", "milieu", "zeta"), None))

    def test_une_liste_absente_au_sommet_est_un_calcul_impossible(self):
        self.ecrire("tests/autre.txt", "x\n")
        self.valider()
        self.assertEqual(module().famille(self.depot, "HEAD"), (None, "calcul impossible"))

    def test_un_depot_illisible_est_un_calcul_impossible_sans_exception(self):
        self.assertEqual(module().famille(self.dossier / "absent", "HEAD"), (None, "calcul impossible"))

    def test_la_liste_se_lit_au_sommet_pas_dans_le_dossier_de_travail(self):
        self.ecrire("tests/suites_outillage.txt", "alpha # a\n")
        self.valider()
        self.ecrire("tests/suites_outillage.txt", "alpha # a\nbeta # b\n")
        self.assertEqual(module().famille(self.depot, "HEAD"), (("alpha",), None))


if __name__ == "__main__":
    unittest.main()
