"""
Change test-strategy-escapes, revue d'Argus (argus-314-bd1ee9434.md, B1 / P1) : le plancher lit nuit-trunk.conf depuis un worktree. Le run avant poussee et appliquer tournent dans un worktree
de la branche ; sans --configuration, la cle socle_budget_s ou socle_jours du fichier du dossier de la tache de nuit du lab doit etre appliquee, comme depuis le workspace.
Niveau suite (echappements). Doublures : depot jetable (le workspace du faux lab), worktree jetable, dossier de donnees jetable ; jamais le vrai depot.
Hypothese H-1 (Pénélope, reversible oui) : le dossier du lab est le parent du workspace, resolu par le dossier Git commun (comme lab_paths.lab_folder) ; le fichier est donc
<parent du depot>/portables-mac/nuit-trunk.conf, que le worktree soit ou non un fils direct du lab.

    bash tests/run_all.sh echappements
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import Banc, installer_socle, lignes_donnees  # noqa: E402

SUITES = ["manual", "outils_figes", "select_suites"]


class DepuisUnWorktree(unittest.TestCase):
    def installer(self, entree, branche=None):
        self.b = Banc(self)
        installer_socle(self.b, SUITES, entree)
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.conf = self.b.tmp / "portables-mac" / "nuit-trunk.conf"      # <parent du workspace>/portables-mac : le dossier de la tache de nuit
        self.wt = self.b.tmp / "worktrees" / "wt-essai"
        self.wt.parent.mkdir(parents=True)
        if branche:
            self.b.git("worktree", "add", "-q", "-b", branche, str(self.wt))
        else:
            self.b.git("worktree", "add", "-q", "--detach", str(self.wt))

    def pose(self, texte):
        self.b.ecrire(self.conf, texte)

    def test_scenario_socle_depuis_un_worktree_applique_socle_budget_s(self):
        self.installer("2026-12-20")
        self.pose("socle_budget_s=30\n")
        r = self.b.outil("socle", "--donnees", self.b.donnees, "--root", self.wt, "--jour", "2026-12-25", "--json")
        self.assertEqual(r.code, 0, r.texte)
        j = r.json()
        self.assertEqual(j["budget_s"], 30, "la cle du fichier du lab est lue depuis un worktree")
        self.assertEqual(j["sorties"], [{"suite": "outils_figes", "raison": "budget"}])

    def test_socle_depuis_le_workspace_lit_le_meme_fichier(self):
        self.installer("2026-12-20")
        self.pose("socle_budget_s=30\n")
        r = self.b.outil("socle", "--donnees", self.b.donnees, "--root", self.b.depot, "--jour", "2026-12-25", "--json")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(r.json()["budget_s"], 30)

    def test_sans_fichier_les_defauts_depuis_un_worktree(self):
        self.installer("2026-12-20")
        r = self.b.outil("socle", "--donnees", self.b.donnees, "--root", self.wt, "--jour", "2026-12-25", "--json")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual((r.json()["budget_s"], r.json()["sorties"]), (60, []))

    def test_scenario_appliquer_depuis_un_worktree_applique_socle_jours(self):
        self.installer("2026-12-10", branche="apprentissage/20261220")
        self.pose("socle_jours=5\n")      # 10 jours depuis l'entree : sorties a 5 jours, gardees a 14
        r = self.b.outil("appliquer", "--donnees", self.b.donnees, "--jour", "2026-12-20", "--root", self.wt)
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(lignes_donnees((self.wt / "tests" / "socle_poussee.txt").read_text(encoding="utf-8")), [], "les trois suites sont retirees : socle_jours=5 est lu")
        self.assertEqual(self.b.git("log", "-1", "--format=%s", dossier=self.wt), "apprentissage : 0 liens, 3 sorties du socle (nuit 2026-12-20)")


if __name__ == "__main__":
    unittest.main()
