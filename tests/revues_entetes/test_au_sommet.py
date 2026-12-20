"""Sous-commande `au-sommet` de tools/revues_entetes.py (change test-strategy-protected-merge, design D2 étape 10 ; tâche 2.2) : 0 quand la revue complète est enregistrée au sommet exact, 1 sinon,
2 pour un sommet qui n'est pas de 40 hexadécimaux minuscules. Tout se passe sur un dossier jetable (--dossier) : aucun test ne lit le vrai dossier des brouillons.

    bash tests/run_all.sh revues_entetes
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import revues_entetes  # noqa: E402

SOMMET = "0123456789abcdef0123456789abcdef01234567"


def entete(sommet=SOMMET, forme="complete", modele="opus", verdict="passe", bloquants="0"):
    return f"revue : forme={forme} ; modele={modele} ; sommet={sommet} ; verdict={verdict} ; bloquants={bloquants}"


class AuSommet(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(os.path.realpath(tempfile.mkdtemp(prefix="au-sommet-")))
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)

    def revue(self, premiere, nom="revue.md"):
        (self.dossier / nom).write_text(premiere + "\n", encoding="utf-8")

    def lance(self, *args):
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = revues_entetes.main(["au-sommet", *args])
        return code, sortie.getvalue(), erreur.getvalue()

    def test_revue_complete_au_sommet_exact_donne_0_sans_rien_imprimer(self):
        self.revue(entete())
        code, sortie, _ = self.lance(SOMMET, "--dossier", str(self.dossier))
        self.assertEqual((code, sortie), (0, ""))

    def test_un_sommet_plus_recent_donne_1(self):
        self.revue(entete())
        self.assertEqual(self.lance("f" * 40, "--dossier", str(self.dossier))[0], 1)

    def test_une_revue_qui_n_est_pas_complete_opus_passe_donne_1(self):
        for cas in (entete(forme="ordinaire"), entete(modele="sonnet"), entete(verdict="a-corriger", bloquants="2")):
            with self.subTest(cas=cas):
                self.revue(cas)
                self.assertEqual(self.lance(SOMMET, "--dossier", str(self.dossier))[0], 1)

    def test_aucune_revue_ou_dossier_vide_donne_1(self):
        self.assertEqual(self.lance(SOMMET, "--dossier", str(self.dossier))[0], 1)

    def test_un_sommet_qui_n_est_pas_exact_donne_2(self):
        self.revue(entete())
        for sommet in ("", "0123456789ab", SOMMET.upper(), SOMMET + "0", "zz" * 20):
            with self.subTest(sommet=sommet):
                self.assertEqual(self.lance(sommet, "--dossier", str(self.dossier))[0], 2)

    def test_sans_sommet_donne_2(self):
        self.assertEqual(self.lance()[0], 2)

    def test_help_et_option_inconnue_donnent_2_jamais_0(self):
        # F7 (revue d'Argus tour 1) : 0 veut dire « revue enregistrée » ; --help (SystemExit(0) d'argparse) ne doit jamais le rendre
        for args in (("--help",), ("-h",), (SOMMET, "--help"), (SOMMET, "--inconnue"), (SOMMET, "--dossier")):
            with self.subTest(args=args):
                self.assertEqual(self.lance(*args)[0], 2)


if __name__ == "__main__":
    unittest.main()
