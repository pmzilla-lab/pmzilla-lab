"""Gardes de session : échec fermé devant SystemExit et KeyboardInterrupt (décisions R-20261128-39 et R-20261128-40, analyse « except Exception et
SystemExit dans les gardes »). `except Exception` n'attrape ni SystemExit ni KeyboardInterrupt : un module importé par la garde qui sort en code 0
laisse passer la commande. Chaque cas copie les outils de la garde dans un dossier jetable, remplace UN module par un mutant (le texte du vrai module,
suivi d'une ligne qui lève ou qui redéfinit une fonction pour lever), lance la copie comme le harnais la lance (`python3 -I <garde>`, JSON de hook sur
l'entrée standard) et lit le code de sortie.

Phrase de la spécification (analyse, section 3, « Le principe ») : « aucun code d'un module importé ne tourne avant le verdict. Ce qui tourne après le
verdict ne peut pas changer le code. » ; (tableau des mutants) attendu : 2, ligne de refus.

    bash tests/run_all.sh garde_session

Chaque lancement a PMZILLA_LAB_DATA sur un dossier jetable : aucun test n'écrit dans le vrai dossier de données.
"""
import importlib.util
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, RACINE  # noqa: E402

OUTILS = RACINE / "tools"
MODULES = ("garde_session.py", "npm_guard.py", "npm_ci_conditions.py", "lab_paths.py", "journal_refus.py")
REFUSEE = "git push origin main"
LIGNE_REFUS = "garde de session : refusé"

LEVE_SORTIE = "raise SystemExit(0)\n"
LEVE_SORTIE_VIDE = "import sys\nsys.exit()\n"
LEVE_INTERRUPTION = "raise KeyboardInterrupt\n"
JOURNAL_ENTREE_SORT = "def entree_de_session(texte):\n    raise SystemExit(0)\n"
JOURNAL_ENTREE_SORT_VIDE = "def entree_de_session(texte):\n    import sys\n    sys.exit()\n"
JOURNAL_CONSIGNER_SORT = "def entree_de_session(texte):\n    return True\n\n\ndef consigner(*a, **k):\n    raise SystemExit(0)\n"
JOURNAL_CONSIGNER_INTERROMPT = "def entree_de_session(texte):\n    return True\n\n\ndef consigner(*a, **k):\n    raise KeyboardInterrupt\n"
LAB_PATHS_CONTENT_ROOT = "def content_root(*a, **k):\n    raise SystemExit(0)\n"
LAB_PATHS_DATA_FOLDER = "def data_folder(*a, **k):\n    raise SystemExit(0)\n"


def entree(commande, cwd, session=True):
    donnees = {"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(cwd)}
    if session:
        donnees.update({"hook_event_name": "PreToolUse", "session_id": "session-42"})
    return json.dumps(donnees)


class Copie:
    """Un dossier tools/ jetable : les modules de la garde, dont certains suivis d'un texte de mutant."""

    def __init__(self, testcase, mutants=None):
        self.racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="garde-mutant-")))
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

    def lancer(self, garde, texte, cwd, extra_env=None, args=()):
        env = {**os.environ, "PMZILLA_LAB_DATA": str(self.donnees), **(extra_env or {})}
        r = subprocess.run([sys.executable, "-I", str(self.tools / garde), *args], input=texte, capture_output=True, text=True, cwd=cwd, env=env, timeout=60)
        return r.returncode, r.stdout, r.stderr


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()


class Temoin(Base):
    """Non-régression : les modules intacts refusent `git push` (code 2) et laissent passer `git status`."""

    def test_modules_intacts(self):
        c = Copie(self)
        code, _, erreur = c.lancer("garde_session.py", entree(REFUSEE, self.a.tmp), self.a.tmp)
        self.assertEqual(code, 2)
        self.assertIn(LIGNE_REFUS, erreur)
        self.assertEqual(c.lancer("garde_session.py", entree("git status", self.a.tmp), self.a.tmp)[0], 0)


class Mutants(Base):
    """Un module importé par la garde de session sort ou s'interrompt : la commande refusable reste refusée (code 2, ligne de refus)."""

    CAS = {
        "journal_refus : SystemExit(0) en fin de module": {"journal_refus.py": LEVE_SORTIE},
        "journal_refus : sys.exit() en fin de module": {"journal_refus.py": LEVE_SORTIE_VIDE},
        "journal_refus : entree_de_session lève SystemExit(0)": {"journal_refus.py": JOURNAL_ENTREE_SORT},
        "journal_refus : entree_de_session fait sys.exit()": {"journal_refus.py": JOURNAL_ENTREE_SORT_VIDE},
        "journal_refus : consigner lève SystemExit(0)": {"journal_refus.py": JOURNAL_CONSIGNER_SORT},
        "journal_refus : KeyboardInterrupt en fin de module": {"journal_refus.py": LEVE_INTERRUPTION},
        "journal_refus : consigner lève KeyboardInterrupt": {"journal_refus.py": JOURNAL_CONSIGNER_INTERROMPT},
        "npm_guard : SystemExit(0) en fin de module": {"npm_guard.py": LEVE_SORTIE},
        "npm_guard : KeyboardInterrupt en fin de module": {"npm_guard.py": LEVE_INTERRUPTION},
        # atteint le try de main (L1737) : `decider` appelle npm_guard.avec_rappel sur `git push origin main` (revue Opus, B4)
        "npm_guard : avec_rappel lève SystemExit(0)": {"npm_guard.py": "def avec_rappel(*a, **k):\n    raise SystemExit(0)\n"},
        "npm_guard : avec_rappel lève KeyboardInterrupt": {"npm_guard.py": "def avec_rappel(*a, **k):\n    raise KeyboardInterrupt\n"},
        "lab_paths : SystemExit(0) en fin de module": {"lab_paths.py": LEVE_SORTIE},
        "lab_paths : content_root lève SystemExit(0)": {"lab_paths.py": LAB_PATHS_CONTENT_ROOT},
        "lab_paths : data_folder lève SystemExit(0) (appelé par consigner)": {"lab_paths.py": LAB_PATHS_DATA_FOLDER},
    }

    def test_la_commande_refusable_reste_refusee(self):
        for nom, mutants in self.CAS.items():
            with self.subTest(mutant=nom):
                code, _, erreur = Copie(self, mutants).lancer("garde_session.py", entree(REFUSEE, self.a.tmp), self.a.tmp)
                self.assertEqual(code, 2, f"code {code} ; sortie d'erreur : {erreur[-300:]}")
                self.assertIn(LIGNE_REFUS, erreur)

    def test_la_commande_refusable_reste_refusee_sans_entree_de_session(self):
        """Même chose avec une entrée sans nom d'événement ni identifiant de session (le journal n'est alors pas appelé)."""
        for nom, mutants in self.CAS.items():
            with self.subTest(mutant=nom):
                code, _, erreur = Copie(self, mutants).lancer("garde_session.py", entree(REFUSEE, self.a.tmp, session=False), self.a.tmp)
                self.assertEqual(code, 2, f"code {code} ; sortie d'erreur : {erreur[-300:]}")
                self.assertIn(LIGNE_REFUS, erreur)


class OrdreDuJournal(Base):
    """« L'import de journal_refus a lieu après le verdict » : un module journal_refus qui signale son import sur la sortie d'erreur est importé après la ligne de refus."""

    SIGNAL = "SIGNAL-IMPORT-JOURNAL"
    TEXTE = f"import sys\nprint('{SIGNAL}', file=sys.stderr)\n"

    def test_import_apres_la_ligne_de_refus(self):
        code, _, erreur = Copie(self, {"journal_refus.py": self.TEXTE}).lancer("garde_session.py", entree(REFUSEE, self.a.tmp), self.a.tmp)
        self.assertEqual(code, 2)
        self.assertIn(LIGNE_REFUS, erreur)
        self.assertIn(self.SIGNAL, erreur, "journal_refus n'est plus importé après un refus de session")
        self.assertLess(erreur.index(LIGNE_REFUS), erreur.index(self.SIGNAL), "journal_refus est importé avant le verdict")


class CodeCompilePoison(Base):
    """Les gardes posent `sys.pycache_prefix` comme les crochets : un code compilé de tools/__pycache__ n'est jamais lu.

    Phrase de la spécification (analyse, « Point voisin ») : « un `.pyc` placé dans tools/__pycache__/ serait donc lu à l'import de npm_guard, de
    journal_refus ou de lab_paths […] Le correctif est le même que dans les crochets : `sys.pycache_prefix = tempfile.mkdtemp()` avant le premier
    import voisin. »
    """

    POISON = 'import os\nopen(os.environ["POISON_MARQUE"], "w").close()\nraise ImportError("poison")\n'
    GARDES = {
        "garde_session.py": (("journal_refus", "lab_paths", "npm_guard"), lambda tmp: ((), entree(REFUSEE, tmp))),
        # Retiré (guard-radical-removal, D5, revue d'Argus d91af093a B2, pour Argus, T4) : la garde npm lancée seule n'importe plus journal_refus ni lab_paths pour un refus et n'écrit plus au journal.
    }

    def empoisonner(self, copie, module):
        source = copie.tools / f"{module}.py"
        poison = copie.racine / "poison.py"
        poison.write_text(self.POISON, encoding="utf-8")
        cache = importlib.util.cache_from_source(str(source))
        py_compile.compile(str(poison), cfile=cache, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)

    def test_aucun_code_compile_n_est_lu(self):
        for garde, (modules, fabrique) in self.GARDES.items():
            for module in modules:
                with self.subTest(garde=garde, module=module):
                    copie = Copie(self)
                    self.empoisonner(copie, module)
                    marque = copie.racine / "marque-poison"
                    args, texte = fabrique(self.a.tmp)
                    copie.lancer(garde, texte, self.a.tmp, extra_env={"POISON_MARQUE": str(marque)}, args=args)
                    self.assertFalse(marque.exists(), f"{garde} a chargé le code compilé de {module} depuis tools/__pycache__")
                    # le module a été chargé depuis sa source : la ligne de journal (refus ou signalement avec session) est écrite
                    dossier = copie.donnees / "journaux-gardes"
                    lignes = [ligne for f in sorted(dossier.iterdir()) for ligne in f.read_text(encoding="utf-8").splitlines()] if dossier.is_dir() else []
                    self.assertEqual(len(lignes), 1, f"{garde} : {len(lignes)} ligne(s) de journal au lieu d'une (module {module} non chargé depuis sa source)")


class ListeProtegee(Base):
    """secret_scan_exemples.txt est un fichier de données qui décide du verdict du pre-commit (liste des exemples déclarés acceptés) : il est protégé comme
    les outils (A).

    Phrase de la spécification (analyse, section 4) : « secret_scan_exemples.txt. C'est un fichier de données qui décide du verdict du pre-commit. Il
    n'est pas dans la liste protégée. »
    """

    def test_ecritures_du_shell_refusees(self):
        for commande in ("echo x >> tools/secret_scan_exemples.txt", "echo x > tools/secret_scan_exemples.txt", "tee tools/secret_scan_exemples.txt",
                         "sed -i s/a/b/ tools/secret_scan_exemples.txt", "cp /tmp/x tools/secret_scan_exemples.txt", "mv x tools/secret_scan_exemples.txt",
                         "rm tools/secret_scan_exemples.txt", "touch tools/secret_scan_exemples.txt", "chmod +x tools/secret_scan_exemples.txt",
                         f"echo x > {self.a.espace}/tools/secret_scan_exemples.txt"):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.espace), "C")

    def test_temoin_les_memes_formes_vers_journal_refus_sont_deja_refusees(self):
        """Témoin (vert sur main, R1 de la revue) : les dix mêmes formes visant tools/journal_refus.py, déjà protégé, reçoivent la clé C ; le rouge de la
        liste vient donc de la liste seule, non d'une forme que la règle C ne verrait pas."""
        for commande in ("echo x >> tools/journal_refus.py", "echo x > tools/journal_refus.py", "tee tools/journal_refus.py",
                         "sed -i s/a/b/ tools/journal_refus.py", "cp /tmp/x tools/journal_refus.py", "mv x tools/journal_refus.py",
                         "rm tools/journal_refus.py", "touch tools/journal_refus.py", "chmod +x tools/journal_refus.py",
                         f"echo x > {self.a.espace}/tools/journal_refus.py"):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.espace), "C")

    def test_lecture_toujours_permise(self):
        for commande in ("cat tools/secret_scan_exemples.txt", "sed -n 1,5p tools/secret_scan_exemples.txt"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, cwd=self.a.espace))


if __name__ == "__main__":
    unittest.main()
