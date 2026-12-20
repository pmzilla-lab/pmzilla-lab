"""Garde de session et garde npm (change review-dossier, tâche 1.3, ligne 14 de la table Tests ; garde des tubes retirée, R-20261204-31) : les trois formes de commande de D9 (python3 -I sur la
copie de l'espace de travail de tools/dossier_revue.py, objets branche, index et rebase), lancées comme des hooks avec une entrée de session, passent la
garde de session et la garde npm, sans refus ni signalement. Aucune assertion existante n'est changée ; les gardes ne sont pas relâchées.

    bash tests/run_all.sh garde_session
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, RACINE  # noqa: E402

GARDES = {"garde_session": [], "npm_guard": []}


class FormesDeLaProcedure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()
        outil = cls.a.espace + "/tools/dossier_revue.py"
        cls.formes = {
            "branche": "python3 -I %s branche refonte feat/review-dossier-t1" % outil,
            "index": "python3 -I %s index refonte --depot %s" % (outil, cls.a.wt),
            "rebase": "python3 -I %s rebase refonte feat/review-dossier-t1 --ancien 1a2b3c4" % outil,
        }

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def hook(self, garde, commande, arguments):
        entree = json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": self.a.espace})
        return subprocess.run([sys.executable, "-I", str(RACINE / "tools" / (garde + ".py")), *arguments], input=entree, capture_output=True, text=True,
                              cwd=self.a.tmp, timeout=60)

    def test_chaque_forme_passe_chaque_garde_sans_signalement(self):
        for objet, commande in self.formes.items():
            for garde, arguments in GARDES.items():
                with self.subTest(objet=objet, garde=garde):
                    r = self.hook(garde, commande, arguments)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
