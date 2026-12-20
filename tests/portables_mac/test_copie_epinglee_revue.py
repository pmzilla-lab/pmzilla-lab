"""
change test-strategy-pinned-copy, revue du 10/12 (F3, F4) : tests ajoutés, aucun test existant touché.

Interface imposée :
  - F3 : variable de test PORTABLES_MAC_PLAFOND_COPIE (secondes entières, durée maximale de la mise à jour de la copie ; à ajouter à la liste des variables refusées sous launchd, non isolable ici) ;
    une mise à jour plus longue est arrêtée, la ligne de résultat est « portables_mac : copie épinglée : code 124 », le verdict de la nuit reste vert ;
  - F4 (design D3, scénario « Unchanged night ») : une ligne `inchangé` n'appelle pas la mise à jour.
"""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, sans_horodatage  # noqa: E402
from test_lourde import AvecLourde, vieille_ligne  # noqa: E402


class AvecCopie(AvecLourde):
    def lancer(self, **supplement):
        supplement.setdefault("PORTABLES_MAC_COPIE", str(self.lab.faux / "copie"))
        return super().lancer(**supplement)


class NuitInchangee(AvecCopie):   # F4
    def test_ligne_inchange_n_appelle_pas_la_mise_a_jour(self):
        lab = self.lab
        lab.doublure("copie", [{"code": 0}])
        lab.ecrire_lourde([vieille_ligne(lab.sommet())])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.lignes_lourde()[-1][5], "inchangé")
        self.assertEqual(lab.appels("copie"), 0)
        self.assertNotIn("copie épinglée", sortie)


class DureeMaximale(AvecCopie):   # F3
    def setUp(self):
        super().setUp()
        self.commit("tools/autre.py")   # main a bougé : une preuve lourde est lancée

    def test_mise_a_jour_trop_longue_est_arretee_et_le_verdict_reste_vert(self):
        lab = self.lab
        lab.doublure("copie", [{"code": 0, "dormir": 60}])
        debut = time.time()
        code, sortie, _ = self.lancer(PORTABLES_MAC_PLAFOND_COPIE="2")
        self.assertLess(time.time() - debut, 40, "la mise à jour n'a pas été bornée")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(lab.appels("copie"), 1)
        self.assertIn(PREFIXE + "copie épinglée : code 124", sans_horodatage(sortie).splitlines())


if __name__ == "__main__":
    unittest.main()
