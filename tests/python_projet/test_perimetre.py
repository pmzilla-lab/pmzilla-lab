"""Périmètre du résolveur de l'interpréteur du projet (change guard-single-python, D9, H-3, tâche 1.3) : il décide quel interpréteur fait tourner les gardes, il entre dans la liste de
l'outillage protégé (classe juge), dans la liste unique des chemins sensibles et dans RACINES_GARDES_A. Ajouts seulement : rien ne se desserre.

    python3 -m unittest discover -s tests/python_projet -v
"""
import os
import re
import sys
import unittest
from pathlib import Path

RACINE = Path(os.environ["PMZILLA_RACINE"]) if os.environ.get("PMZILLA_RACINE") else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
CHEMIN = "tools/python_projet.sh"


class Perimetre(unittest.TestCase):
    def test_dans_l_outillage_protege_en_classe_juge(self):
        lignes = (RACINE / "tools" / "finish_protected.txt").read_text(encoding="utf-8").splitlines()
        trouvees = [l for l in lignes if re.match(r"^tools/python_projet\.sh\s+#\[juge\]", l)]
        self.assertEqual(len(trouvees), 1, "tools/finish_protected.txt : une ligne « tools/python_projet.sh  #[juge] … » attendue")

    def test_dans_la_liste_unique_des_chemins_sensibles(self):
        import voie_protegee as vp
        motifs = vp._motifs((RACINE / vp.LISTE_NEUVE).read_text(encoding="utf-8"))
        self.assertTrue(vp._couvert(CHEMIN, motifs), "tools/voie_protegee_paths.txt ne couvre pas le résolveur : la revue d'Argus avant la poussée serait sautée")
        self.assertFalse(vp._couvert("tools/outil_ordinaire.py", motifs), "un voisin ordinaire reste hors de la liste")

    def test_dans_les_racines_des_gardes_a(self):
        import finish_checks
        self.assertIn(CHEMIN, finish_checks.RACINES_GARDES_A)


if __name__ == "__main__":
    unittest.main()
