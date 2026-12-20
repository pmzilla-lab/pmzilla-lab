"""
Change test-strategy-night-pass, décision Q20 du 12/12 (Q13 : l'exécution F inscrit sa ligne dans portables-mac/preuve-lourde.tsv par le même écrivain que la nuit) :
  - un lancement manuel de tools/portables_mac.sh (hors launchd : XPC_SERVICE_NAME différent de l'étiquette) écrit la marque « manuelle-F » dans la colonne d'étape (septième) de sa ligne de preuve-lourde.tsv ;
  - un lancement sous launchd n'écrit jamais cette marque, même avec une variable de test posée (les variables de test sont refusées sous launchd, code 6, et la ligne n'est pas écrite).
Non couvert ici : l'enregistrement du revert (branche jetable, commit défait, code de l'enveloppe) dans le dossier de la passe, dont le nom de fichier et le format ne sont pas encore écrits
(brouillons/strategie-tests/format-traces-F.md absent au 12/12 11:30) : à écrire dès que ce format existe.

    bash tests/run_all.sh portables_mac
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ETIQUETTE, Laboratoire  # noqa: E402
from test_lourde import AvecLourde  # noqa: E402

MARQUE = "manuelle-F"
COL_ETAPE = 6


class MarqueManuelleF(AvecLourde):
    def test_scenario_un_lancement_manuel_marque_sa_ligne_manuelle_f(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        lignes = self.lab.lignes_lourde()
        self.assertEqual(len(lignes), 1, lignes)
        self.assertEqual(lignes[-1][5], "vert")
        self.assertIn(MARQUE, lignes[-1][COL_ETAPE])

    def test_scenario_sous_launchd_la_marque_n_est_jamais_ecrite_meme_avec_une_variable_posee(self):
        for variable in ("PORTABLES_MAC_CONTENEUR", "PORTABLES_MAC_MAC", "PORTABLES_MAC_MECANIQUE", "PORTABLES_MAC_COLIMA", "PORTABLES_MAC_SANS_LOURDE", "PORTABLES_MAC_MANUELLE_F"):
            with self.subTest(variable):
                lab = Laboratoire(self)
                code, sortie, _ = lab.lancer(**{"PORTABLES_MAC_SANS_LOURDE": None, variable: "1", "XPC_SERVICE_NAME": ETIQUETTE})
                self.assertEqual(code, 6, sortie)
                fichier = lab.job / "preuve-lourde.tsv"
                self.assertNotIn(MARQUE, fichier.read_text(encoding="utf-8") if fichier.exists() else "")


if __name__ == "__main__":
    unittest.main()
