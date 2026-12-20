"""Aides communes de la suite dossier_revue (change review-dossier, groupe 1). Pas de préfixe `test_` : le module n'est pas collecté seul.

Un faux lab jetable : <tmp>/lab/workspace (dépôt principal, branche main, copie de tools/dossier_revue.py et de tools/lab_paths.py),
<tmp>/lab/brouillons (le dossier des brouillons), <tmp>/lab/worktrees (les worktrees liés). L'outil est lancé comme la session le lance :
`python3 -I <espace>/tools/dossier_revue.py …`, sans variable du lab (la racine de contenu vient du dossier Git commun). Jamais le vrai lab.
Aucune identité réelle : les commits portent un auteur sentinelle.
"""
import hashlib
import importlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"

SENTINELLE_NOM = "Zorglub Sentinelle"
SENTINELLE_MAIL = "zorglub.sentinelle@example.invalid"
CONTENU_UNIQUE = "LIGNE-UNIQUE-DU-CONTENU-REVU-4711"
MARQUE = "[auteur retiré]"
AUTEUR2_NOM = "Quasar Deuxieme"
AUTEUR2_MAIL = "quasar.deuxieme@example.invalid"
COMMITTER_NOM = "Pulsar Committer"
COMMITTER_MAIL = "pulsar.committer@example.invalid"
ETAPES = ("sommet", "base", "diff", "historique", "fichiers", "main", "intersection", "extrait", "change", "range-diff", "arbre", "outil")
CHAMPS_DANS_L_ORDRE = ("cle", "branche", "arbre", "sommet", "empreinte_index", "ancien", "ancienne_base", "base", "main", "date", "outil",
                       "outil_modifie", "change", "commits", "fichiers", "fichiers_main", "fichiers_communs", "identites_retirees")


def outil():
    """Le module de l'outil, importé dans le processus du test ; ImportError tant que l'outil n'existe pas (rouge)."""
    if str(OUTILS) not in sys.path:
        sys.path.insert(0, str(OUTILS))
    return importlib.import_module("dossier_revue")


def env_propre(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_LAB_", "GIT_", "PYTHON"))}
    env.update({"GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": SENTINELLE_NOM, "GIT_AUTHOR_EMAIL": SENTINELLE_MAIL,
                "GIT_COMMITTER_NAME": SENTINELLE_NOM, "GIT_COMMITTER_EMAIL": SENTINELLE_MAIL})
    env.update(extra or {})
    return env


def git(cwd, *args, env=None, check=True):
    r = subprocess.run(["git", "-c", "core.quotePath=false", "-c", "commit.gpgsign=false", *args], cwd=str(cwd), capture_output=True, env=env or env_propre())
    if check and r.returncode != 0:
        raise AssertionError("git %s : %s" % (" ".join(args), r.stderr.decode("utf-8", "replace")))
    return r.stdout


def git_texte(cwd, *args, **kw):
    return git(cwd, *args, **kw).decode("utf-8")


class Lab:
    """Dépôt principal + dossier des brouillons ; `fixtures()` bâtit le scénario commun (branche, main qui avance, change sur main)."""

    def __init__(self, brouillons=True, copier_outil=True):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="dossier-revue-")))
        self.lab = self.tmp / "lab"
        self.espace = self.lab / "workspace"
        self.brouillons = self.lab / "brouillons"
        self.arbres = self.lab / "worktrees"
        (self.espace / "tools").mkdir(parents=True)
        self.arbres.mkdir()
        if brouillons:
            self.brouillons.mkdir()
        (self.tmp / "gitconfig").write_text("", encoding="utf-8")
        self.env = env_propre({"GIT_CONFIG_GLOBAL": str(self.tmp / "gitconfig")})
        if copier_outil:
            for nom in ("dossier_revue.py", "lab_paths.py"):
                if (OUTILS / nom).exists():
                    shutil.copy(OUTILS / nom, self.espace / "tools" / nom)
        if not (self.espace / "tools" / "lab_paths.py").exists():
            shutil.copy(OUTILS / "lab_paths.py", self.espace / "tools" / "lab_paths.py")
        self.git(self.espace, "init", "-q", "-b", "main")
        self.ecrire(self.espace, {"README.md": "base\n"})
        self.valider(self.espace, "commit de base")
        self.sortie = None

    def fermer(self):
        for racine, dossiers, _ in os.walk(self.tmp):
            for d in dossiers:
                try:
                    os.chmod(os.path.join(racine, d), 0o700)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, cwd, *args, **kw):
        return git(cwd, *args, env=self.env, **kw)

    def git_texte(self, cwd, *args, **kw):
        return self.git(cwd, *args, **kw).decode("utf-8")

    @staticmethod
    def ecrire(racine, fichiers):
        for nom, texte in fichiers.items():
            chemin = Path(racine) / nom
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(texte, encoding="utf-8")

    def valider(self, cwd, message, *, auteur=None):
        env = dict(self.env)
        if auteur:
            env.update({"GIT_AUTHOR_NAME": auteur[0], "GIT_AUTHOR_EMAIL": auteur[1], "GIT_COMMITTER_NAME": auteur[0], "GIT_COMMITTER_EMAIL": auteur[1]})
        git(cwd, "add", "-A", env=env)
        git(cwd, "commit", "-q", "-m", message, env=env)
        return self.git_texte(cwd, "rev-parse", "HEAD").strip()

    def valider_committer(self, cwd, message, committer):
        """Un commit dont le committer (nom, adresse) n'est pas l'auteur sentinelle."""
        env = dict(self.env)
        env.update({"GIT_COMMITTER_NAME": committer[0], "GIT_COMMITTER_EMAIL": committer[1]})
        git(cwd, "add", "-A", env=env)
        git(cwd, "commit", "-q", "-m", message, env=env)
        return self.git_texte(cwd, "rev-parse", "HEAD").strip()

    def arbre(self, branche, depuis="main"):
        """Un worktree lié nommé wt-<branche avec / remplacé par ->, branche créée depuis `depuis`."""
        dossier = self.arbres / ("wt-" + branche.replace("/", "-"))
        self.git(self.espace, "worktree", "add", "-q", "-b", branche, str(dossier), depuis)
        return dossier

    def fixtures(self):
        """Scénario commun. Sur main : un change (proposal, tasks, deux capacités, pas de design), common.txt. La branche feat/mychange-t2 (worktree)
        modifie common.txt et tasks.md, ajoute new.txt, fait une fusion ; puis main avance (common.txt, main-only.txt). Retourne un dict."""
        e = self.espace
        self.ecrire(e, {"common.txt": "un\ndeux\ntrois\n", "autre.txt": "x\n",
                        "openspec/changes/mychange/proposal.md": "# proposition\n", "openspec/changes/mychange/tasks.md": "- [ ] 1.1 tâche\n",
                        "openspec/changes/mychange/specs/cap-a/spec.md": "## ADDED A\n", "openspec/changes/mychange/specs/cap-b/spec.md": "## ADDED B\n"})
        self.valider(e, "scénario de départ")
        wt = self.arbre("feat/mychange-t2")
        self.ecrire(wt, {"common.txt": "un\ndeux\ntrois\n" + CONTENU_UNIQUE + "\n", "new.txt": "nouveau\n", "openspec/changes/mychange/tasks.md": "- [x] 1.1 tâche\n"})
        premier = self.valider(wt, "première étape de la branche\n\nCorps de la première étape, relu par " + SENTINELLE_NOM + " <" + SENTINELLE_MAIL + ">.",
                               auteur=(SENTINELLE_NOM, SENTINELLE_MAIL))
        self.git(wt, "checkout", "-q", "-b", "cote")
        self.ecrire(wt, {"cote.txt": "côté\n"})
        self.valider(wt, "ajout côté")
        self.git(wt, "checkout", "-q", "feat/mychange-t2")
        self.ecrire(wt, {"suite.txt": "suite\n"})
        self.valider(wt, "suite de la branche")
        self.git(wt, "merge", "-q", "--no-ff", "-m", "Joindre le cote", "cote")
        ancien = self.git_texte(wt, "rev-parse", "HEAD").strip()
        self.ecrire(e, {"common.txt": "zéro\nun\ndeux\ntrois\n", "main-only.txt": "seulement main\n"})
        sommet_main = self.valider(e, "main avance")
        return {"wt": wt, "branche": "feat/mychange-t2", "sommet": ancien, "premier": premier, "main": sommet_main,
                "base": self.git_texte(e, "merge-base", "main", "feat/mychange-t2").strip()}

    def lancer(self, *args, env=None, cwd=None, outil_chemin=None):
        """L'outil comme la session le lance : python3 -I sur la copie de l'espace de travail."""
        chemin = outil_chemin or (self.espace / "tools" / "dossier_revue.py")
        e = dict(self.env)
        e.update(env or {})
        r = subprocess.run([sys.executable, "-I", str(chemin), *[str(a) for a in args]], capture_output=True, text=True, cwd=str(cwd or self.tmp), env=e, timeout=120)
        return r

    def dossier(self, cle, nom):
        return self.brouillons / cle / nom

    def noms_du_dossier(self, dossier):
        return sorted(str(p.relative_to(dossier)) for p in Path(dossier).rglob("*") if p.is_file())

    def contenu_des_brouillons(self):
        """Tous les chemins relatifs (fichiers et dossiers) sous les brouillons : pour dire « rien n'a été écrit »."""
        if not self.brouillons.exists():
            return []
        return sorted(str(p.relative_to(self.brouillons)) for p in self.brouillons.rglob("*"))

    def unique_dossier(self, cle):
        sous = [p for p in (self.brouillons / cle).iterdir() if not p.name.startswith(".")]
        assert len(sous) == 1, sous
        return sous[0]

    def photo_du_depot(self, cwd):
        """Références, noms et nombre d'objets, octets et date de modification de l'index, configuration, HEAD : la photo de D2 « Git lu seulement »."""
        refs = self.git_texte(cwd, "for-each-ref", "--format=%(refname) %(objectname)")
        objets = self.git_texte(cwd, "cat-file", "--batch-all-objects", "--batch-check")
        commun = Path(self.git_texte(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        index = Path(self.git_texte(cwd, "rev-parse", "--path-format=absolute", "--git-path", "index").strip())
        photo = {"refs": refs, "objets": objets, "config": (commun / "config").read_bytes(), "head": self.git_texte(cwd, "rev-parse", "HEAD")}
        if index.exists():
            photo["index_octets"] = index.read_bytes()
            photo["index_mtime"] = index.stat().st_mtime_ns
        return photo


def champs(texte):
    """Les champs « nom : valeur » de index.md, dans l'ordre (liste de couples) ; la première ligne et le tableau sont écartés."""
    sortie = []
    for ligne in texte.splitlines()[1:]:
        m = re.match(r"^([a-z_]+) : (.*)$", ligne)
        if m:
            sortie.append((m.group(1), m.group(2)))
    return sortie


def champ(texte, nom):
    for n, v in champs(texte):
        if n == nom:
            return v
    return None


def tableau(texte):
    """Les lignes du tableau de index.md : {nom: (lignes, sha256)}."""
    rangees = {}
    for ligne in texte.splitlines():
        m = re.match(r"^\| (\S.*?) \| (\d+) \| ([0-9a-f]{64}) \|$", ligne)
        if m:
            rangees[m.group(1)] = (int(m.group(2)), m.group(3))
    return rangees


def sha(octets):
    return hashlib.sha256(octets).hexdigest()


def photo_arbre_de_fichiers(dossier):
    return {str(p.relative_to(dossier)): p.read_bytes() for p in Path(dossier).rglob("*") if p.is_file()}


def faux_git(lab, *, echec_au_appel=None, deplacer=None, motif=None, seulement_aide=True):
    """Un faux `git` en tête du PATH : il note chaque appel (fichier journal), délègue au vrai Git, et peut échouer (code 128, « fatal: injected failure »).

    Les appels de l'aide de l'outil (ceux qui portent `--no-pager` et `GIT_OPTIONAL_LOCKS=0`) sont seuls comptés quand `seulement_aide` est vrai : l'appel de
    `lab_paths` (rev-parse --git-common-dir) ne compte pas. `echec_au_appel` = n : le n-ième appel compté échoue. `motif` : un dict qui désigne un appel par sa
    sous-commande : `sub` (la sous-commande), `contient` (chaque texte est dans un argument), `egal` (chaque texte est un argument exact), `un_de` (au moins
    un de ces textes est dans un argument), `sans` (aucun de ces textes n'est dans un argument), `nieme` (le n-ième appel qui correspond, 1 par défaut) ; cet appel échoue.
    `deplacer` = (branche, worktree) : après le premier appel qui nomme la branche, il ajoute un commit à cette branche (une branche qui bouge pendant la lecture).
    Retourne (env, fichier_compteur) ; `journal(compteur)` lit tous les appels, `a_echoue(compteur)` dit si l'échec voulu a eu lieu."""
    bac = lab.tmp / "faux-bin"
    bac.mkdir(exist_ok=True)
    compteur = lab.tmp / "appels.txt"
    reel = shutil.which("git")
    script = bac / "git"
    script.write_text(
        "#!" + sys.executable + "\n"
        "import json, os, subprocess, sys\n"
        "cfg = json.loads(os.environ.get('FAUX_GIT_CFG', '{}'))\n"
        "compteur = cfg['compteur']\n"
        "args = sys.argv[1:]\n"
        "aide = '--no-pager' in args and os.environ.get('GIT_OPTIONAL_LOCKS') == '0'\n"
        "i, rest = 0, []\n"
        "while i < len(args):\n"
        "    if args[i] in ('-c', '-C'):\n"
        "        i += 2\n"
        "    elif args[i] == '--no-pager':\n"
        "        i += 1\n"
        "    else:\n"
        "        rest = args[i:]\n"
        "        break\n"
        "sub = rest[0] if rest else ''\n"
        "ra = rest[1:]\n"
        "with open(compteur + '.journal', 'a') as j:\n"
        "    j.write(json.dumps({'aide': aide, 'sub': sub, 'args': ra, 'cwd': os.getcwd()}) + '\\n')\n"
        "def lit(chemin):\n"
        "    return int(open(chemin).read()) if os.path.exists(chemin) else 0\n"
        "def correspond(m):\n"
        "    if m.get('sub') and sub != m['sub']:\n"
        "        return False\n"
        "    if any(not any(c in a for a in ra) for c in m.get('contient', [])):\n"
        "        return False\n"
        "    if any(e not in ra for e in m.get('egal', [])):\n"
        "        return False\n"
        "    if m.get('un_de') and not any(u in a for u in m['un_de'] for a in ra):\n"
        "        return False\n"
        "    return not any(s in a for s in m.get('sans', []) for a in ra)\n"
        "if aide or not cfg.get('seulement_aide', True):\n"
        "    n = lit(compteur) + 1\n"
        "    open(compteur, 'w').write(str(n))\n"
        "    echec = cfg.get('echec') == n\n"
        "    m = cfg.get('motif')\n"
        "    if m and not echec and not os.path.exists(compteur + '.echec') and correspond(m):\n"
        "        k = lit(compteur + '.motif') + 1\n"
        "        open(compteur + '.motif', 'w').write(str(k))\n"
        "        echec = k == m.get('nieme', 1)\n"
        "    if echec:\n"
        "        open(compteur + '.echec', 'w').write('1')\n"
        "        sys.stderr.write('fatal: injected failure\\n')\n"
        "        sys.exit(128)\n"
        "r = subprocess.run([cfg['reel']] + sys.argv[1:], capture_output=True)\n"
        "sys.stdout.buffer.write(r.stdout)\n"
        "sys.stderr.buffer.write(r.stderr)\n"
        "dep = cfg.get('deplacer')\n"
        "if dep and not os.path.exists(compteur + '.deplace') and any(dep[0] in a for a in sys.argv[1:]):\n"
        "    open(compteur + '.deplace', 'w').write('1')\n"
        "    open(os.path.join(dep[1], 'bouge.txt'), 'w').write('apres le premier appel\\n')\n"
        "    env = dict(os.environ)\n"
        "    subprocess.run([cfg['reel'], 'add', '-A'], cwd=dep[1], env=env, check=True, capture_output=True)\n"
        "    subprocess.run([cfg['reel'], 'commit', '-q', '-m', 'commit apres la resolution'], cwd=dep[1], env=env, check=True, capture_output=True)\n"
        "sys.exit(r.returncode)\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    cfg = {"compteur": str(compteur), "reel": reel, "seulement_aide": bool(seulement_aide)}
    if echec_au_appel:
        cfg["echec"] = echec_au_appel
    if motif:
        cfg["motif"] = motif
    if deplacer:
        cfg["deplacer"] = [deplacer[0], str(deplacer[1])]
    for suffixe in ("", ".deplace", ".journal", ".echec", ".motif"):
        reste = Path(str(compteur) + suffixe)
        if reste.exists():
            reste.unlink()
    return {"PATH": str(bac) + os.pathsep + os.environ.get("PATH", ""), "FAUX_GIT_CFG": json.dumps(cfg)}, compteur


def exiger_ecrit(cas, lab, r, objet, cle, sommet=None):
    """Le succès se lit sur le dossier écrit, pas sur le seul code 0 : sortie standard (ligne de succès, sommet), index.md présent, première ligne
    « objet » et « sommet » attendus. Un outil vide ou absent échoue ici. Retourne le dossier."""
    cas.assertEqual(r.returncode, 0, r.stderr)
    cas.assertIn("dossier de revue écrit : %s/dossier-" % cle, r.stdout)
    racine = lab.brouillons / cle
    cas.assertTrue(racine.is_dir(), lab.contenu_des_brouillons())
    if sommet:
        dossier = racine / ("dossier-" + sommet[:12])
        cas.assertIn("sommet : " + sommet, r.stdout)
    else:
        dossiers = sorted(p for p in racine.iterdir() if p.name.startswith("dossier-"))
        cas.assertEqual(len(dossiers), 1, dossiers)
        dossier = dossiers[0]
    cas.assertTrue((dossier / "index.md").is_file(), lab.contenu_des_brouillons())
    premiere = (dossier / "index.md").read_text(encoding="utf-8").splitlines()[0]
    if sommet:
        cas.assertEqual(premiere, "dossier de revue : format=1 ; objet=%s ; sommet=%s" % (objet, sommet))
    else:
        cas.assertTrue(premiere.startswith("dossier de revue : format=1 ; objet=%s ; sommet=" % objet), premiere)
    return dossier


def journal(compteur):
    """Tous les appels notés par le faux git (liste de dicts : aide, sub, args, cwd) ; vide si aucun appel."""
    chemin = Path(str(compteur) + ".journal")
    if not chemin.exists():
        return []
    return [json.loads(l) for l in chemin.read_text(encoding="utf-8").splitlines() if l.strip()]


def a_echoue(compteur):
    """Vrai si l'échec voulu (au n-ième appel ou par motif) a bien eu lieu."""
    return Path(str(compteur) + ".echec").exists()
