"""
Voie 1 (change test-strategy-night-without-freeze, design D1 ; spec tooling-frozen-envelopes, « Former revert form », « Former return to the last green », « The frozen envelopes know no night mark ») :
les enveloppes figées ne connaissent plus la marque de la nuit rouge, le revert, le retour au dernier vert, le code 93 ni l'attente du verrou pour un revert.
pousser_main.sh : `revert <commit>` et `revert-au-vert` sont des arguments refusés (96) avant toute commande Git ; main local et origine ne bougent pas. Une marque
`<données>/ci/preuve-nuit-rouge` restée d'avant (même fraîche, même rouge) n'arrête plus ni une poussée ni une fusion protégée : jamais 93, jamais lue.

    bash tests/run_all.sh outils_figes
"""
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import aide_porte_nouvelle as aide  # noqa: E402
from test_enveloppe_pousser_main import BRANCHE, ENVELOPPE, SOURCE, Banc  # noqa: E402

MOTS_RETIRES = ("preuve-nuit-rouge", "revert-au-vert", "93)", "nuit rouge", "ATTENTE_VERROU", "suspension de nuit", "bissection")


class FormesRevert(Banc):
    def setUp(self):
        super().setUp()
        aide.poser_pousser_main(self)
        self.prets()

    def test_revert_et_revert_au_vert_sont_des_arguments_refuses_96_rien_n_est_lance(self):
        for args in (("revert", "a" * 40), ("revert", self.main_avant), ("revert-au-vert",), ("revert", "a" * 40, "x"), ("revert-au-vert", "x")):
            with self.subTest(args=args):
                r = self.va(*args)
                self.refus(r, 96, "argument refusé")
        self.assertEqual(self.appels(), [], "aucun outil de contrôle appelé")

    def test_le_nom_revert_n_est_pas_non_plus_une_branche(self):
        self.refus(self.va("revert"), 96)

    def test_une_marque_restee_fraiche_et_rouge_n_arrete_plus_la_poussee(self):
        self.marque_nuit()
        self.pousse(self.va(BRANCHE))

    def test_une_marque_illisible_n_arrete_plus_la_poussee(self):
        self.marque_nuit("???\n")
        self.pousse(self.va(BRANCHE))

    def test_une_ligne_de_preuve_lourde_rouge_n_arrete_pas_la_poussee(self):
        d = self.donnees.parent / "portables-mac"
        d.mkdir(parents=True, exist_ok=True)
        (d / "preuve-lourde.tsv").write_text("debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\n2026-12-14T01:00:00\t2026-12-14T01:30:00\t1800\t" + self.c0 + "\t\trouge\tconteneur\thooks\n", encoding="utf-8")
        self.pousse(self.va(BRANCHE))


class TexteDesEnveloppes(unittest.TestCase):
    def test_pousser_main_ne_connait_plus_ni_la_marque_ni_le_revert_ni_le_code_93(self):
        texte = (SOURCE / ENVELOPPE).read_text(encoding="utf-8")
        for mot in ("preuve-nuit-rouge", "bissection.json", "revert-au-vert", "ATTENTE_VERROU", "nuit rouge", "revert\\)", "nuit-trunk"):
            self.assertNotIn(mot, texte, mot)
        self.assertNotRegex(texte, r"(?m)^\s*93\)|exit 93|return 93|\b93 suspension")


if __name__ == "__main__":
    unittest.main()
