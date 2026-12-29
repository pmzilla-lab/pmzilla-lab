"""
change test-strategy-pinned-copy, revue du tour 2 du 10/12 (F13) : tests ajoutés, aucun test existant touché.

PORTABLES_MAC_PLAFOND_COPIE, posée SEULE (aucune autre variable de test), est une variable de test refusée sous launchd : pm_variable_de_test la voit
(même appel isolé que test_sorties_gardees.py), et le script refuse avec le code 6 quand elle est posée sous l'étiquette launchd. Un mutant qui la retire
de la liste rend le premier test rouge.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ETIQUETTE, Laboratoire, appeler, sans_doublures  # noqa: E402
from test_lourde import AvecLourde  # noqa: E402


class RefusPlafondCopie(AvecLourde):
    def test_la_variable_du_plafond_de_la_copie_seule_est_une_variable_de_test(self):
        self.assertEqual(appeler("pm_variable_de_test", env={"PORTABLES_MAC_PLAFOND_COPIE": "5"}).returncode, 0)
        self.assertEqual(appeler("pm_variable_de_test", env={"PORTABLES_MAC_COPIE": "x"}).returncode, 0)
        self.assertNotEqual(appeler("pm_variable_de_test").returncode, 0, "sans variable de test, rien n'est refusé")

    def test_le_script_refuse_la_variable_du_plafond_de_la_copie_sous_launchd(self):
        lab = Laboratoire(self)
        lab.doublure("copie", [{"code": 0}])
        code, sortie, _ = lab.lancer(PORTABLES_MAC_PLAFOND_COPIE="5", XPC_SERVICE_NAME=ETIQUETTE, **sans_doublures())
        self.assertEqual(code, 6, sortie)
        self.assertEqual(lab.lignes_resultats() if lab.resultats.exists() else [], [])
        self.assertEqual(lab.appels("copie"), 0)


if __name__ == "__main__":
    unittest.main()
