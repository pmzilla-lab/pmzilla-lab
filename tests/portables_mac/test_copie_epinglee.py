"""
change test-strategy-pinned-copy, design D3 : la tâche de nuit avance la copie épinglée UNE fois après une preuve lourde verte, jamais après une rouge ou une impossible,
et garde son verdict quoi que rende la mise à jour. Le vrai script, des doublures (comme test_lourde.py).

Interface imposée : variable de test PORTABLES_MAC_COPIE (commande qui remplace tools/copie_epinglee.sh ; appelée avec l'argument `update`), refusée sous launchd comme
les autres variables de test ; la ligne de résultat imprimée « portables_mac : copie épinglée : code <n> ».
Hors du champ de ces tests (question ouverte rapportée) : le cas d'une ligne `inchangé` (aucune preuve relancée).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ETIQUETTE, PREFIXE, sans_horodatage, Laboratoire  # noqa: E402
from test_lourde import MAC_VERT, VERT, AvecLourde  # noqa: E402,F401


class Copie(AvecLourde):
    def setUp(self):
        super().setUp()
        self.lab.doublure("copie", [{"code": 0}])
        self.commit("tools/autre.py")   # main a bougé : une preuve lourde est lancée

    def lancer(self, **supplement):
        supplement.setdefault("PORTABLES_MAC_COPIE", str(self.lab.faux / "copie"))
        return super().lancer(**supplement)

    def test_nuit_verte_lance_la_mise_a_jour_une_fois_et_ecrit_son_code(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(self.lab.appels("copie"), 1)
        self.assertEqual((self.lab.faux / "copie.args.1").read_text(encoding="utf-8").split(), ["update"])
        self.assertIn(PREFIXE + "copie épinglée : code 0", sans_horodatage(sortie).splitlines())

    def test_nuit_rouge_ou_impossible_ne_lance_pas_la_mise_a_jour(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha beta"]}])
        code, sortie, _ = self.lancer()
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "rouge", sortie)
        self.assertEqual(self.lab.appels("copie"), 0)
        self.assertNotIn("copie épinglée", sortie)

    def test_conteneur_indisponible_ne_lance_pas_la_mise_a_jour(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": []}])
        self.lancer()
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "impossible")
        self.assertEqual(self.lab.appels("copie"), 0)

    def test_mise_a_jour_en_echec_garde_le_verdict_vert_et_nomme_le_code(self):
        self.lab.doublure("copie", [{"code": 9}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertIn(PREFIXE + "copie épinglée : code 9", sans_horodatage(sortie).splitlines())
        self.assertEqual(self.lab.appels("copie"), 1)

    def test_variable_de_test_refusee_sous_launchd(self):
        avant = self.lab.instantane(self.lab.lab)
        code, sortie, _ = self.lancer(XPC_SERVICE_NAME=ETIQUETTE)
        self.assertEqual(code, 6, sortie)
        self.assertEqual(self.lab.appels("copie"), 0)
        self.assertEqual(self.lab.instantane(self.lab.lab), avant)


if __name__ == "__main__":
    unittest.main()
