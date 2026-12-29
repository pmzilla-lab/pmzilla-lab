"""
Les tests de mutant des détecteurs des balayages (change suites-lourdes-perimetre, R-20261221-54 (2), revue d'Argus au sommet 1f2d630ac, bloquant B3) : déplacés depuis tests/run_all/ (test_sondage_serveur.py et GardeBytecode de
test_run_all.py), où ils ne visaient plus que des copies mortes. Ils visent maintenant les détecteurs que les balayages de test_balayages.py appellent : une seule définition de lignes_fautives et de _fautifs, appelée par le
balayage et par son test de mutant. Muter le détecteur vivant (retirer la condition poll_interval, ou celle du -B) rend ces tests rouges.

    python3 -m unittest discover -s tests/run_all_balayages -v
"""
import tempfile
import unittest
from pathlib import Path

import test_balayages as balayages

MOT = balayages.MOT   # coupé dans test_balayages pour que ces fichiers ne se citent pas eux-mêmes


class SondageDesFauxServeurs(unittest.TestCase):
    def test_la_garde_voit_un_appel_sans_poll_interval(self):
        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier) / "tests"
            (racine / "x").mkdir(parents=True)
            (racine / "x" / "aide.py").write_text(f"t = Thread(target=s.{MOT}, daemon=True)\n"
                                                  f"u = Thread(target=s.{MOT}, kwargs={{'poll_interval': 0.01}})\n")
            self.assertEqual(balayages.lignes_fautives(racine), ["tests/x/aide.py:1"])


class GardeBytecode(unittest.TestCase):
    def _fautifs(self, chemin):
        return balayages.GardeBytecode("test_les_outils_lances_avec_un_env_passent_moins_b")._fautifs(chemin)

    def test_appel_de_l_aide_sans_moins_b(self):
        """L'appel de aide_journal_reel.lancer_sous_profil (attribut ou nom nu) avec sys.executable, un outil et env= sans -B reste signalé."""
        with tempfile.TemporaryDirectory() as dossier:
            faux = Path(dossier) / "faux.py"
            faux.write_text("aide_journal_reel.lancer_sous_profil([sys.executable, 'tools/x.py'], env={})\n"
                            "lancer_sous_profil([sys.executable, 'tools/x.py'], env={})\n"
                            "aide_journal_reel.lancer_sous_profil([sys.executable, '-B', 'tools/x.py'], env={})\n")
            self.assertEqual(self._fautifs(faux), [f"{faux}:1", f"{faux}:2"])


if __name__ == "__main__":
    unittest.main()
