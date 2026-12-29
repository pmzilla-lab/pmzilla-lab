"""
Tests of the product's grouped migrations gesture (migrations_groupees.zsh), assertions unchanged (design D5, D7 point 6).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers_product_masquage import (CODE_ARRET, GABARIT, MIGR, P, TETE, QUEUE, AfterNameInAddress, Arret, AvecDossier, Bloc, Commun, MasqueEtendu, Valeurs, bloc, q)  # noqa: E402


class MasqueEtenduMigrations(MasqueEtendu, AvecDossier):
    gabarit = MIGR


class ValeursMigrations(Valeurs, AvecDossier):
    gabarit = MIGR


class ArretMigrations(Arret, AvecDossier):
    gabarit = MIGR


class BlocMigrations(Bloc, AvecDossier):
    gabarit = MIGR

    def test_le_bloc_est_celui_du_gabarit(self):
        self.assertEqual(bloc(MIGR.read_text(encoding="utf-8")), bloc(GABARIT.read_text(encoding="utf-8")))


class Etape(Commun, AvecDossier):
    """etape() of the grouped migrations gesture: its function is copied out of the script's body."""
    gabarit = MIGR

    def fonctions(self) -> str:
        texte = MIGR.read_text(encoding="utf-8")
        debut = texte.index("keep_rehearsal_messages() {")
        fin = texte.index("\n}\n", texte.index("\netape() {")) + 3
        return texte[debut:fin]

    def test_etape_imprime_la_ligne_masquee(self):
        for blanc in (True, False):
            with self.subTest(blanc=blanc):
                corps = f"{self.fonctions()}\netape essai true {P}={TETE}{QUEUE} image-visible || sortir 1\nsortir 0"
                code, sortie, journaux = self.jouer(corps, blanc)
                self.assert_cachee(sortie, journaux, "etape")
                self.assertIn("***", journaux)
                self.assertIn("image-visible", journaux)
                self.assertEqual(code, 0, sortie)

    def test_etape_s_arrete_quand_le_masquage_echoue(self):
        lance = self.base / "lance"
        for blanc in (True, False):
            with self.subTest(blanc=blanc):
                corps = f"{self.fonctions()}\nmasquer() {{ return 1 }}\netape essai touch {q(str(lance))} {TETE}{QUEUE} || sortir 1\nsortir 0"
                code, sortie, journaux = self.jouer(corps, blanc)
                self.assert_cachee(sortie, journaux, "etape")
                self.assertFalse(lance.exists())
                self.assertNotIn(str(lance), journaux)
                self.assertEqual(code, CODE_ARRET, sortie)


class CodeSeptAnnonce(unittest.TestCase):
    """Review point 3: both lists of exit codes of the grouped migrations gesture name code 7."""

    def test_l_en_tete_et_le_message_d_usage_citent_le_code_7(self):
        lignes = MIGR.read_text(encoding="utf-8").split("\n")
        listes = {"en_tete": [x for x in lignes if x.startswith("#") and "Codes : 0 ok" in x], "usage": [x for x in lignes if "usage : migrations_groupees.zsh" in x]}
        for nom, trouvees in listes.items():
            with self.subTest(liste=nom):
                self.assertEqual(len(trouvees), 1)
                self.assertIn(", 7 ", trouvees[0])


class MigrationsTest(AfterNameInAddress, AvecDossier):
    gabarit = MIGR


if __name__ == "__main__":
    unittest.main()
