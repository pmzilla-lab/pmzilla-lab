"""
change test-strategy-pinned-copy, design D1 : la clé de la copie épinglée dans les modules partagés des chemins du lab (tools/lab_paths.py et tools/lab_paths.sh).

    bash tests/run_all.sh lab_paths

Interface imposée : lab_paths.pinned_tree(content, env=None) -> Path ; en shell, LAB_PINNED_TREE posée par lab_paths_init. Règle : PMZILLA_LAB_PINNED si non vide
(tilde développé), sinon « copie-epinglee » sous le dossier du lab. La sortie imprimée de `bash tools/lab_paths.sh` et de `python3 tools/lab_paths.py` RESTE de
huit lignes (les tests en vigueur la comptent : aucun ne change) ; la copie épinglée n'y est pas ajoutée. Jamais créée, listée ni ouverte.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
sys.path.insert(0, str(OUTILS))
import lab_paths  # noqa: E402

SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


class TestCopieEpinglee(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-lp-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.content = self.tmp / "lab" / "workspace"
        self.content.mkdir(parents=True)

    def env(self, **sup):
        e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.tmp / "maison"), "PMZILLA_LAB_WORKSPACE": str(self.content)}
        e.update(sup)
        return e

    def shell(self, interprete, **sup):
        return subprocess.run([interprete, "-c", f'. "{OUTILS}/lab_paths.sh"; lab_paths_init || exit $?; printf %s "$LAB_PINNED_TREE"'],
                              capture_output=True, text=True, env=self.env(**sup))

    def test_defaut_sous_le_dossier_du_lab_dans_les_deux_langages(self):
        attendu = self.tmp / "lab" / "copie-epinglee"
        self.assertEqual(lab_paths.pinned_tree(self.content, {}), attendu)
        for s in SHELLS:
            with self.subTest(s):
                r = self.shell(s)
                self.assertEqual((r.returncode, r.stdout), (0, str(attendu)), r.stderr)

    def test_variable_non_vide_et_tilde_dans_les_deux_langages(self):
        self.assertEqual(lab_paths.pinned_tree(self.content, {"PMZILLA_LAB_PINNED": str(self.tmp / "ailleurs")}), self.tmp / "ailleurs")
        self.assertEqual(lab_paths.pinned_tree(self.content, {"PMZILLA_LAB_PINNED": ""}), self.tmp / "lab" / "copie-epinglee")
        for s in SHELLS:
            with self.subTest(s):
                self.assertEqual(self.shell(s, PMZILLA_LAB_PINNED=str(self.tmp / "ailleurs")).stdout, str(self.tmp / "ailleurs"))
                self.assertEqual(self.shell(s, PMZILLA_LAB_PINNED="~/epingle").stdout, str(self.tmp / "maison" / "epingle"))

    def test_jamais_creee_et_la_sortie_imprimee_reste_de_huit_lignes(self):
        lab_paths.pinned_tree(self.content, {})
        self.assertFalse((self.tmp / "lab" / "copie-epinglee").exists())
        r = subprocess.run(["bash", str(OUTILS / "lab_paths.sh")], capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len([l for l in r.stdout.splitlines() if l]), 8)
        r = subprocess.run(["python3", str(OUTILS / "lab_paths.py")], capture_output=True, text=True, env=self.env())
        self.assertEqual(len([l for l in r.stdout.splitlines() if l]), 8)


if __name__ == "__main__":
    unittest.main()
