"""
reduire-gestes-auteur-session, D6 et D7 (R-20261205-45 G3 et G6) : le gabarit zsh des fichiers d'étape de l'auteur (tools/etapes/modele-geste.zsh) et la simulation
(tools/simulation_geste.py).

 - la vérification statique du corps, sur des textes : liste fermée de lectures, commandes hors faire (directes, dans $(…), des apostrophes inverses, après un tube ou &&),
   git avec --output ou -o, redirections hors faire (vers /dev/null et $ETAPE_DIR admises), document intégré ;
 - le gabarit en vrai : journal daté, lien, bandeau, ligne « code <n> (OK|ÉCHEC) », `faire` affiché à blanc sous ETAPE_A_BLANC=1 ;
 - l'outil : marqueur, syntaxe, commande hors faire, redirection, essai rouge, aucune variable de base de données dans l'essai, `zsh -f` (aucun fichier de démarrage lu).

    python3 -I -m unittest discover -s tests/simulation_geste -v
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
GABARIT = RACINE / "tools" / "etapes" / "modele-geste.zsh"
OUTIL = RACINE / "tools" / "simulation_geste.py"
sys.path.insert(0, str(RACINE / "tools"))
import simulation_geste  # noqa: E402

CORPS = "# ===== CORPS DU FICHIER ====="
ZSH = shutil.which("zsh") or "/bin/zsh"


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
    texte = (gabarit if gabarit is not None else GABARIT.read_text(encoding="utf-8"))
    tete = texte.split(CORPS)[0]
    tete = tete.replace('ETAPE_NOM="modele-geste"', 'ETAPE_NOM="essai"')
    chemin = dossier / nom
    chemin.write_text(tete + CORPS + "\n" + corps.rstrip("\n") + "\n", encoding="utf-8")
    return chemin


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(os.path.realpath(self._tmp.name))
        self.etapes = self.base / "etapes"
        self.etapes.mkdir()
        self.maison = self.base / "maison"
        self.maison.mkdir()
        # Faux pgrep et docker vides : le contrôle « agents » de la simulation ne dépend pas de l'état de la machine (preuve en cours comprise).
        self.fauxbin = self.base / "fauxbin"
        self.fauxbin.mkdir()
        (self.fauxbin / "pgrep").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (self.fauxbin / "docker").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        for nom in ("pgrep", "docker"):
            (self.fauxbin / nom).chmod(0o755)

    def lancer_script(self, script: Path, **variables):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.maison), "LANG": "C.UTF-8", "ETAPE_DIR": str(self.etapes), "TMPDIR": str(self.base)}
        env.update(variables)
        return subprocess.run([ZSH, "-f", str(script)], env=env, cwd=self.base, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)

    def simuler(self, script: Path, **variables):
        env = {"PATH": f"{self.fauxbin}:{os.environ.get('PATH', '')}", "HOME": str(self.maison), "LANG": "C.UTF-8"}
        env.update(variables)
        return subprocess.run([sys.executable, "-I", str(OUTIL), str(script)], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=150)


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
        r = self.simuler(GABARIT)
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
        script = construire(self.base, 'print -r -- "BASE=${PMZILLA_LAB_DB_PASSWORD:-absente} PORT=${DBTEST_PORT:-absent} SECRET=${JETON_SECRET:-absent}"\nsortir 0')
        r = self.simuler(script, DBTEST_PORT="5999", JETON_SECRET="x", **{"PMZILLA_LAB_DB_" + "PASSWORD": "valeur-secrete"})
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
        for arguments in ((), ("a", "b"), ("--aide",)):
            r = subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
            self.assertEqual(r.returncode, 2, arguments)
        r = subprocess.run([sys.executable, "-I", str(OUTIL), str(self.base / "absent.zsh")], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        self.assertEqual(r.returncode, 2)

    def test_delai_depasse_est_rouge(self):
        import simulation_geste as s
        ancien = s.DELAI_ESSAI
        s.DELAI_ESSAI = 1
        self.addCleanup(setattr, s, "DELAI_ESSAI", ancien)
        for nom, valeur in (("lire_processus", ""), ("lire_conteneurs", "")):
            self.addCleanup(setattr, s, nom, getattr(s, nom))
            setattr(s, nom, lambda valeur=valeur: valeur)
        script = construire(self.base, "while true; do :; done")
        import contextlib
        import io
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            code = s.simuler(str(script))
        self.assertEqual(code, 1)
        self.assertIn("simulation : rouge (délai dépassé)", sortie.getvalue())


if __name__ == "__main__":
    unittest.main()
