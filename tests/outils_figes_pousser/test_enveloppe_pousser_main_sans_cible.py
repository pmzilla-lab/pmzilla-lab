"""
Branche fix/porte-nouvelle (R-20261212-73 remplace R-20261212-57) : LA FORME `revert-au-vert --cible essai-revert/<nom>` N'EXISTE PLUS.

L'enveloppe pousser_main.sh n'a plus que les formes <branche>, atelier <branche>, revert <commit> et revert-au-vert. Toute forme avec `--cible` est un argument refusé : 96, rien ne bouge,
aucune branche `essai-revert/*` n'est créée, rien n'est lancé. Remplace les tests de test_enveloppe_pousser_main_revert_cible.py (retiré avec la forme, liste donnée à Argus).

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_sans_cible.py
"""
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import aide_porte_nouvelle as aide  # noqa: E402
from test_enveloppe_pousser_main import Banc, ENVELOPPE, SOURCE  # noqa: E402

CIBLE = "essai-revert/f1"


class SansCible(Banc):
    def setUp(self):
        super().setUp()
        aide.poser_pousser_main(self)
        self.prets()

    def test_le_texte_de_l_enveloppe_ne_connait_plus_la_cible(self):
        texte = (SOURCE / ENVELOPPE).read_text(encoding="utf-8")
        self.assertNotIn("--cible", texte)
        self.assertNotIn("essai-revert", texte)

    def test_revert_au_vert_avec_cible_est_un_argument_refuse(self):
        for args in (("revert-au-vert", "--cible", CIBLE), ("revert-au-vert", "--cible"), ("revert-au-vert", CIBLE), ("revert-au-vert", "--cible", "feat/x"),
                     ("revert-au-vert", "--cible", CIBLE, "--cible", CIBLE), ("--cible", CIBLE), ("feat/x", "--cible", CIBLE)):
            with self.subTest(args=args):
                r = self.va(*args)
                self.refus(r, 96)
                self.assertEqual(self.git("for-each-ref", "refs/heads/essai-revert"), "", "branche jetable inattendue")



if __name__ == "__main__":
    unittest.main()
