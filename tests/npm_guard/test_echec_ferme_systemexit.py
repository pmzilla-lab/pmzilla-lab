"""Garde npm : échec fermé devant SystemExit et KeyboardInterrupt (décisions R-20261128-39 et R-20261128-40, analyse « except Exception et SystemExit dans
les gardes », section 2 : « Garde npm. Même schéma : L1308 à L1309 avant le verdict, L1252 après, et `npm_ci_conditions` en L1264 à L1268. Dans ce
dernier cas, une SystemExit(0) laisse passer `npm ci`. OUVERTE. »).

Chaque cas copie les outils de la garde dans un dossier jetable, remplace UN module par un mutant (le texte du vrai module, suivi d'une ligne qui lève
ou d'une fonction qui lève), lance la copie comme le harnais la lance (`python3 -I npm_guard.py`, JSON de hook sur l'entrée standard) et lit le code
de sortie. Attendu pour une commande refusable : code 2 (refus), jamais 0.

    bash tests/run_all.sh npm_guard

Chaque lancement a PMZILLA_LAB_DATA sur un dossier jetable : aucun test n'écrit dans le vrai dossier de données. Aucun npm, aucun node, aucun réseau.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_npm_ci import Depot  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
MODULES = ("npm_guard.py", "npm_ci_conditions.py", "lab_paths.py", "journal_refus.py")
REFUSEE = "npm install x"
LIGNE_REFUS = "garde npm : "

LEVE_SORTIE = "raise SystemExit(0)\n"
LEVE_SORTIE_VIDE = "import sys\nsys.exit()\n"
LEVE_INTERRUPTION = "raise KeyboardInterrupt\n"
JOURNAL_ENTREE_SORT = "def entree_de_session(texte):\n    raise SystemExit(0)\n"
JOURNAL_ENTREE_SORT_VIDE = "def entree_de_session(texte):\n    import sys\n    sys.exit()\n"
JOURNAL_CONSIGNER_SORT = "def entree_de_session(texte):\n    return True\n\n\ndef consigner(*a, **k):\n    raise SystemExit(0)\n"
JOURNAL_CONSIGNER_INTERROMPT = "def entree_de_session(texte):\n    return True\n\n\ndef consigner(*a, **k):\n    raise KeyboardInterrupt\n"
LAB_PATHS_DATA_FOLDER = "def data_folder(*a, **k):\n    raise SystemExit(0)\n"
CONDITIONS_ECHECS_SORT = "def echecs(*a, **k):\n    raise SystemExit(0)\n"


def entree(commande, cwd, session=True):
    donnees = {"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(cwd)}
    if session:
        donnees.update({"hook_event_name": "PreToolUse", "session_id": "session-42"})
    return json.dumps(donnees)


class Copie:
    def __init__(self, testcase, mutants=None):
        self.racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="npm-mutant-")))
        testcase.addCleanup(shutil.rmtree, self.racine, ignore_errors=True)
        self.tools = self.racine / "tools"
        self.tools.mkdir()
        for nom in MODULES:
            shutil.copy2(OUTILS / nom, self.tools / nom)
        for nom, ajout in (mutants or {}).items():
            chemin = self.tools / nom
            chemin.write_text(chemin.read_text(encoding="utf-8") + "\n" + ajout, encoding="utf-8")
        self.donnees = self.racine / "donnees"
        self.donnees.mkdir()

    def lancer(self, texte, cwd):
        env = {**os.environ, "PMZILLA_LAB_DATA": str(self.donnees)}
        r = subprocess.run([sys.executable, "-I", str(self.tools / "npm_guard.py")], input=texte, capture_output=True, text=True, cwd=cwd, env=env, timeout=60)
        return r.returncode, r.stdout, r.stderr


class Temoin(unittest.TestCase):
    def test_modules_intacts(self):
        c = Copie(self)
        code, _, erreur = c.lancer(entree(REFUSEE, c.racine), c.racine)
        self.assertEqual(code, 2)
        self.assertIn(LIGNE_REFUS, erreur)
        self.assertEqual(c.lancer(entree("ls", c.racine), c.racine)[0], 0)


class Mutants(unittest.TestCase):
    """Un module importé par la garde npm sort ou s'interrompt : `npm install x` reste refusé (code 2, ligne de refus)."""

    CAS = {
        "journal_refus : SystemExit(0) en fin de module": {"journal_refus.py": LEVE_SORTIE},
        "journal_refus : sys.exit() en fin de module": {"journal_refus.py": LEVE_SORTIE_VIDE},
        "journal_refus : entree_de_session lève SystemExit(0)": {"journal_refus.py": JOURNAL_ENTREE_SORT},
        "journal_refus : entree_de_session fait sys.exit()": {"journal_refus.py": JOURNAL_ENTREE_SORT_VIDE},
        "journal_refus : consigner lève SystemExit(0)": {"journal_refus.py": JOURNAL_CONSIGNER_SORT},
        "journal_refus : KeyboardInterrupt en fin de module": {"journal_refus.py": LEVE_INTERRUPTION},
        "journal_refus : consigner lève KeyboardInterrupt": {"journal_refus.py": JOURNAL_CONSIGNER_INTERROMPT},
        "lab_paths : SystemExit(0) en fin de module (importé par journal_refus)": {"lab_paths.py": LEVE_SORTIE},
        "lab_paths : data_folder lève SystemExit(0) (appelé par consigner)": {"lab_paths.py": LAB_PATHS_DATA_FOLDER},
    }

    def test_la_commande_refusable_reste_refusee(self):
        for nom, mutants in self.CAS.items():
            with self.subTest(mutant=nom):
                c = Copie(self, mutants)
                code, _, erreur = c.lancer(entree(REFUSEE, c.racine), c.racine)
                self.assertEqual(code, 2, f"code {code} ; sortie d'erreur : {erreur[-300:]}")
                self.assertIn(LIGNE_REFUS, erreur)


class OrdreDuJournal(unittest.TestCase):
    """« L'import de journal_refus a lieu après le verdict » : un journal_refus qui signale son import est importé après la ligne de refus."""

    SIGNAL = "SIGNAL-IMPORT-JOURNAL"
    TEXTE = f"import sys\nprint('{SIGNAL}', file=sys.stderr)\n"

    def test_import_apres_la_ligne_de_refus(self):
        c = Copie(self, {"journal_refus.py": self.TEXTE})
        code, _, erreur = c.lancer(entree(REFUSEE, c.racine), c.racine)
        self.assertEqual(code, 2)
        self.assertIn(LIGNE_REFUS, erreur)
        self.assertIn(self.SIGNAL, erreur, "journal_refus n'est plus importé après un refus de session")
        self.assertLess(erreur.index(LIGNE_REFUS), erreur.index(self.SIGNAL), "journal_refus est importé avant le verdict")


class NpmCi(unittest.TestCase):
    """`npm ci` : npm_ci_conditions sort en code 0 ; la garde refuse (« vérification impossible »), elle ne laisse jamais passer `npm ci`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.depot = Depot(Path(self._tmp.name))
        self.mothra = self.depot.wt / "mothra"

    def test_temoin_modules_intacts_refusent_hors_worktree_de_la_session(self):
        c = Copie(self)
        code, _, _ = c.lancer(entree("npm ci", self.mothra), self.mothra)
        self.assertEqual(code, 2)

    def test_npm_ci_conditions_sort_en_code_0(self):
        for nom, mutants in {"SystemExit(0) en fin de module": {"npm_ci_conditions.py": LEVE_SORTIE},
                             "echecs lève SystemExit(0)": {"npm_ci_conditions.py": CONDITIONS_ECHECS_SORT},
                             "KeyboardInterrupt en fin de module": {"npm_ci_conditions.py": LEVE_INTERRUPTION}}.items():
            with self.subTest(mutant=nom):
                c = Copie(self, mutants)
                code, _, erreur = c.lancer(entree("npm ci", self.mothra), self.mothra)
                self.assertEqual(code, 2, f"code {code} ; sortie d'erreur : {erreur[-300:]}")
                self.assertIn("vérification impossible", erreur)


if __name__ == "__main__":
    unittest.main()
