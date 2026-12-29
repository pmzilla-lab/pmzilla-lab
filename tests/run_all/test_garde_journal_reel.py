"""
Garde du journal réel : les trente scénarios du change test-strategy-run-all-real-journal-sandbox (hors « Helper call without -B », qui est
dans test_run_all.py avec GardeBytecode). Dossiers jetables, binaire enregistreur ou substitué, plateforme injectée, empreintes construites,
faux textes de module : jamais le vrai journal, jamais tests/run_all.sh.

    python3 -m unittest tests/run_all/test_garde_journal_reel.py -v

Contrat supposé pour verdict_garde (design D5) : il lève AssertionError (message de main) ou écrit l'information sur stderr / la renvoie ;
les tests lisent le texte levé, renvoyé ou écrit.
"""
import ast
import contextlib
import importlib
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
PROFIL = ICI / "journal_reel.sb"
MODULE = ICI / "test_run_all.py"
DARWIN = unittest.skipUnless(sys.platform == "darwin", "sandbox-exec n'existe que sur macOS")

MSG_MAIN = "le journal de session du vrai dossier de données a changé pendant la suite"
INFO = "run_all (information) : journal de session du compte modifié pendant la suite par un autre lancement"
LIGNE_PANNE = "run_all : journaux de session non écrits (écriture impossible)"
PRE_CANARI = "run_all : profil du journal réel inactif : "
LANCEMENT = "run_all : lancement hors de l'aide du journal réel : test_run_all.py:"
RESERVE = "run_all : réglage réservé de l'aide dans test_run_all.py : test_run_all.py:"


def aide():
    return importlib.import_module("aide_journal_reel")


def ecrire_exec(chemin, texte):
    Path(chemin).write_text(texte)
    os.chmod(chemin, os.stat(chemin).st_mode | stat.S_IXUSR)
    return str(chemin)


def garde_statique(texte):
    """Garde D6 sur un texte de module (ast, code seulement) : liste des phrases, une par ligne fautive."""
    arbre = ast.parse(texte)
    sub_ok = {"PIPE", "STDOUT", "DEVNULL", "TimeoutExpired", "CalledProcessError", "CompletedProcess"}
    aide_ok = {"chemin_journal_reel", "lancer_sous_profil", "canari_du_profil", "empreinte_du_journal_reel", "verdict_garde"}
    interdits_import = {"pty", "asyncio", "multiprocessing", "concurrent", "ctypes", "importlib"}
    noms = {"subprocess", "os", "aide_journal_reel"}
    objets = {id(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Attribute)}
    l1, l2 = set(), set()
    for n in ast.walk(arbre):
        ligne = getattr(n, "lineno", 0)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            o, a = n.value.id, n.attr
            if o == "subprocess" and a not in sub_ok:
                l1.add(ligne)
            if o == "os" and (a in {"system", "popen", "fork", "forkpty", "startfile"} or a.startswith(("exec", "spawn", "posix_spawn"))):
                l1.add(ligne)
            if o == "aide_journal_reel" and a not in aide_ok:
                l1.add(ligne)
            if o == "sys" and a == "modules":
                l1.add(ligne)
        if isinstance(n, ast.Import):
            for al in n.names:
                if al.asname or al.name.split(".")[0] in interdits_import:
                    l1.add(ligne)
        if isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] in {"subprocess", "os", "aide_journal_reel"} | interdits_import:
                l1.add(ligne)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"getattr", "__import__", "eval", "exec", "compile"}:
            l1.add(ligne)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in noms and id(n) not in objets:
            l1.add(ligne)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) \
                and n.func.value.id == "aide_journal_reel":
            f = n.func.attr
            if f in {"lancer_sous_profil", "canari_du_profil"}:
                if any(k.arg is None or k.arg in {"journal", "binaire", "profil", "systeme", "dossiers"} for k in n.keywords):
                    l2.add(ligne)
            if f == "verdict_garde":
                t = n.args[2] if len(n.args) >= 3 else None
                if not (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "sys" and t.attr == "platform"):
                    l2.add(ligne)
    return [LANCEMENT + str(x) for x in sorted(l1)] + [RESERVE + str(x) for x in sorted(l2)]


def texte_a_la_ligne(numero, code):
    return "import sys\n" + "\n" * (numero - 2) + code + "\n"


class Enregistreur(unittest.TestCase):
    """Base : dossier jetable et binaire enregistreur (écrit ses arguments, son cwd, une variable d'environnement, son stdin)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(os.path.realpath(self.tmp.name))
        self.trace = self.d / "trace"
        self.rec = ecrire_exec(self.d / "rec.sh",
                               '#!/bin/bash\n{ printf "%s\\n" "$@"; echo "ENV=$MARQUE"; echo "CWD=$PWD"; echo "IN=$(cat)"; } > ' + str(self.trace) + "\n")


class LancementSousProfil(Enregistreur):
    def test_launch_wrapped_on_macos(self):
        a = aide()
        a.lancer_sous_profil(["bash", "x"], systeme="darwin", binaire=self.rec, cwd=str(self.d), env={"MARQUE": "m", "PATH": "/usr/bin:/bin"},
                             input="entree", timeout=30, capture_output=True, text=True)
        lignes = self.trace.read_text().splitlines()
        self.assertEqual(lignes[:6], ["-f", str(PROFIL), "-D", "JOURNAL=" + a.chemin_journal_reel(), "bash", "x"])
        self.assertIn("ENV=m", lignes)
        self.assertIn("CWD=" + str(self.d), lignes)
        self.assertIn("IN=entree", lignes)

    @DARWIN
    def test_write_refused_under_the_profile(self):
        a = aide()
        A = self.d / "A"; A.mkdir()
        a.lancer_sous_profil(["/bin/bash", "-c", '/bin/bash -c "printf x > ' + str(A) + '/f" 2>/dev/null; exit 0'], journal=str(A))
        self.assertEqual(list(A.iterdir()), [])

    @DARWIN
    def test_write_through_a_hard_link_refused(self):
        a = aide()
        A = self.d / "A"; A.mkdir(); B = self.d / "B"; B.mkdir()
        (A / "cible").write_text("c")
        script = "ln %s/cible %s/lien 2>/dev/null && printf y >> %s/lien 2>/dev/null; exit 0" % (A, B, B)
        a.lancer_sous_profil(["/bin/bash", "-c", '/bin/bash -c "' + script + '"; exit 0'], journal=str(A))
        self.assertEqual((A / "cible").read_text(), "c")

    @DARWIN
    def test_write_allowed_beside(self):
        a = aide()
        A = self.d / "A"; A.mkdir(); B = self.d / "B"; B.mkdir()
        a.lancer_sous_profil(["/bin/bash", "-c", "printf x > %s/f" % B], journal=str(A))
        self.assertEqual((B / "f").read_text(), "x")

    @DARWIN
    def test_child_keeps_its_parent(self):
        r = aide().lancer_sous_profil(["/bin/bash", "-c", "echo $PPID"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), str(os.getpid()))

    def test_launch_unchanged_off_macos(self):
        out = self.d / "sortie"
        r = aide().lancer_sous_profil(["/bin/bash", "-c", 'printf "%s|" "$@" > ' + str(out), "zero", "a", "b"], systeme="linux", binaire=self.rec)
        self.assertFalse(self.trace.exists())
        self.assertEqual(out.read_text(), "a|b|")


class Canari(Enregistreur):
    def dossiers(self):
        A = self.d / "A"; A.mkdir(); B = self.d / "B"; B.mkdir()
        return (str(A), str(B))

    def profil(self, texte):
        p = self.d / "p.sb"; p.write_text(texte)
        return str(p)

    def lever(self, **kw):
        with self.assertRaises(AssertionError) as c:
            aide().canari_du_profil(dossiers=self.dossiers(), **kw)
        return str(c.exception)

    @DARWIN
    def test_active_profile(self):
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            aide().canari_du_profil()
        self.assertEqual((sortie.getvalue(), erreur.getvalue()), ("", ""))

    def test_binary_absent(self):
        m = self.lever(systeme="darwin", binaire=str(self.d / "absent"))
        self.assertIn(PRE_CANARI + "sandbox-exec introuvable", m)
        self.assertFalse(self.trace.exists())

    def test_sandbox_exec_fails_before_the_command(self):
        faux = ecrire_exec(self.d / "faux.sh", "#!/bin/bash\nexit 71\n")
        self.assertIn(PRE_CANARI + "sandbox-exec en échec (code 71)", self.lever(systeme="darwin", binaire=faux))

    @DARWIN
    def test_write_permitted_in_the_refused_folder(self):
        m = self.lever(systeme="darwin", profil=self.profil("(version 1) (allow default)"))
        self.assertIn(PRE_CANARI + "écriture permise dans le dossier refusé", m)

    @DARWIN
    def test_write_permitted_through_a_hard_link(self):
        p = self.profil('(version 1) (allow default) (deny file-write* (literal (string-append (param "JOURNAL") "/canari")))')
        self.assertIn(PRE_CANARI + "écriture permise par un lien physique", self.lever(systeme="darwin", profil=p))

    @DARWIN
    def test_write_refused_beside(self):
        d = self.dossiers()
        p = self.profil('(version 1) (allow default) (deny file-write* (subpath (param "JOURNAL"))) (deny file-write* (subpath "%s"))' % d[1])
        with self.assertRaises(AssertionError) as c:
            aide().canari_du_profil(dossiers=d, systeme="darwin", profil=p)
        self.assertIn(PRE_CANARI + "écriture refusée hors du dossier refusé", str(c.exception))

    def test_canary_skipped_off_macos(self):
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            aide().canari_du_profil(systeme="linux", binaire=self.rec)
        self.assertEqual((sortie.getvalue(), erreur.getvalue()), ("", ""))
        self.assertFalse(self.trace.exists())


class TentativeSurLeJournal(Enregistreur):
    def lancer(self, argv):
        return aide().lancer_sous_profil(argv, systeme="linux", capture_output=True, text=True)

    def test_attempt_in_captured_output(self):
        with self.assertRaises(AssertionError) as c:
            self.lancer(["bash", "-c", "echo '" + LIGNE_PANNE + "'"])
        self.assertTrue(str(c.exception).startswith("run_all : écriture tentée dans le journal réel : "))
        self.assertIn(self._testMethodName, str(c.exception))

    def test_attempt_from_a_launcher_reading_the_account_home(self):
        x = self.d / "x.sh"
        x.write_text("# getpwuid($<)\necho '" + LIGNE_PANNE + "'\n")
        with self.assertRaises(AssertionError) as c:
            self.lancer(["bash", str(x)])
        self.assertTrue(str(c.exception).startswith("run_all : écriture tentée dans le journal réel : "))

    def test_panne_line_from_a_copied_launcher_with_a_fake_home_does_not_fail(self):
        y = self.d / "y.sh"
        y.write_text("echo '" + LIGNE_PANNE + "'\n")
        r = self.lancer(["bash", str(y)])
        self.assertIn(LIGNE_PANNE, r.stdout)

    def test_output_without_the_line(self):
        r = self.lancer(["bash", "-c", "echo ok"])
        self.assertEqual(r.stdout.strip(), "ok")


class VerdictDeLaGarde(unittest.TestCase):
    def verdict(self, avant, apres, systeme):
        erreur = io.StringIO()
        try:
            with contextlib.redirect_stderr(erreur):
                retour = aide().verdict_garde(avant, apres, systeme)
        except AssertionError as e:
            return "echec", str(e)
        return "ok", erreur.getvalue() + str(retour or "")

    def test_shared_journal_rewritten_by_another_session_on_macos(self):
        etat, texte = self.verdict(((100, 1, 10, 1), ()), ((250, 2, 11, 1), ()), "darwin")
        self.assertEqual(etat, "ok")
        self.assertIn(INFO, texte)

    def test_write_that_kept_the_inode_on_macos(self):
        etat, texte = self.verdict(((100, 1, 10, 1), ()), ((250, 2, 10, 1), ()), "darwin")
        self.assertEqual(etat, "echec")
        self.assertIn(MSG_MAIN, texte)

    def test_hard_link_appeared_on_macos(self):
        etat, texte = self.verdict(((100, 1, 10, 1), ()), ((100, 1, 11, 2), ()), "darwin")
        self.assertEqual(etat, "echec")
        self.assertIn(MSG_MAIN, texte)

    def test_presence_entry_left_on_macos(self):
        etat, texte = self.verdict(((100, 1, 10, 1), ()), ((100, 1, 10, 1), ("4242",)), "darwin")
        self.assertEqual(etat, "echec")
        self.assertIn(MSG_MAIN, texte)

    def test_any_change_off_macos(self):
        etat, texte = self.verdict(((100, 1, 10, 1), ()), ((250, 2, 11, 1), ()), "linux")
        self.assertEqual(etat, "echec")
        self.assertIn(MSG_MAIN, texte)


class GardeStatiqueDuModule(unittest.TestCase):
    def un(self, numero, code, attendu):
        self.assertEqual(garde_statique(texte_a_la_ligne(numero, code)), attendu)

    def test_direct_subprocess_call(self):
        self.un(12, 'subprocess.run(["bash", "x"])', [LANCEMENT + "12"])

    def test_import_from_subprocess(self):
        self.un(3, "from subprocess import run", [LANCEMENT + "3"])

    def test_aliased_import(self):
        self.un(4, "import subprocess as sp", [LANCEMENT + "4"])

    def test_indirect_call(self):
        self.un(20, 'getattr(subprocess, "run")(["bash", "x"])', [LANCEMENT + "20"])

    def test_bare_module_read(self):
        self.un(21, "sp = subprocess", [LANCEMENT + "21"])

    def test_reserved_setting_passed(self):
        self.un(40, 'aide_journal_reel.lancer_sous_profil(["bash", "x"], journal="/tmp/a")', [RESERVE + "40"])

    def test_method_named_lancer_with_journal_keyword(self):
        self.un(50, 'self.lancer("--staged", journal="x")', [])

    def test_module_of_the_branch_passes(self):
        self.assertEqual(garde_statique(MODULE.read_text()), [])


if __name__ == "__main__":
    unittest.main()
