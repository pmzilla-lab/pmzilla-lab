"""
le gabarit zsh des fichiers d'étape de l'auteur (tools/etapes/modele-geste.zsh) et la simulation
(tools/simulation_geste.py).

 - la vérification statique du corps, sur des textes : liste fermée de lectures, commandes hors faire (directes, dans $(…), des apostrophes inverses, après un tube ou &&),
   git avec --output ou -o, redirections hors faire (vers /dev/null et $ETAPE_DIR admises), document intégré ;
 - le gabarit en vrai : journal daté, lien, bandeau, ligne « code <n> (OK|ÉCHEC) », `faire` affiché à blanc sous ETAPE_A_BLANC=1 ;
 - l'outil : marqueur, syntaxe, commande hors faire, redirection, essai rouge, aucune variable de base de données dans l'essai, `zsh -f` (aucun fichier de démarrage lu).

    python3 -I -B -m unittest discover -s tests/simulation_geste -k test_simulation_geste. -k .Declarations. -k .Requetes. -k .ControleAgents. -k .ControleRevue. -k .ControleMotDePasse. -k .ControleRequete. -k .Planifier. -k .Conclure. -k .EchoMasque. -k .MasqueEtenduModele. -k .ValeursModele. -k .ArretModele. -k .BlocModele. -k .TemplateTest. -k .SimulationBloc.test_un_ -k .SimulationBloc.test_le_bloc -k .SimulationBloc.test_redefinition -k .SimulationBloc.test_sortir -k .Refusals. -k .Uses. -k .Blanks. -k .Code. -k .Header. -k .Simulated. -q
"""
import functools
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
GABARIT = RACINE / "tools" / "etapes" / "modele-geste.zsh"
OUTIL = RACINE / "tools" / "simulation_geste.py"
sys.path.insert(0, str(RACINE / "tools"))
import simulation_geste  # noqa: E402

CORPS = "# ===== CORPS DU FICHIER ====="
ZSH = shutil.which("zsh") or "/bin/zsh"
_PASSWORD = "EXAMPLE_APP_DB_PASSWORD"
SETTINGS = {"password_prefix": _PASSWORD,
            "password_variables": [_PASSWORD, _PASSWORD + "_EXAMPLE_DATA", _PASSWORD + "_EXAMPLE_DATA_VIEWS"],
            "launcher_process": "ci/run_job.sh",
            "container_filters": ["example-ci-", "example-app-test-db"],
            "container_label": "conteneur de preuve ou de test",
            "rehearsal_script": "rehearse.sh",
            "clearance_tool": "tools/clearance.py",
            "image_file": "compose.yml",
            "throwaway_server": "example-app-simulation"}
EMPTY_HEADER = "STEP_PASSWORD_PREFIX=(); STEP_PASSWORD_NAMES=()"


def filled(texte: str) -> str:
    """The template with its password names line filled from SETTINGS; any other text is returned as is."""
    return texte.replace(EMPTY_HEADER, simulation_geste.expected_step_header(SETTINGS))


def write_settings(tree: Path) -> None:
    (tree / "workshop.json").write_text(json.dumps({"simulation_geste": SETTINGS}), encoding="utf-8")


def verifier(corps: str):
    return simulation_geste.verifier_corps(corps.split("\n"))


class VerificationStatique(unittest.TestCase):
    def test_lectures_de_la_liste_fermee_admises(self):
        for ligne in ('print -r -- "bonjour"', 'echo ok', 'printf "%s\\n" "$HOME"', 'x=$(date +%H)', 'cd "$ETAPE_DIR"', 'ls -la', 'dirname "$0"', 'basename "$0"',
                      '[[ -f "$ETAPE_DIR/a" ]] && echo oui || echo non', 'test -d /tmp', 'git status', 'git -C "$X" diff --stat', 'git log --oneline -3', 'git rev-parse HEAD',
                      'git show HEAD', 'git worktree list', 'git --no-pager log', 'command -v zsh', 'local a=1', 'true', ':', 'return 0', 'sortir 0', 'exit 3',
                      'if [ -f x ]; then echo a; else echo b; fi', 'for f in a b; do print -r -- "$f"; done', 'while false; do :; done', 'a=1 b=2', 'faire psql -c "select 1"',
                      'faire rm -rf "$X"; echo fini', '# commentaire : rm -rf /', 'mon_aide() { echo x; }', 'case "$x" in a) echo a ;; *) echo b ;; esac',
                      '[[ -f "$X" && "$Y" == 42 || -d z ]] && echo ok', 'if [[ -f a && -d b ]]; then echo c; fi', 'LISTE=(.claude/a.json .claude/b.md)', 'LISTE=("$HOME/x" "$(date +%H)")', 'contenu="$(<"$ETAT")"'):
            with self.subTest(ligne=ligne):
                self.assertIsNone(verifier(ligne))

    def test_commande_hors_faire_directe_en_substitution_en_tube_ou_apres_et(self):
        for ligne, mot in (('psql -c "select 1"', "psql"), ('rm -rf "$X"', "rm"), ('uv run tools/x.py', "uv"), ('x=$(psql -c y)', "psql"), ('echo $(rm x)', "rm"),
                           ('echo "a $(rm x) b"', "rm"), ('echo `rm x`', "rm"), ('cat < <(rm x)', "cat"), ('echo a | rm x', "rm"), ('echo a && rm x', "rm"), ('echo a || rm x', "rm"),
                           ('echo a; rm x', "rm"), ('echo a &', None), ('faire true && rm x', "rm"), ('faire echo $(rm x)', "rm"), ('echo a | tee fichier', "tee"),
                           ('FOO=1 psql', "psql"), ('if rm x; then echo; fi', "rm"), ('git push', "git"), ('git commit -m x', "git"), ('git -c core.pager=x log', "git"),
                           ('git worktree add x', "git"), ('git diff --output=f', "git"), ('git log -o f', "git"), ('git status --output f', "git"), ('command rm x', "command"),
                           ('eval "rm x"', "eval"), ('source x', "source"), ('. ./x', "."), ('env x', "env"), ('touch x', "touch"), ('mkdir x', "mkdir"), ('x=$(echo $(rm y))', "rm"), ('LISTE=(a $(rm y))', "rm"), ('LISTE=(a b) ; rm x', "rm"), ('[[ -f a && -d b ]] && rm x', "rm"), ('[[ -f a ]] && rm x', "rm")):
            with self.subTest(ligne=ligne):
                refus = verifier(ligne)
                if mot is None:
                    self.assertIsNone(refus)
                else:
                    self.assertEqual(refus[0], "commande", ligne)
                    self.assertEqual(refus[2], mot)

    def test_redirections(self):
        for ligne in ('echo x > /dev/null', 'echo x >/dev/null 2>&1', 'echo x > "$ETAPE_DIR/a.txt"', 'echo x >> $ETAPE_DIR/a.txt', 'echo x > ${ETAPE_DIR}/b',
                      'echo x 2>/dev/null', 'echo x >&2', 'echo x < /dev/null', 'faire echo x > /dev/null', '[ -f x ] 2>/dev/null'):
            with self.subTest(ligne=ligne):
                self.assertIsNone(verifier(ligne))
        for ligne in ('echo x > "$HOME/x"', 'echo x >> /tmp/x', 'echo x > x', 'echo x >| y', 'echo x &> y', 'echo x 2> /etc/passwd', 'faire echo x > "$HOME/x"', 'echo x >"$ETAPE_DIRX/a"',
                      'echo x > $ETAPE_DIR', 'cat <<EOF', 'cat <<< "x"', 'echo x > "$ETAPE_DIR/../x" ; echo > y'):
            with self.subTest(ligne=ligne):
                refus = verifier(ligne)
                self.assertIsNotNone(refus, ligne)

    def test_les_fonctions_du_corps_sont_admises_et_leurs_lignes_verifiees(self):
        self.assertIsNone(verifier('aide() {\n  faire rm x\n  print -r -- ok\n}\naide'))
        self.assertEqual(verifier('aide() {\n  rm x\n}\naide'), ("commande", 2, "rm"))
        self.assertEqual(verifier('rm x\naide() { faire true; }'), ("commande", 1, "rm"))
        self.assertEqual(verifier('aide'), ("commande", 1, "aide"))

    def test_numero_de_ligne_et_continuation(self):
        corps = 'echo a\n\necho b \\\n  && rm x\necho c'
        refus = simulation_geste.verifier_corps(corps.split("\n"), 10)
        self.assertEqual(refus, ("commande", 12, "rm"))
        self.assertEqual(simulation_geste.verifier_corps(['echo a', 'psql'], 20), ("commande", 21, "psql"))

    def test_corps_du_script(self):
        texte = GABARIT.read_text(encoding="utf-8")
        lignes, premiere = simulation_geste.corps_du_script(texte)
        self.assertEqual(lignes[0], "sortir 0")
        self.assertEqual(texte.split("\n")[premiere - 1], "sortir 0")
        self.assertIsNone(simulation_geste.corps_du_script("# rien\n"))
        self.assertIsNone(simulation_geste.verifier_corps(lignes, premiere))


def construire(dossier: Path, corps: str, nom="essai.zsh", gabarit=None) -> Path:
    texte = filled(gabarit if gabarit is not None else GABARIT.read_text(encoding="utf-8"))
    tete = texte.split(CORPS)[0]
    tete = tete.replace('ETAPE_NOM="modele-geste"', 'ETAPE_NOM="essai"')
    chemin = dossier / nom
    chemin.write_text(tete + CORPS + "\n" + corps.rstrip("\n") + "\n", encoding="utf-8")
    return chemin


@functools.lru_cache(maxsize=None)
def _tool_tree() -> tempfile.TemporaryDirectory:
    """The tool reads workshop.json at the root of its own tree: one temporary copy for the run, removed at exit."""
    directory = tempfile.TemporaryDirectory()
    tree = Path(os.path.realpath(directory.name))
    (tree / "tools" / "etapes").mkdir(parents=True)
    for source in (OUTIL, OUTIL.with_name("workshop_settings.py"), GABARIT):
        shutil.copy(source, tree / source.relative_to(RACINE))
    write_settings(tree)
    return directory


def tool_tree() -> Path:
    return Path(os.path.realpath(_tool_tree().name))


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(os.path.realpath(self._tmp.name))
        self.etapes = self.base / "etapes"
        self.etapes.mkdir()
        self.maison = self.base / "maison"
        self.maison.mkdir()
        self.outil = tool_tree() / "tools" / "simulation_geste.py"
        # Faux pgrep, docker, psql et osascript, seuls devant /usr/bin:/bin : aucun vrai outil n'est appelé et le contrôle « agents » ne dépend pas de l'état de la
        # machine (preuve en cours comprise). Les trois derniers notent leur seul nom, jamais leurs arguments : un appel en trop ou en moins rougit le test.
        self.fauxbin = self.base / "fauxbin"
        self.fauxbin.mkdir()
        (self.fauxbin / "pgrep").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        self.journal_faux = self.base / "appels-faux"
        for nom in ("docker", "psql", "osascript"):
            (self.fauxbin / nom).write_text(f"#!/bin/sh\necho {nom} >> {shlex.quote(str(self.journal_faux))}\nexit 0\n", encoding="utf-8")
        for nom in ("pgrep", "docker", "psql", "osascript"):
            (self.fauxbin / nom).chmod(0o755)

    def chemin_faux(self):
        return f"{self.fauxbin}:/usr/bin:/bin"

    def appels_faux(self):
        """Names of the fakes called since the last read, in order."""
        if not self.journal_faux.exists():
            return []
        noms = self.journal_faux.read_text(encoding="utf-8").split()
        self.journal_faux.unlink()
        return noms

    def lancer_script(self, script: Path, *, appels=("osascript",), **variables):
        """appels: the fakes expected outside the dry run, in order; a dry run expects none."""
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8", "ETAPE_DIR": str(self.etapes), "TMPDIR": str(self.base)}
        env.update(variables)
        self.appels_faux()
        r = subprocess.run([ZSH, "-f", str(script)], env=env, cwd=self.base, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        attendus = [] if env.get("ETAPE_A_BLANC") == "1" else list(appels)
        self.assertEqual(self.appels_faux(), attendus, "faux outils appelés\n" + r.stdout + r.stderr)
        return r

    def simuler(self, script: Path, **variables):
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8"}
        env.update(variables)
        self.appels_faux()
        r = subprocess.run([sys.executable, "-I", str(self.outil), str(script)], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=150)
        # A refused script (code 3) calls nothing; a played one (code 0 or 1, no declared request) calls docker once, for the containers check.
        self.assertEqual(self.appels_faux(), ["docker"] if r.returncode in (0, 1) else [], "faux outils appelés\n" + r.stdout + r.stderr)
        return r


class Gabarit(AvecDossier):
    def test_journal_lien_bandeau_et_code_zero(self):
        script = construire(self.base, 'faire print -r -- "agit"\nsortir 0')
        r = self.lancer_script(script)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        journaux = sorted(p for p in self.etapes.glob("essai-*.log"))
        self.assertEqual(len(journaux), 1)
        self.assertRegex(journaux[0].name, r"^essai-\d{8}-\d{6}\.log$")
        lien = self.etapes / "essai.log"
        self.assertTrue(lien.is_symlink())
        self.assertEqual(os.readlink(lien), journaux[0].name)
        texte = lien.read_text(encoding="utf-8")
        self.assertIn("+ print -r -- agit", texte)
        self.assertIn("agit\n", texte)
        self.assertIn("===== TERMINÉ : essai v1 =====", texte)
        self.assertIn("code 0 (OK)", texte)
        self.assertIn("Tu peux dire « fait » au chef d'orchestre.", texte)
        self.assertIn("===== TERMINÉ", r.stdout)
        self.assertLess(texte.index("agit"), texte.index("TERMINÉ"))

    def test_code_non_nul_dit_echec(self):
        script = construire(self.base, "sortir 7")
        r = self.lancer_script(script)
        self.assertEqual(r.returncode, 7)
        self.assertIn("code 7 (ÉCHEC)", (self.etapes / "essai.log").read_text(encoding="utf-8"))

    def test_refusal_returns_within_seconds_when_tee_never_ends(self):
        # Night red: the fake tee copies normally, then stays alive and holds the caller's output.
        (self.fauxbin / "tee").write_text('#!/bin/sh\n/usr/bin/tee "$@"; exec sleep 300\n', encoding="utf-8")
        (self.fauxbin / "tee").chmod(0o755)
        script = construire(self.base, "sortir 3")
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8", "ETAPE_DIR": str(self.etapes), "TMPDIR": str(self.base)}
        p = subprocess.Popen([ZSH, "-f", str(script)], env=env, cwd=self.base, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            output, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            output = None
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)   # own group: the fake tee never survives the test
            except (ProcessLookupError, PermissionError):
                pass
        if output is None:
            p.communicate(timeout=15)
            self.fail("the gesture did not release its output within 15 s: tee outlives it")
        self.assertEqual(p.returncode, 3, output)
        self.assertIn("code 3 (ÉCHEC)", output)
        self.assertEqual(self.appels_faux(), ["osascript"], "faux outils appelés")

    def test_a_blanc_n_execute_rien(self):
        marque = self.base / "marque"
        script = construire(self.base, f'faire touch "{marque}"\nfaire print -r -- "deux mots"\nsortir 0')
        r = self.lancer_script(script, ETAPE_A_BLANC="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(marque.exists())
        texte = (self.etapes / "essai.log").read_text(encoding="utf-8")
        self.assertIn(f"à blanc : touch {marque}", texte)
        self.assertIn("à blanc : print -r -- deux mots", texte)
        self.assertIn("ESSAI À BLANC", texte)
        self.assertIn("code 0 (OK)", texte)

    def test_deux_lancements_restent_distincts_et_le_lien_suit_le_dernier(self):
        script = construire(self.base, "sortir 0")
        self.lancer_script(script)
        os.rename(self.etapes / os.readlink(self.etapes / "essai.log"), self.etapes / "essai-20000101-000000.log")
        self.lancer_script(script)
        self.assertEqual(len(list(self.etapes.glob("essai-*.log"))), 2)
        self.assertNotEqual(os.readlink(self.etapes / "essai.log"), "essai-20000101-000000.log")

    def test_le_gabarit_lui_meme_passe_la_simulation(self):
        copie = self.base / "gabarit.zsh"
        copie.write_text(filled(GABARIT.read_text(encoding="utf-8")), encoding="utf-8")
        r = self.simuler(copie)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("simulation : verte (0 commande(s) en écho)", r.stdout)


class Simulation(AvecDossier):
    def test_verte_avec_commande_de_base_en_echo_et_lecture_hors_faire(self):
        script = construire(self.base, 'git status > /dev/null 2>&1\nfaire psql -c "drop table x"\nfaire uv run tools/x.py\nsortir 0')
        r = self.simuler(script)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertIn("à blanc : psql -c drop table x", r.stdout)
        self.assertIn("simulation : verte (2 commande(s) en écho)", r.stdout)

    def test_aucune_variable_de_base_de_donnees_dans_l_essai(self):
        script = construire(self.base, 'print -r -- "BASE=${EXAMPLE_APP_DB_PASSWORD:-absente} PORT=${EXAMPLE_PORT:-absent} SECRET=${JETON_SECRET:-absent}"\nsortir 0')
        r = self.simuler(script, EXAMPLE_PORT="5999", JETON_SECRET="x", **{"EXAMPLE_APP_DB_" + "PASSWORD": "valeur-secrete"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("BASE=absente PORT=absent SECRET=absent", r.stdout)
        self.assertNotIn("valeur-secrete", r.stdout + r.stderr)

    def test_zsh_f_ne_lit_aucun_fichier_de_demarrage(self):
        (self.maison / ".zshenv").write_text(f'print -r -- lu > "{self.base}/zshenv-lu"\n', encoding="utf-8")
        (self.maison / ".zshrc").write_text(f'print -r -- lu > "{self.base}/zshrc-lu"\n', encoding="utf-8")
        r = self.simuler(construire(self.base, "sortir 0"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.base / "zshenv-lu").exists())
        self.assertFalse((self.base / "zshrc-lu").exists())

    def test_commande_hors_faire_code_3_et_rien_n_est_lance(self):
        marque = self.base / "marque"
        for corps, mot in ((f'touch "{marque}"', "touch"), (f'echo a | touch "{marque}"', "touch"), (f'x=$(touch "{marque}")', "touch"), ('psql -c x', "psql"),
                           ('rm -rf "$HOME/x"', "rm"), ('uv run tools/y.py', "uv")):
            with self.subTest(corps=corps):
                r = self.simuler(construire(self.base, corps + "\nsortir 0"))
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(f"simulation : commande hors faire, ligne", r.stdout)
                self.assertIn(f": {mot}", r.stdout)
                self.assertFalse(marque.exists())

    def test_redirection_hors_faire_code_3_et_rien_n_est_ecrit(self):
        cible = self.maison / "x"
        r = self.simuler(construire(self.base, f'echo a > "{cible}"\nsortir 0'))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("simulation : redirection hors faire, ligne", r.stdout)
        self.assertFalse(cible.exists())
        for admise in ('echo a > /dev/null', 'echo a > "$ETAPE_DIR/note.txt"'):
            r = self.simuler(construire(self.base, admise + "\nsortir 0"))
            self.assertEqual(r.returncode, 0, admise + r.stdout)

    def test_git_avec_output_refuse(self):
        r = self.simuler(construire(self.base, f'git diff --output="{self.maison}/d"\nsortir 0'))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse((self.maison / "d").exists())

    def test_syntaxe_et_marqueur(self):
        r = self.simuler(construire(self.base, 'if [ x\nsortir 0'))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("simulation : syntaxe zsh refusée", r.stdout)
        sans = self.base / "sans.zsh"
        sans.write_text("#!/bin/zsh\nprint -r -- x\n", encoding="utf-8")
        r = self.simuler(sans)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("simulation : script hors gabarit (marqueur modele-geste absent)", r.stdout)
        sans_corps = self.base / "sans-corps.zsh"
        sans_corps.write_text("# modele-geste v1\nprint -r -- x\n", encoding="utf-8")
        r = self.simuler(sans_corps)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("hors gabarit", r.stdout)

    def test_essai_rouge_et_usage(self):
        r = self.simuler(construire(self.base, "sortir 3"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("simulation : rouge (code 3 à blanc)", r.stdout)
        env = {"PATH": self.chemin_faux(), "HOME": str(self.maison), "LANG": "C.UTF-8"}
        self.appels_faux()
        for arguments in ((), ("a", "b"), ("--aide",)):
            r = subprocess.run([sys.executable, "-I", str(self.outil), *arguments], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
            self.assertEqual(r.returncode, 2, arguments)
        r = subprocess.run([sys.executable, "-I", str(self.outil), str(self.base / "absent.zsh")], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.appels_faux(), [], "un usage refusé n'appelle aucun outil")

    def test_delai_depasse_est_rouge(self):
        import simulation_geste as s
        ancien = s.DELAI_ESSAI
        s.DELAI_ESSAI = 0.3
        self.addCleanup(setattr, s, "DELAI_ESSAI", ancien)
        for nom, valeur in (("lire_processus", ""), ("lire_conteneurs", "")):
            self.addCleanup(setattr, s, nom, getattr(s, nom))
            setattr(s, nom, lambda settings, valeur=valeur: valeur)
        script = construire(self.base, "while true; do :; done")
        import contextlib
        import io
        sortie = io.StringIO()
        self.appels_faux()
        with contextlib.redirect_stdout(sortie), mock.patch.dict(os.environ, {"PATH": self.chemin_faux(), "HOME": str(self.maison)}):
            code = s.simuler(str(script), SETTINGS)
        self.assertEqual(self.appels_faux(), [], "lectures simulées, essai à blanc interrompu : aucun outil appelé")
        self.assertEqual(code, 1)
        self.assertIn("simulation : rouge (délai dépassé)", sortie.getvalue())


if __name__ == "__main__":
    unittest.main()
