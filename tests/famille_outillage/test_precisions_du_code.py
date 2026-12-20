"""
Précisions du code de tools/famille_outillage.py au-delà des scénarios de la spec (tests de la développeuse, change train-proof-time-tooling-family, design D2) : une constante de module posée une seule fois est un
littéral ; une suite de tests shell ne se lit pas (fermé) ; une dépendance que le dépôt déclare lui-même (en-tête PEP 723 d'un fichier de tools/) n'est pas une lecture, une autre importation qui ne se résout pas l'est
(lectures non déterminées). Vrais enfants : Git sur un dépôt jetable.

    bash tests/run_all.sh famille_outillage
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_arbre import AvecArbre  # noqa: E402

TETE = "import shutil\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\n"


class ConstantesDeModule(AvecArbre):
    def test_une_constante_posee_une_fois_jointe_a_la_racine_est_un_litteral(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", TETE + "NOM = 'copie_a.py'\n\n\ndef poser(d):\n    shutil.copy(RACINE / 'tools' / NOM, d)\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_une_constante_posee_deux_fois_n_est_pas_un_litteral(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", TETE + "NOM = 'copie_a.py'\nNOM = 'copie_b.py'\n\n\ndef poser(d):\n    shutil.copy(RACINE / 'tools' / NOM, d)\n")
        self.valider()
        self.indetermine("famille_a")

    def test_une_boucle_sur_un_tuple_de_module_ajoute_ses_fichiers(self):
        self.ecrire("tools/copie_a.py", "x = 1\n")
        self.ecrire("tools/copie_b.py", "x = 1\n")
        self.ecrire("tools/copie_c.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.py", TETE + "OUTILS = RACINE / 'tools'\nNOMS = ('copie_a.py', 'copie_b.py')\n\n\n"
                    "def poser(d):\n    for nom in NOMS:\n        shutil.copy(OUTILS / nom, d)\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py", "tools/copie_b.py"}), None))

    def test_un_dossier_de_base_pose_au_niveau_du_module_n_est_pas_une_lecture_mais_un_fichier_pose_l_est(self):
        self.ecrire("tools/hooks/pre-commit", "x\n")
        self.ecrire("tools/script_z.sh", "x\n")
        self.ecrire("tests/famille_a/test_a.py", TETE + "HOOKS = RACINE / 'tools' / 'hooks'\nSCRIPT = RACINE / 'tools' / 'script_z.sh'\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/script_z.sh"}), None))


class SuiteShellEtDependances(AvecArbre):
    def test_une_suite_qui_porte_un_test_shell_est_indeterminee(self):
        self.ecrire("tests/famille_a/test_a.py", "x = 1\n")
        self.ecrire("tests/famille_a/test_a.sh", "#!/bin/bash\ncp tools/x.sh /tmp\n")
        self.valider()
        self.indetermine("famille_a")

    def test_une_dependance_declaree_par_un_en_tete_d_un_fichier_de_tools_n_est_pas_une_lecture(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# requires-python = ">=3.11"\n# dependencies = ["pyyaml", "psycopg[binary]"]\n# ///\nimport yaml\nimport psycopg\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py"}), None))

    def test_une_importation_que_personne_ne_declare_est_indeterminee(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = ["pyyaml"]\n# ///\nimport yaml\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\nimport numpy\n")
        self.valider()
        self.indetermine("famille_a")


if __name__ == "__main__":
    unittest.main()
