"""
Tests des enveloppes figées du bac à sable de Bash (niveau 2 du bac à sable, tâches 7.2, 7.3, 7.5, 7.7 ; design D4, D5, D12 ; R-20261109-09, -12).

Chaque test bâtit un dossier jetable (tempfile) qui joue le dossier des outils figés : les enveloppes réelles du dépôt y sont copiées, les outils
figés sont des doublures qui notent leur dossier de travail, leurs arguments et leur environnement dans un dossier voisin, le relevé des
empreintes est écrit comme le fait le script de copie, et dossiers.conf nomme des dossiers jetables. Rien ne touche le vrai dossier des outils
figés, ni la vraie base, ni GitHub, ni Docker. Les enveloppes sont lancées par /bin/bash, comme le fait la session.

    bash tests/run_all.sh outils_figes
"""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "tools" / "outils_figes"
sys.path.insert(0, str(RACINE / "tools"))
import sandbox_config  # noqa: E402

ENVELOPPES = ("ci_local.sh", "gh_issue.sh", "flow_views.sh", "worktree.sh", "npm_ci.sh", "gestes.sh", "pousser_main.sh", "migrer.sh")   # R-20261221 : migrer.sh rejoint la liste fermée (R-20261116-09 : compte aligné) ; avant : R-20261216 (R2 de la bascule) : fusionner_protegee.sh retirée de la liste ; avant : R-20261210-94, change test-strategy-protected-merge : fusionner_protegee.sh, construite et non installée ; avant : R-20261210-76 : pousser_main.sh rejoint la liste fermée (R-20261116-09 : compte aligné) ; avant : R-20261116-09 : gestes.sh (tâche 1.4 de session-gestures-transfer) rejoint la liste fermée
# La source du fichier géré (config/gere/) est exclue de l'édition publique (manifeste, R-20261108-03) : les cas qui la lisent sautent quand elle est absente,
# avec ce message ; dans le dépôt privé elle existe et ces cas tournent comme avant. Un test statique de tests/build_edition le garde (R-20261114-107).
SOURCE_GEREE_ABSENTE = f"{sandbox_config.SOURCE_RELATIVE} absent (exclu de l'édition publique)"
SANS_SOURCE_GEREE = unittest.skipUnless((RACINE / sandbox_config.SOURCE_RELATIVE).is_file(), SOURCE_GEREE_ABSENTE)
L97 = "outil figé : empreinte différente de son relevé, rien n'est lancé : {}"
L96_SOUS = "outil figé : sous-commande refusée : {}"
L96_ARG = "outil figé : argument refusé : {}"
ENV_FERME = {"PATH", "HOME", "LANG", "UV_OFFLINE", "UV_NO_CONFIG", "UV_CACHE_DIR", "UV_PYTHON", "GH_PROMPT_DISABLED", "GIT_TERMINAL_PROMPT",
             "PMZILLA_LAB_WORKSPACE", "PMZILLA_LAB_DATA", "PMZILLA_LAB_SENSITIVE_NAMES", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0",
             "GIT_CONFIG_KEY_1", "GIT_CONFIG_VALUE_1"}
ENV_GH_EN_PLUS = {"PMZILLA_GH_ISSUE_RACINE", "PMZILLA_GH_ISSUE_BASES_LECTURE", "PMZILLA_GH_ISSUE_BASES_SORTIE"}   # posées par l'enveloppe de l'outil de file seulement
CLES_CONF = ("maison", "workspace", "worktrees", "etapes", "scratchpad", "donnees", "noms", "crochets", "cache_uv", "python")
AJOUTES_PAR_LES_INTERPRETEURS = {"PWD", "SHLVL", "_", "OLDPWD", "LC_CTYPE"} | ({"__CF_USER_TEXT_ENCODING"} if sys.platform == "darwin" else set())   # R-20261111-13 : posée par CoreFoundation sous macOS

FAUX_CI = """#!/bin/bash
aux="{aux}"
{{ pwd -P; printf '%s\\n' "$@"; }} > "$aux/trace-ci-args.txt"
env > "$aux/trace-ci-env.txt"
if [ -f "$aux/verrou-liste.txt" ] && grep -qxF "$(pwd -P)" "$aux/verrou-liste.txt"; then echo "ci_local : fin de branche en cours" >&2; exit 7; fi
[ -f "$aux/code-ci.txt" ] && exit "$(cat "$aux/code-ci.txt")"
exit 0
"""
FAUX_PYTHON = """import json, os, sys
aux = "{aux}"
trace = {{"argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ)}}
open(aux + "/trace-{nom}.json", "w", encoding="utf-8").write(json.dumps(trace))
if "--sortie" in sys.argv:
    open(sys.argv[sys.argv.index("--sortie") + 1], "w", encoding="utf-8").write("{{}}")
fichier = aux + "/code-{nom}.txt"
sys.exit(int(open(fichier).read()) if os.path.exists(fichier) else 0)
"""
FAUX_UV = """#!/bin/sh
# uv run --script <chemin> <arguments> : lance le script avec l'interpréteur du test
shift 2
script=$1
shift
exec "{python}" "$script" "$@"
"""


def sha(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def liste_figee():
    """[(genre, chemin)] de la liste fermée du dépôt."""
    sortie = []
    for ligne in (SOURCE / "liste.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            genre, chemin = ligne.split(" ", 1)
            sortie.append((genre, chemin))
    return sortie


class Dossier(unittest.TestCase):
    """Le dossier des outils figés jetable, ses voisins et les lanceurs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.maison = self.base / "maison"
        self.figes = self.base / "outils-figes"
        self.aux = self.base / "aux"
        self.worktrees = self.base / "worktrees"
        self.etapes = self.base / "etapes"
        self.sessions = self.base / "sessions"
        self.scratch = self.sessions / "s1" / "scratchpad"
        self.workspace = self.base / "workspace"
        self.donnees = self.base / "donnees"
        self.noms = self.base / "noms.txt"
        self.hors = self.base / "ailleurs"
        self.crochets = self.base / "crochets"
        self.cache_uv = self.base / "cache-uv"
        for d in (self.maison / ".local" / "bin", self.figes, self.aux, self.worktrees, self.etapes, self.scratch, self.workspace, self.donnees,
                  self.hors, self.crochets, self.cache_uv):
            d.mkdir(parents=True, exist_ok=True)
        self.noms.write_text("fictif\n", encoding="utf-8")
        for nom in ENVELOPPES + ("enveloppe.sh",):
            (self.figes / nom).write_text((SOURCE / nom).read_text(encoding="utf-8"), encoding="utf-8")
        for genre, chemin in liste_figee():
            if genre == "C":
                self.ecrire(self.figes / "copie" / chemin, "# doublure\n")
        self.ecrire(self.figes / "copie" / "tools" / "ci_local.sh", FAUX_CI.format(aux=self.aux))
        for nom, chemin in (("gh", "gh_issue.py"), ("flow", "flow_views.py")):
            self.ecrire(self.figes / "copie" / "tools" / chemin, FAUX_PYTHON.format(aux=self.aux, nom=nom))
        uv = self.maison / ".local" / "bin" / "uv"
        self.ecrire(uv, FAUX_UV.format(python=sys.executable))
        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
        self.ecrire_conf()
        self.releve()

    # --- construction ------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def ecrire(chemin: Path, texte: str):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")

    def ecrire_conf(self, **remplace):
        valeurs = {"maison": self.maison, "workspace": self.workspace, "worktrees": self.worktrees, "etapes": self.etapes,
                   "scratchpad": self.sessions, "donnees": self.donnees, "noms": self.noms, "crochets": self.crochets, "cache_uv": self.cache_uv,
                   "python": sys.executable}
        valeurs.update(remplace)
        self.ecrire(self.figes / "dossiers.conf", "".join(f"{k}={v}\n" for k, v in valeurs.items() if v is not None))

    def releve(self):
        """Écrit empreintes.sha256 comme le script de copie : un « <sha256>  <nom> » par fichier du dossier, sauf le relevé."""
        lignes = []
        for chemin in sorted(self.figes.rglob("*")):
            if chemin.is_file() and chemin.name != "empreintes.sha256":
                lignes.append(f"{sha(chemin)}  {chemin.relative_to(self.figes).as_posix()}")
        self.ecrire(self.figes / "empreintes.sha256", "\n".join(lignes) + "\n")

    def worktree(self, nom="wt-a", inscrit=True):
        """Un worktree sous le dossier des worktrees ; inscrit, comme git le fait, par un fichier gitdir sous <workspace>/.git/worktrees/<nom>/."""
        chemin = self.worktrees / nom
        self.ecrire(chemin / ".git", "gitdir: ailleurs\n")
        if inscrit:
            self.ecrire(self.workspace / ".git" / "worktrees" / nom / "gitdir", f"{chemin.resolve()}/.git\n")
        return chemin

    def lance(self, enveloppe, *args, env=None, cwd=None):
        environ = {"PATH": "/usr/bin:/bin", "HOME": str(self.base)}
        environ.update(env or {})
        return subprocess.run(["/bin/bash", str(self.figes / enveloppe), *args], capture_output=True, text=True,
                              cwd=str(cwd or self.base), env=environ)

    def trace(self, nom):
        return json.loads((self.aux / f"trace-{nom}.json").read_text(encoding="utf-8"))

    def args_ci(self):
        return (self.aux / "trace-ci-args.txt").read_text(encoding="utf-8").splitlines()

    def rien_lance(self):
        self.assertEqual([p.name for p in self.aux.glob("trace-*")], [])

    def refuse(self, r, code, ligne, secrets=()):
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertEqual(r.stderr.strip(), ligne)
        for secret in secrets:
            self.assertNotIn(str(secret), r.stdout + r.stderr)
        self.rien_lance()


L95_UP = "outil figé : up refusé : l'espace de travail n'est pas sur main"


class TeteSurMain(Dossier):
    """Base de CiLocalUp et de CiLocalBuild : un espace de travail dont la tête (.git/HEAD) est lue sans lancer git ; elle commence sur main. Aucun test propre."""

    def setUp(self):
        super().setUp()
        self.tete("ref: refs/heads/main\n")

    def tete(self, texte):
        self.ecrire(self.workspace / ".git" / "HEAD", texte)


L95_BUILD = "outil figé : build refusé : l'espace de travail n'est pas sur main"


def git(*args, cwd, env_extra=None):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(cwd), "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}
    env.update(env_extra or {})
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} : {r.stderr}")
    return r.stdout.strip()


L95 = "outil figé : retrait refusé : {}"
L97_PATCHS = "outil figé : dossiers.conf : la clé patchs est sous un dossier où la session écrit ; aucun patch n'est écrit"
RETRAIT_PATCH = "outil figé : retrait fait (étiquette archive posée, patch vérifié)"
RETRAIT_DEJA_DANS_MAIN = "outil figé : retrait fait (étiquette archive posée, branche déjà dans main)"


class Liste(unittest.TestCase):
    """La liste fermée, ses dépendances (7.1) et son accord avec le fichier géré : un écart fait échouer ces tests."""

    def test_chaque_fichier_de_la_liste_existe(self):
        for genre, chemin in liste_figee():
            self.assertTrue(((SOURCE if genre == "E" else RACINE) / chemin).is_file(), chemin)

    @SANS_SOURCE_GEREE
    def test_les_enveloppes_exclues_par_le_fichier_gere_sont_dans_la_liste(self):
        noms_e = {chemin for genre, chemin in liste_figee() if genre == "E"}
        self.assertLessEqual(sandbox_config.noms_figes_attendus(RACINE), noms_e)
        self.assertLessEqual(set(ENVELOPPES) | {"enveloppe.sh"}, noms_e)
        self.assertEqual(noms_e, set(ENVELOPPES) | {"enveloppe.sh"})

    def test_les_reglages_de_la_file_sont_figes_et_exiges_par_l_enveloppe_de_l_outil_de_file(self):
        """Point (b) : gh_issue.py lit tools/roadmap_settings.yaml dans le dossier du code, donc dans la copie figée ; l'enveloppe le relève."""
        self.assertIn(("C", "tools/roadmap_settings.yaml"), liste_figee())
        texte = (SOURCE / "gh_issue.sh").read_text(encoding="utf-8").replace("\\\n", " ")
        self.assertIn("copie/tools/roadmap_settings.yaml", re.search(r"^fige_verifier (.*)$", texte, re.M).group(1).split())

    def test_pas_de_doublon_dans_la_liste(self):
        lignes = liste_figee()
        self.assertEqual(len(lignes), len(set(lignes)))

    def test_chaque_enveloppe_exige_au_relevé_des_noms_qui_viennent_de_la_liste(self):
        possibles = {"dossiers.conf"} | {chemin if genre == "E" else f"copie/{chemin}" for genre, chemin in liste_figee()}
        for nom in ENVELOPPES:
            texte = (SOURCE / nom).read_text(encoding="utf-8")
            m = re.search(r"^fige_verifier (.*)$", texte.replace("\\\n", " "), re.M)
            self.assertIsNotNone(m, nom)
            exigés = m.group(1).split()
            self.assertIn(nom, exigés)
            self.assertLessEqual(set(exigés), possibles, nom)

    def test_les_dependances_locales_des_outils_figes_sont_dans_la_liste(self):
        """Source : les imports des fichiers Python figés et les `$ICI/...` du script de CI ; un import qui sort de la liste fait échouer ce test."""
        figes = {chemin for genre, chemin in liste_figee() if genre == "C"}
        a_lire = [c for c in figes if c.endswith(".py")]
        manquants = []
        for chemin in a_lire:
            for ligne in (RACINE / chemin).read_text(encoding="utf-8").splitlines():
                m = re.match(r"^\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", ligne)
                if m and (RACINE / "tools" / f"{m.group(1)}.py").is_file() and f"tools/{m.group(1)}.py" not in figes:
                    manquants.append(f"{chemin} importe tools/{m.group(1)}.py")
        code = [l for l in (RACINE / "tools" / "ci_local.sh").read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#")]
        texte = "\n".join(code)
        for ref in set(re.findall(r'\$ICI/([A-Za-z0-9_./-]+)', texte)):
            visee = (Path("tools") / ref).as_posix()
            visee = os.path.normpath(visee)
            if visee not in figes:
                manquants.append(f"tools/ci_local.sh lit {visee}")
        self.assertEqual(sorted(set(manquants)), [])

    def test_aucun_chemin_de_test_dans_les_fichiers_de_l_outillage_figé(self):
        for chemin in SOURCE.iterdir():
            texte = chemin.read_text(encoding="utf-8")
            # Le dossier mothra/ du worktree est celui de npm-ci (D9) : seuls ses deux fichiers lus (verrou et version de Node) sont admis ; tout autre chemin sous mothra/ (dont mothra/**/test*) reste refusé.
            self.assertNotRegex(texte, r"\b(tests/|mothra/(?!package-lock\.json|\.node-version))", chemin.name)


if __name__ == "__main__":
    unittest.main()
