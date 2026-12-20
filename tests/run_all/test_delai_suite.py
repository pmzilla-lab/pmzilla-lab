"""
reduire-gestes-auteur-session, D2 (R-20261205-35 (4)) : en session, le délai par suite RUN_ALL_SUITE_TIMEOUT suit les suites portables jusqu'au conteneur par l'option
`--delai-suite <n>` de `tools/ci_local.sh run` : dans l'appel du lanceur (faux script de la CI) et dans la ligne de l'enveloppe figée qu'il imprime. Sans la variable, aucune option.
Même fausse racine que test_session_conteneur.py et test_session_enveloppe.py (leur mise en place est reprise telle quelle, sans leurs tests).

    python3 -m unittest discover -s tests/run_all -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_session_conteneur as conteneur  # noqa: E402
import test_session_enveloppe as enveloppe  # noqa: E402

PHRASE = "run_all : délai par suite transmis au conteneur : {n} s"


def emprunter(classe, *noms):
    return {nom: getattr(classe, nom) for nom in noms}


class DelaiAuConteneur(unittest.TestCase):
    locals().update(emprunter(conteneur.SessionConteneur, "setUp", "git", "lancer", "selecteur", "appels_ci", "intactes"))

    def test_un_lancement_nomme_passe_l_option_juste_apres_run(self):
        resultat = self.lancer("alpha", "beta", "gamma", RUN_ALL_SUITE_TIMEOUT="1200")
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        self.assertEqual(self.appels_ci(), ["run --delai-suite 1200 --travail alpha gamma"])
        self.assertIn(PHRASE.format(n=1200) + "\n", resultat.stdout)

    def test_staged_passe_l_option_avant_run_index(self):
        self.selecteur(conteneur.SELECTEUR_DEUX)
        (self.racine / "tools" / "ci_ecrit").write_text("alpha")
        resultat = self.lancer("--staged", RUN_ALL_SUITE_TIMEOUT="600")
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        self.assertEqual(self.appels_ci(), ["run --delai-suite 600 --index alpha"])
        self.assertIn(PHRASE.format(n=600), resultat.stdout)

    def test_sans_la_variable_aucune_option_et_aucune_phrase(self):
        resultat = self.lancer("alpha", "gamma", RUN_ALL_SUITE_TIMEOUT=None)
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        self.assertEqual(self.appels_ci(), ["run --travail alpha gamma"])
        self.assertNotIn("délai par suite transmis", resultat.stdout)

    def test_hors_session_aucune_option(self):
        resultat = self.lancer("beta", session=None, RUN_ALL_SUITE_TIMEOUT="1200")
        self.assertEqual(self.appels_ci(), [])
        self.assertNotIn("délai par suite transmis", resultat.stdout)

    def test_un_code_2_du_conteneur_arrete_le_lancement_comme_avant(self):
        (self.racine / "tools" / "ci_code").write_text("2")
        resultat = self.lancer("alpha", RUN_ALL_SUITE_TIMEOUT="5000")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("code inattendu (2)", resultat.stdout)


class DelaiDansLaLigneDeLEnveloppe(unittest.TestCase):
    locals().update(emprunter(enveloppe.Base, "setUp", "git", "lancer", "selecteur", "appels", "preuve", "ciblee", "intactes"))
    avec_enveloppe = True

    def test_la_ligne_de_l_enveloppe_porte_l_option_et_reste_la_derniere(self):
        resultat = self.lancer("alpha", RUN_ALL_SUITE_TIMEOUT="1200")
        self.assertEqual(resultat.returncode, 10, resultat.stdout + resultat.stderr)
        lignes = resultat.stdout.rstrip("\n").split("\n")
        self.assertIn("ci_local.sh run --delai-suite 1200 --travail --worktree ~/PMZilla-Lab/worktrees/wt-essai alpha", lignes[-1])
        self.assertEqual(lignes[-2], PHRASE.format(n=1200))
        self.assertEqual(self.appels(), [], "le lanceur ne lance ni le script de la CI ni l'enveloppe")

    def test_staged_sans_preuve_la_ligne_run_index_porte_l_option(self):
        self.selecteur(enveloppe.SELECTEUR_DEUX)
        resultat = self.lancer("--staged", RUN_ALL_SUITE_TIMEOUT="900")
        self.assertEqual(resultat.returncode, 10, resultat.stdout + resultat.stderr)
        self.assertIn("ci_local.sh run --delai-suite 900 --index --worktree ~/PMZilla-Lab/worktrees/wt-essai alpha", resultat.stdout)

    def test_sans_la_variable_la_ligne_ne_change_pas(self):
        resultat = self.lancer("alpha", RUN_ALL_SUITE_TIMEOUT=None)
        self.assertEqual(resultat.returncode, 10, resultat.stdout)
        self.assertNotIn("delai-suite", resultat.stdout)
        self.assertNotIn("délai par suite transmis", resultat.stdout)


if __name__ == "__main__":
    unittest.main()
