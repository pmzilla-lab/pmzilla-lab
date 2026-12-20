"""Crochets Git : échec fermé devant SystemExit et KeyboardInterrupt (décisions R-20261128-39 et R-20261128-40, analyse « except Exception et
SystemExit dans les gardes », sections 2 et 3 : « Une SystemExit(0) à l'import ou dans ces appels donne le code 0, et le commit passe sans aucun des
cinq contrôles. OUVERTE. » ; « Le principe : aucun code d'un module importé ne tourne avant le verdict […] Tout se rattrape par `BaseException`. »).

Un dépôt jetable reçoit une COPIE des outils (les crochets sont liés comme le fait tools/install_hooks.sh : .git/hooks/<nom> -> ../../tools/hooks/<nom>).
Un module importé par un crochet (finish_lock, lab_paths, sensitive_names, secret_scan) est remplacé par un mutant : le texte du vrai module, suivi
d'une ligne qui lève SystemExit(0), ou d'une fonction qui lève. Attendu : le commit, la fusion ou la mise à jour de main est refusé (code non nul).

    bash tests/run_all.sh garde_session

Hors session (CLAUDECODE retiré) ; verrou de fin fait à la main (pid du test, vivant) ; PMZILLA_SKIP_GREEN_CHECK pose le contournement du lancement vert
(il ne change rien au gel ni aux noms ni aux secrets).
"""
import hashlib
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
MODULES = ("finish_lock.py", "lab_paths.py", "sensitive_names.py", "secret_scan.py", "identifiants_personnels.py", "commit_names_scan.py")
CROCHETS = ("pre-commit", "pre-merge-commit", "reference-transaction")

LEVE_SORTIE = "raise SystemExit(0)\n"
LEVE_INTERRUPTION = "raise KeyboardInterrupt\n"
LEVE_SORTIE_VIDE = "import sys\nsys.exit()\n"
FINISH_LOCK_FONCTIONS = "".join(f"def {nom}(*a, **k):\n    raise SystemExit(0)\n\n\n" for nom in ("freeze_scope", "freezes", "read_lock", "owner_dead"))
LAB_PATHS_FONCTIONS = "".join(f"def {nom}(*a, **k):\n    raise SystemExit(0)\n\n\n" for nom in ("resolve_or_exit", "local_file"))
SECRET_FONCTIONS = "".join(f"def {nom}(*a, **k):\n    raise SystemExit(0)\n\n\n" for nom in ("check", "label"))
PARSE_DECLARED = "def parse_declared(*a, **k):\n    raise SystemExit(0)\n"
PHRASE_SECRETS = "pre-commit : recherche de secrets impossible ("
# les cinq fonctions de sensitive_names que pre-commit appelle vraiment (revue Opus, B1) : un mutant par fonction, jamais toutes ensemble
FONCTIONS_SENSIBLES = ("common_word_lines", "parse_names", "names_with_extract", "patterns", "line_matches")

NOM_SENSIBLE = "EquipeTest"
CORPS = "aB3dE5gH7jK9mN2pQ4rS6tU8vW1xY0zCAbCd"


def env_propre():
    env = {k: v for k, v in os.environ.items() if not (k.startswith("GIT_") or k in ("CLAUDECODE", "FINISH_LOCK_TOKEN", "PMZILLA_FINISH_LOCK_MAX_AGE",
                                                                                         "PMZILLA_NOMS", "PMZILLA_LAB_SENSITIVE_NAMES", "PMZILLA_LAB_RUN"))}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PMZILLA_SKIP_GREEN_CHECK"] = "1"
    return env


class Depot:
    """Dépôt jetable avec copie des outils et des trois crochets liés ; main a un commit de plus que sa base, feat/x un commit à elle."""

    def __init__(self, testcase, mutants=None, verrou=False):
        self.racine = Path(os.path.realpath(tempfile.mkdtemp(prefix="crochets-")))
        testcase.addCleanup(shutil.rmtree, self.racine, ignore_errors=True)
        self.env = env_propre()
        self.env.update({"GIT_CONFIG_GLOBAL": str(self.racine / "gitconfig"), "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_CEILING_DIRECTORIES": str(self.racine.parent)})
        self.d = self.racine / "depot"
        (self.d / "tools" / "hooks").mkdir(parents=True)
        for nom in MODULES:
            shutil.copy2(OUTILS / nom, self.d / "tools" / nom)
        for nom in CROCHETS:
            shutil.copy2(OUTILS / "hooks" / nom, self.d / "tools" / "hooks" / nom)
        for cle, valeur in (("user.email", "t@example.org"), ("user.name", "test"), ("init.defaultBranch", "main")):
            self.git("config", "--global", cle, valeur, cwd=self.racine)
        self.git("init", "-q", ".")
        self.ecrire("f.txt", "base\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.git("switch", "-q", "-c", "feat/x")
        self.ecrire("b.txt", "b\n")
        self.git("add", "b.txt")
        self.git("commit", "-q", "-m", "branche")
        self.git("switch", "-q", "main")
        self.ecrire("m.txt", "m\n")
        self.git("add", "m.txt")
        self.git("commit", "-q", "-m", "main avance")
        self.avant = self.git("rev-parse", "main").strip()
        (self.d / "Flux-Lab").mkdir()
        (self.d / "Flux-Lab" / "noms-sensibles.txt").write_text(f"{NOM_SENSIBLE}\n", encoding="utf-8")
        self.env["PMZILLA_LAB_WORKSPACE"] = str(self.d)
        for nom, ajout in (mutants or {}).items():
            chemin = self.d / "tools" / nom
            chemin.write_text(chemin.read_text(encoding="utf-8") + "\n" + ajout, encoding="utf-8")
        for nom in CROCHETS:
            os.symlink(f"../../tools/hooks/{nom}", self.d / ".git" / "hooks" / nom)
        if verrou:
            dossier = self.d / ".git" / "pmzilla-fin-en-cours"
            dossier.mkdir()
            (dossier / "pid").write_text(str(os.getpid()), encoding="utf-8")
            (dossier / "debut").write_text(str(int(time.time())), encoding="utf-8")
            (dossier / "branche").write_text("feat/autre", encoding="utf-8")
            (dossier / "jeton").write_text("jeton-du-verrou", encoding="utf-8")

    def ecrire(self, chemin, texte):
        (self.d / chemin).write_text(texte, encoding="utf-8")

    def git(self, *args, cwd=None):
        r = subprocess.run(["git", *args], cwd=cwd or self.d, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        if r.returncode != 0 and args[:1] not in (("commit",), ("merge",), ("update-ref",)):
            raise AssertionError(f"git {args} : {r.stderr}")
        return r.stdout if r.returncode == 0 else r

    def lancer(self, *args):
        """(code, sortie d'erreur) d'une commande Git qui déclenche un crochet."""
        r = subprocess.run(["git", *args], cwd=self.d, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return r.returncode, r.stderr

    def main(self):
        return subprocess.run(["git", "rev-parse", "main"], cwd=self.d, env=self.env, capture_output=True, text=True).stdout.strip()


class Temoins(unittest.TestCase):
    """Non-régression : modules intacts, les crochets font leur travail."""

    def test_commit_propre_passe(self):
        d = Depot(self)
        d.ecrire("ok.md", "texte sans nom\n")
        d.git("add", "ok.md")
        self.assertEqual(d.lancer("commit", "-q", "-m", "propre")[0], 0)

    def test_commit_avec_nom_sensible_refuse(self):
        d = Depot(self)
        d.ecrire("f.md", f"une {NOM_SENSIBLE} ici\n")
        d.git("add", "f.md")
        self.assertNotEqual(d.lancer("commit", "-q", "-m", "nom")[0], 0)

    def test_commit_avec_secret_refuse(self):
        d = Depot(self)
        d.ecrire("f.md", "jeton : gh" + "p_" + CORPS + "\n")
        d.git("add", "f.md")
        self.assertNotEqual(d.lancer("commit", "-q", "-m", "secret")[0], 0)

    def test_commit_refuse_sous_verrou(self):
        d = Depot(self, verrou=True)
        d.ecrire("ok.md", "texte sans nom\n")
        d.git("add", "ok.md")
        self.assertNotEqual(d.lancer("commit", "-q", "-m", "verrou")[0], 0)

    def test_fusion_refusee_sous_verrou(self):
        d = Depot(self, verrou=True)
        self.assertNotEqual(d.lancer("merge", "--no-ff", "--no-edit", "feat/x")[0], 0)
        self.assertEqual(d.main(), d.avant)

    def test_mise_a_jour_de_main_refusee_sous_verrou(self):
        d = Depot(self, verrou=True)
        self.assertNotEqual(d.lancer("update-ref", "refs/heads/main", d.base)[0], 0)
        self.assertEqual(d.main(), d.avant)


# Mutants : (description, {module: texte ajouté})
SORTIES = (
    ("finish_lock : SystemExit(0) en fin de module", {"finish_lock.py": LEVE_SORTIE}),
    ("finish_lock : sys.exit() en fin de module", {"finish_lock.py": LEVE_SORTIE_VIDE}),
    ("finish_lock : freeze_scope, freezes, read_lock et owner_dead lèvent SystemExit(0)", {"finish_lock.py": FINISH_LOCK_FONCTIONS}),
    ("finish_lock : KeyboardInterrupt en fin de module", {"finish_lock.py": LEVE_INTERRUPTION}),
)


class PreCommit(unittest.TestCase):
    """pre-commit : un module importé sort ou s'interrompt, le commit est refusé quand même."""

    def test_finish_lock_mutant_sous_verrou(self):
        for nom, mutants in SORTIES:
            with self.subTest(mutant=nom):
                d = Depot(self, mutants, verrou=True)
                d.ecrire("ok.md", "texte sans nom\n")
                d.git("add", "ok.md")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé sous verrou : {erreur[-300:]}")

    def test_finish_lock_mutant_nom_sensible_sans_verrou(self):
        for nom, mutants in SORTIES:
            with self.subTest(mutant=nom):
                d = Depot(self, mutants)
                d.ecrire("f.md", f"une {NOM_SENSIBLE} ici\n")
                d.git("add", "f.md")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé avec un nom sensible : {erreur[-300:]}")

    def test_lab_paths_mutant_nom_sensible(self):
        for nom, mutants in (("lab_paths : SystemExit(0) en fin de module", {"lab_paths.py": LEVE_SORTIE}),
                             ("lab_paths : resolve_or_exit et local_file lèvent SystemExit(0)", {"lab_paths.py": LAB_PATHS_FONCTIONS}),
                             ("lab_paths : KeyboardInterrupt en fin de module", {"lab_paths.py": LEVE_INTERRUPTION})):
            with self.subTest(mutant=nom):
                d = Depot(self, mutants)
                d.ecrire("f.md", f"une {NOM_SENSIBLE} ici\n")
                d.git("add", "f.md")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé avec un nom sensible : {erreur[-300:]}")

    def test_sensitive_names_mutant_nom_sensible(self):
        cas = [("sensitive_names : SystemExit(0) en fin de module", {"sensitive_names.py": LEVE_SORTIE}),
               ("sensitive_names : KeyboardInterrupt en fin de module", {"sensitive_names.py": LEVE_INTERRUPTION})]
        cas += [(f"sensitive_names : {f} lève SystemExit(0)", {"sensitive_names.py": f"def {f}(*a, **k):\n    raise SystemExit(0)\n"})
                for f in FONCTIONS_SENSIBLES]
        for nom, mutants in cas:
            with self.subTest(mutant=nom):
                d = Depot(self, mutants)
                d.ecrire("f.md", f"une {NOM_SENSIBLE} ici\n")
                d.git("add", "f.md")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé avec un nom sensible : {erreur[-300:]}")

    def test_secret_scan_mutant_secret_indexe(self):
        for nom, mutants in (("secret_scan : SystemExit(0) en fin de module", {"secret_scan.py": LEVE_SORTIE}),
                             ("secret_scan : check et label lèvent SystemExit(0)", {"secret_scan.py": SECRET_FONCTIONS}),
                             ("secret_scan : KeyboardInterrupt en fin de module", {"secret_scan.py": LEVE_INTERRUPTION})):
            with self.subTest(mutant=nom):
                d = Depot(self, mutants)
                d.ecrire("f.md", "jeton : gh" + "p_" + CORPS + "\n")
                d.git("add", "f.md")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé avec un secret indexé : {erreur[-300:]}")
                self.assertIn(PHRASE_SECRETS, erreur, "la phrase de D8 manque (« recherche de secrets impossible »)")

    def test_secret_scan_parse_declared_mutant(self):
        """La liste des exemples déclarés (L207) : parse_declared sort en code 0, le commit est refusé avec la phrase de D8 (revue Opus, B6)."""
        for nom, mutants in (("secret_scan : parse_declared lève SystemExit(0)", {"secret_scan.py": PARSE_DECLARED}),):
            with self.subTest(mutant=nom):
                d = Depot(self, mutants)
                jeton = "gh" + "p_" + CORPS
                empreinte = hashlib.sha256(jeton.encode()).hexdigest()
                d.ecrire("f.md", f"jeton : {jeton}\n")
                (d.d / "tools" / "secret_scan_exemples.txt").write_text(f"# exemples déclarés\nf.md {empreinte}  # exemple de format\n", encoding="utf-8")
                d.git("add", "f.md", "tools/secret_scan_exemples.txt")
                code, erreur = d.lancer("commit", "-q", "-m", "x")
                self.assertNotEqual(code, 0, f"le commit est passé avec une liste d'exemples : {erreur[-300:]}")
                self.assertIn(PHRASE_SECRETS, erreur)


class PreMergeCommit(unittest.TestCase):
    """pre-merge-commit : finish_lock sort ou s'interrompt sous un verrou d'une autre fin, la fusion est refusée quand même, main inchangé."""

    def test_finish_lock_mutant(self):
        for nom, mutants in SORTIES:
            with self.subTest(mutant=nom):
                d = Depot(self, mutants, verrou=True)
                code, erreur = d.lancer("merge", "--no-ff", "--no-edit", "feat/x")
                self.assertNotEqual(code, 0, f"la fusion est passée sous verrou : {erreur[-300:]}")
                self.assertEqual(d.main(), d.avant)


class ReferenceTransaction(unittest.TestCase):
    """reference-transaction : finish_lock sort ou s'interrompt sous un verrou d'une autre fin, la mise à jour de main est refusée quand même."""

    def test_finish_lock_mutant(self):
        for nom, mutants in SORTIES:
            with self.subTest(mutant=nom):
                d = Depot(self, mutants, verrou=True)
                code, erreur = d.lancer("update-ref", "refs/heads/main", d.base)
                self.assertNotEqual(code, 0, f"main a été mise à jour sous verrou : {erreur[-300:]}")
                self.assertEqual(d.main(), d.avant)


if __name__ == "__main__":
    unittest.main()
