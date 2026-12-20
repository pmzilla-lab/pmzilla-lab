"""
La garde de masked-cell-keys tourne dans la copie figée du lecteur (DN1, décision de l'auteur du 17/12 : session_sans_base_jetable passe par la règle unique de
tools/db.py, dans un module déjà figé ; l'import de tools/mothra_accounts.py par tools/flow_views.py disparaît).

    bash tests/run_all.sh outils_figes

La copie ne reçoit que flow_views.py et les modules de tools/ nommés par la liste fermée tools/outils_figes/liste.txt (genre C) : un module que la liste ne nomme pas
(tools/mothra_accounts.py) n'y est jamais. Le test charge flow_views.py depuis une copie ainsi composée, sans base, et appelle la garde : sur une base jetable elle
rend « base de test » ; sur une adresse à `?port=` elle refuse ; elle ne lève jamais d'import manquant. Rouge avant le code (import tardif de mothra_accounts :
ModuleNotFoundError dans la copie). Jamais de connexion.

Remplace : rien. Retrait : avec le bac à sable (la liste fermée).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "tools" / "outils_figes"
PORT = "55432"
BASE = f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla"

SCRIPT = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import db\n"
    "db.marque_jetable_lue = lambda *a, **k: True   # la lecture de la marque (change test-strategy-test-database-mark) : doublure, aucune connexion\n"
    "import flow_views as fv\n"
    "print(fv.base_de_test_seulement())\n"
)


def modules_figes():
    sortie = []
    for ligne in (SOURCE / "liste.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            genre, chemin = ligne.split(" ", 1)
            if genre == "C" and chemin.startswith("tools/") and chemin.endswith(".py"):
                sortie.append(chemin)
    return sortie


class LaGardeDansLaCopieFigee(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        (self.base / "copie" / "tools").mkdir(parents=True)
        for chemin in set(modules_figes()):
            shutil.copy(RACINE / chemin, self.base / "copie" / "tools" / Path(chemin).name)
        self.assertFalse((self.base / "copie" / "tools" / "mothra_accounts.py").exists(), "la copie figée n'a pas mothra_accounts.py")

    def garde(self, **env_ajoute):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "DBTEST_PORT", "PMZILLA_LAB_DB_PORT", "PMZILLA_LAB_DB_URL")}
        env.update(env_ajoute)
        return subprocess.run([sys.executable, "-B", "-I", "-c", SCRIPT, str(self.base / "copie" / "tools")], capture_output=True, text=True, env=env,
                              cwd=str(self.base))

    def test_base_jetable_la_garde_repond_sans_import_manquant(self):
        r = self.garde(DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT, PMZILLA_LAB_DB_URL=BASE)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "True")

    def test_port_en_requete_refuse_dans_la_copie(self):
        r = self.garde(DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT, PMZILLA_LAB_DB_URL=BASE + "?port=5432")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "False")


if __name__ == "__main__":
    unittest.main()
