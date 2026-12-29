"""Résolveur de l'interpréteur du projet (change guard-single-python, partie A, tâche 1.1) : tools/python_projet.sh.

Scénarios : « The resolver prints the absolute path of the project interpreter », « The resolver fails closed », « The resolver ignores the caller's interpreter
choices » (spec tooling-project-interpreter), design D1 et section Benches. Suite propre au Mac (le scénario « Mac workspace » lance le vrai résolveur et le vrai
gestionnaire Python du compte ; tests/suites_mac.txt).

    python3 -m unittest discover -s tests/python_projet -v

Forme des lignes littérales du résolveur (contrat posé par ce test, H-1 de la branche : le design dit « lignes littérales » sans en fixer la forme). Chacune des six lignes
suivantes est écrite une fois, seule sur sa ligne, au format NOM='valeurs séparées par des espaces', sans espace avant ; le banc les réécrit dans une COPIE PRIVÉE du
résolveur, jamais dans le dossier réel du compte, jamais par une variable :

    UNAME='/usr/bin/uname'
    UV_COMPTE='.local/bin/uv .cargo/bin/uv'                 chemins relatifs au dossier personnel du compte (lu dans la base des comptes)
    UV_SYSTEME='/opt/homebrew/bin/uv /usr/local/bin/uv'
    RACINES_COMPTE='workspace worktrees brouillons etapes'   noms relatifs au dossier du lab, jamais le nom du dossier du lab en littéral (garde tests/lab_paths)
    RACINES_SYSTEME='/tmp /private/tmp /private/var/folders'
    IMAGE_PYTHON='/usr/local/bin/python3'                   le lien de l'image de la CI (ci/Dockerfile)

Le dossier du lab est calculé par le résolveur depuis son propre emplacement : le parent du plus proche ancêtre de la racine du dépôt nommé « workspace » ou « worktrees »
(sans tel ancêtre, aucune racine du compte, la racine du dépôt seule reste refusée). Les racines refusées sont vérifiées par leur valeur résolue (classe RacinesCompteResolues).
La racine du dépôt qui porte le résolveur est toujours refusée en plus (jamais une ligne littérale). Aucun appel à Claude, au réseau, à la base ni à un conteneur.
"""
import os
import pwd
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(os.environ["PMZILLA_RACINE"]) if os.environ.get("PMZILLA_RACINE") else Path(__file__).resolve().parents[2]
RESOLVEUR = RACINE / "tools" / "python_projet.sh"
VERSION_PINEE = (RACINE / ".python-version").read_text(encoding="utf-8").splitlines()[0].strip()
MAJEUR_MINEUR = ".".join(VERSION_PINEE.split(".")[:2])
DECLAREES = ("UNAME", "UV_COMPTE", "UV_SYSTEME", "RACINES_COMPTE", "RACINES_SYSTEME", "IMAGE_PYTHON")
ATTENDUES_COMPTE = ("workspace", "worktrees", "brouillons", "etapes")   # relatives au dossier du lab (mêmes quatre racines qu'avant, D1 ; le préfixe du lab est calculé)
ATTENDUES_SYSTEME = ("/tmp", "/private/tmp", "/private/var/folders")   # Q1 : /private/var/folders ajoutée
EMPLACEMENTS_UV_ATTENDUS = (".local/bin/uv", ".cargo/bin/uv", "/opt/homebrew/bin/uv", "/usr/local/bin/uv")
PATH_REDUIT = "/usr/bin:/bin:/usr/sbin:/sbin"
MOTIF_LITTERAL = re.compile(r"([A-Z_]+)='([^']*)'")


def maison_du_compte() -> str:
    return pwd.getpwuid(os.getuid()).pw_dir


def lire_litterales(texte: str) -> dict:
    """{nom : [valeurs]} des lignes littérales déclarées ; chaque nom exactement une fois."""
    trouvees = {}
    for ligne in texte.split("\n"):
        m = MOTIF_LITTERAL.fullmatch(ligne)
        if m and m.group(1) in DECLAREES:
            if m.group(1) in trouvees:
                raise AssertionError(f"ligne littérale {m.group(1)} écrite deux fois")
            trouvees[m.group(1)] = m.group(2).split()
    manquantes = [n for n in DECLAREES if n not in trouvees]
    if manquantes:
        raise AssertionError("lignes littérales absentes ou mal formées : " + ", ".join(manquantes))
    return trouvees


def racines_ecart(texte: str) -> list:
    """Les écarts entre les racines refusées du texte donné et la liste du design D1 (vide : conforme)."""
    lues = lire_litterales(texte)
    ecarts = []
    if sorted(lues["RACINES_COMPTE"]) != sorted(ATTENDUES_COMPTE):
        ecarts.append(f"racines du compte : {lues['RACINES_COMPTE']}")
    if sorted(lues["RACINES_SYSTEME"]) != sorted(ATTENDUES_SYSTEME):
        ecarts.append(f"racines du système : {lues['RACINES_SYSTEME']}")
    return ecarts


def reecrire(texte: str, valeurs: dict) -> str:
    sortie, vus = [], set()
    for ligne in texte.split("\n"):
        m = MOTIF_LITTERAL.fullmatch(ligne)
        if m and m.group(1) in valeurs:
            sortie.append(f"{m.group(1)}='{' '.join(valeurs[m.group(1)])}'")
            vus.add(m.group(1))
        else:
            sortie.append(ligne)
    if vus != set(valeurs):
        raise AssertionError("ligne littérale à réécrire absente : " + ", ".join(sorted(set(valeurs) - vus)))
    return "\n".join(sortie)


def ecarts_de_copie(reel: str, copie: str) -> list:
    """Les lignes de la copie qui diffèrent du résolveur réel sans être une des lignes littérales déclarées (vide : conforme)."""
    avant, apres = reel.split("\n"), copie.split("\n")
    if len(avant) != len(apres):
        return [f"nombre de lignes : {len(avant)} puis {len(apres)}"]
    fautes = []
    for numero, (a, b) in enumerate(zip(avant, apres), 1):
        if a == b:
            continue
        ma, mb = MOTIF_LITTERAL.fullmatch(a), MOTIF_LITTERAL.fullmatch(b)
        if not (ma and mb and ma.group(1) == mb.group(1) and ma.group(1) in DECLAREES):
            fautes.append(f"ligne {numero} : {b!r}")
    return fautes


def ecrire(chemin: Path, texte: str, mode=0o755) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    chemin.chmod(mode)
    return chemin


def faux_interpreteur(chemin: Path, version=None, journal: Path = None, code=0, lignes=None) -> Path:
    """Un exécutable qui répond à la preuve d'identité avec la version donnée (défaut : major.minor épinglé) et note ses arguments."""
    version = MAJEUR_MINEUR if version is None else version
    note = f'printf "%s\n" "$*" >> "{journal}"\n' if journal else ""
    sortie = "".join(f'printf "%s\\n" "{ligne}"\n' for ligne in (lignes if lignes is not None else [version]))
    return ecrire(chemin, f"#!/bin/sh\n{note}{sortie}exit {code}\n")


def faux_uv(chemin: Path, sortie: str, journal: Path, code=0) -> Path:
    """Un gestionnaire qui note son dossier courant, ses arguments, son HOME et les variables de choix de l'interpréteur reçues, puis affiche sortie."""
    texte = ('#!/bin/sh\n{\n  printf "cwd=%s\\n" "$(/bin/pwd -P)"\n  printf "args=%s\\n" "$*"\n  printf "HOME=%s\\n" "$HOME"\n'
             '  /usr/bin/env | /usr/bin/grep -E "^(UV_|VIRTUAL_ENV|XDG_DATA_HOME|PYTHONPATH)" | /usr/bin/sort\n}' f' >> "{journal}"\n'
             f'printf "%s\\n" "{sortie}"\nexit {code}\n')
    return ecrire(chemin, texte)


class Banc:
    """Dépôt jetable (dossier « depot ») avec une COPIE PRIVÉE du résolveur dont seules les lignes littérales déclarées sont réécrites, des faux dans « faux » (hors du dépôt,
    dont la racine est refusée) et un dossier « refuse » que la copie déclare racine refusée à la place des racines du système (le dossier temporaire du banc ne l'est donc pas)."""

    def __init__(self, test: unittest.TestCase, version_pinee=None, place=None):
        self.base = Path(tempfile.mkdtemp(prefix="pmz-pp-")).resolve()
        test.addCleanup(shutil.rmtree, self.base, True)
        self.lab = self.base / "lab"
        # place : None (dépôt hors de toute disposition du lab), « workspace » ou « worktree » (dépôt à la place de l'espace de travail ou d'un worktree d'un faux lab)
        self.depot = {None: self.base / "depot", "workspace": self.lab / "workspace", "worktree": self.lab / "worktrees" / "wt",
                      "run": self.lab / "run", "run-sous": self.lab / "run" / "x", "copie": self.lab / "copie-epinglee"}[place]
        self.faux, self.refuse = self.base / "faux", self.base / "refuse"
        for d in (self.depot, self.faux, self.refuse):
            d.mkdir(parents=True)
        (self.depot / ".python-version").write_text((VERSION_PINEE if version_pinee is None else version_pinee) + "\n", encoding="utf-8")
        self.journal_uv, self.journal_interp = self.base / "journal-uv", self.base / "journal-interp"
        self.uv = self.faux / "uv"
        self.valeurs = {"UV_COMPTE": [".pmzilla-banc-absent/uv", ".pmzilla-banc-absent/uv2"], "UV_SYSTEME": [str(self.faux / "uv-absent"), str(self.uv)],
                        "RACINES_SYSTEME": [str(self.refuse)], "IMAGE_PYTHON": [str(self.faux / "python-image")]}
        self.reel = RESOLVEUR.read_text(encoding="utf-8")
        self.script = None
        self.interp = faux_interpreteur(self.faux / "python3.14", journal=self.journal_interp)

    def poser(self, **valeurs):
        self.valeurs.update(valeurs)
        self.script = None

    def ecrire_resolveur(self):
        copie = reecrire(self.reel, self.valeurs)
        ecarts = ecarts_de_copie(self.reel, copie)
        if ecarts:
            raise AssertionError("la copie du banc diffère du résolveur réel hors des lignes déclarées : " + "; ".join(ecarts))
        self.script = ecrire(self.depot / "tools" / "python_projet.sh", copie)
        return self.script

    def uv_donne(self, sortie=None, code=0):
        faux_uv(self.uv, str(self.interp) if sortie is None else sortie, self.journal_uv, code)

    def lancer(self, env=None, cwd=None):
        if self.script is None:
            self.ecrire_resolveur()
        environnement = {"PATH": PATH_REDUIT} if env is None else env
        return subprocess.run([str(self.script)], cwd=str(cwd or self.depot), env=environnement, capture_output=True, text=True, timeout=60)

    def journal(self, chemin: Path) -> str:
        return chemin.read_text(encoding="utf-8") if chemin.exists() else ""


def refuse(test, p):
    test.assertEqual(p.returncode, 1, f"code {p.returncode}, sortie {p.stdout!r}, erreur {p.stderr!r}")
    test.assertEqual(p.stdout, "", "la sortie standard doit rester vide")


class ResolveurExiste(unittest.TestCase):
    def test_le_resolveur_est_un_fichier_sh_executable(self):
        self.assertTrue(RESOLVEUR.is_file(), "tools/python_projet.sh absent")
        self.assertTrue(os.access(RESOLVEUR, os.X_OK))
        self.assertEqual(RESOLVEUR.read_text(encoding="utf-8").split("\n", 1)[0], "#!/bin/sh")

    def test_bit_executable_dans_l_index(self):
        """Scénario « Executable bit in the index »."""
        p = subprocess.run(["git", "-C", str(RACINE), "ls-files", "-s", "--", "tools/python_projet.sh"], capture_output=True, text=True)
        self.assertTrue(p.stdout.startswith("100755 "), f"index : {p.stdout!r} (attendu le mode 100755)")


class ResolveurReel(unittest.TestCase):
    """Le vrai résolveur, tel quel, sur le Mac."""

    @classmethod
    def uv_du_compte(cls):
        for relatif in (".local/bin/uv", ".cargo/bin/uv"):
            c = Path(maison_du_compte()) / relatif
            if c.exists():
                return str(c)
        for c in ("/opt/homebrew/bin/uv", "/usr/local/bin/uv"):
            if os.path.exists(c):
                return c
        raise AssertionError("aucun uv aux quatre emplacements connus (H-2 du design) : le scénario « Mac workspace » ne peut pas se jouer")

    def attendu(self):
        p = subprocess.run([self.uv_du_compte(), "python", "find"], cwd=str(RACINE), capture_output=True, text=True, timeout=60,
                           env={"PATH": PATH_REDUIT, "HOME": maison_du_compte()})
        self.assertEqual(p.returncode, 0, p.stderr)
        return os.path.realpath(p.stdout.strip())

    def lancer(self, env=None, cwd=None):
        return subprocess.run([str(RESOLVEUR)], cwd=str(cwd or RACINE), env={"PATH": PATH_REDUIT} if env is None else env, capture_output=True, text=True, timeout=60)

    def test_mac_workspace(self):
        p = self.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, self.attendu() + "\n"), p.stderr)
        self.assertTrue(os.path.isabs(p.stdout.strip()) and os.access(p.stdout.strip(), os.X_OK))

    def test_depuis_un_autre_dossier_courant(self):
        for cwd in ("/", "/usr"):
            with self.subTest(cwd=cwd):
                p = self.lancer(cwd=cwd)
                self.assertEqual((p.returncode, p.stdout), (0, self.attendu() + "\n"), p.stderr)

    def test_variables_de_l_appelant(self):
        """Scénario « Caller variables set »."""
        env = {"PATH": PATH_REDUIT, "UV_PYTHON": "/bin/true", "UV_PYTHON_INSTALL_DIR": "/tmp/pmz-x", "UV_PYTHON_PREFERENCE": "system", "VIRTUAL_ENV": "/tmp/pmz-venv",
               "XDG_DATA_HOME": "/tmp/pmz-xdg", "HOME": "/var/empty", "PYTHONPATH": "/tmp/pmz-pp", "PYTHONHOME": "/tmp/pmz-ph", "DEVELOPER_DIR": "/tmp/pmz-dev"}
        p = self.lancer(env=env)
        self.assertEqual((p.returncode, p.stdout), (0, self.attendu() + "\n"), p.stderr)

    def test_path_reduit_et_path_vide(self):
        """Scénario « Reduced PATH » : l'environnement minimal des enveloppes figées, puis un PATH sans aucun programme, puis aucun environnement."""
        attendu = self.attendu() + "\n"
        vide = tempfile.mkdtemp(prefix="pmz-pv-")
        self.addCleanup(shutil.rmtree, vide, True)
        for nom, env in (("minimal", {"PATH": PATH_REDUIT, "HOME": maison_du_compte()}), ("PATH vide", {"PATH": vide}), ("environnement vide", {})):
            with self.subTest(env=nom):
                p = self.lancer(env=env)
                self.assertEqual((p.returncode, p.stdout), (0, attendu), p.stderr)

    def faux_en_tete(self, noms):
        d = Path(tempfile.mkdtemp(prefix="pmz-fx-")).resolve()
        self.addCleanup(shutil.rmtree, d, True)
        journal = d / "lancements"
        for nom in noms:
            ecrire(d / nom, f'#!/bin/sh\necho "{nom}" >> "{journal}"\n' + ('echo Linux\n' if nom == "uname" else "echo /bin/false\n"))
        return d, journal

    def test_python3_substitue_sur_le_path(self):
        """Scénario « Substituted python3 on the PATH »."""
        attendu = self.attendu() + "\n"
        d, journal = self.faux_en_tete(["python3", "python", "python3.14"])
        p = self.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"})
        self.assertEqual((p.returncode, p.stdout), (0, attendu), p.stderr)
        self.assertFalse(journal.exists(), "un faux python du PATH a été lancé")

    def test_uv_substitue_sur_le_path(self):
        """Scénario « Substituted uv on the PATH »."""
        attendu = self.attendu() + "\n"
        d, journal = self.faux_en_tete(["uv"])
        p = self.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"})
        self.assertEqual((p.returncode, p.stdout), (0, attendu), p.stderr)
        self.assertFalse(journal.exists(), "le faux uv du PATH a été lancé")

    def test_faux_uname_sur_le_path(self):
        """Scénario « Fake uname on the PATH » : le faux, qui répond Linux, n'est jamais lancé."""
        attendu = self.attendu() + "\n"
        d, journal = self.faux_en_tete(["uname", "id", "env", "dirname", "pwd", "realpath"])
        p = self.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"})
        self.assertEqual((p.returncode, p.stdout), (0, attendu), p.stderr)
        self.assertFalse(journal.exists(), "un faux utilitaire du PATH a été lancé")


class ResolveurBanc(unittest.TestCase):
    """Les scénarios qui ont besoin d'un faux uv, d'un faux interpréteur ou d'une autre réponse du système : copie privée du résolveur."""

    def banc(self, **kw):
        return Banc(self, **kw)

    def test_chemin_nominal_et_uv_lance_depuis_la_racine_du_depot(self):
        b = self.banc()
        b.uv_donne()
        p = b.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)
        j = b.journal(b.journal_uv)
        self.assertIn(f"cwd={b.depot}\n", j)
        self.assertIn("args=python find\n", j)

    def test_worktree_la_racine_du_resolveur_pas_le_dossier_courant(self):
        """Scénario « Worktree »."""
        b = self.banc()
        b.uv_donne()
        ailleurs = b.base / "ailleurs"
        ailleurs.mkdir()
        p = b.lancer(cwd=ailleurs)
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)
        self.assertIn(f"cwd={b.depot}\n", b.journal(b.journal_uv))
        self.assertNotIn(f"cwd={ailleurs}\n", b.journal(b.journal_uv))

    def test_un_lien_de_venv_n_est_jamais_l_interpreteur(self):
        b = self.banc()
        lien = b.faux / "venv-python"
        lien.symlink_to(b.interp)
        b.uv_donne(sortie=str(lien))
        p = b.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)

    def test_un_emplacement_sans_uv_est_saute_le_suivant_sert(self):
        b = self.banc()
        b.uv_donne()
        p = b.lancer()   # le banc place un emplacement vide (uv-absent) avant le faux uv
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("uv-absent", p.stdout)

    def test_conteneur_ci(self):
        """Scénario « CI container » : uname répond Linux, l'interpréteur de l'image est donné, uv n'est pas demandé."""
        b = self.banc()
        ecrire(b.faux / "uname", "#!/bin/sh\necho Linux\n")
        reel = faux_interpreteur(b.faux / "interp-image", journal=b.journal_interp)
        (b.faux / "python-image").symlink_to(reel)
        b.poser(UNAME=[str(b.faux / "uname")])
        b.uv_donne()
        p = b.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, str(reel) + "\n"), p.stderr)
        self.assertEqual(b.journal(b.journal_uv), "", "uv ne doit pas être demandé dans le conteneur")

    def test_preuve_d_identite_lance_i_c(self):
        b = self.banc()
        b.uv_donne()
        self.assertEqual(b.lancer().returncode, 0)
        lignes = b.journal(b.journal_interp).splitlines()
        self.assertEqual(len(lignes), 1, lignes)
        self.assertTrue(lignes[0].startswith("-I -c "), lignes[0])

    # --- échec fermé -------------------------------------------------------------------------------------------------------------

    def test_uv_echoue(self):
        for nom, code, sortie in (("code 1", 1, None), ("code 3 avec un chemin valable", 3, None), ("code 0 sans rien", 0, "")):
            with self.subTest(cas=nom):
                b = self.banc()
                b.uv_donne(sortie=sortie, code=code)
                refuse(self, b.lancer())

    def test_aucun_emplacement_ne_porte_uv(self):
        b = self.banc()   # pas de faux uv écrit
        refuse(self, b.lancer())

    def test_emplacement_de_uv_pas_un_fichier_executable(self):
        for nom in ("fichier sans bit x", "dossier"):
            with self.subTest(cas=nom):
                b = self.banc()
                b.poser(UV_SYSTEME=[str(b.faux / "uv-premier"), str(b.uv)])
                b.uv_donne()   # le suivant est bon : il ne doit pas être essayé
                if nom == "dossier":
                    (b.faux / "uv-premier").mkdir()
                else:
                    ecrire(b.faux / "uv-premier", "#!/bin/sh\necho x\n", mode=0o644)
                refuse(self, b.lancer())
                self.assertEqual(b.journal(b.journal_uv), "", "le résolveur ne passe pas à l'emplacement suivant")

    def test_chemin_relatif(self):
        """Scénario « Relative path »."""
        for sortie in ("python3", "./faux/python3.14", "../faux/python3.14"):
            with self.subTest(sortie=sortie):
                b = self.banc()
                b.uv_donne(sortie=sortie)
                refuse(self, b.lancer())

    def test_fichier_absent(self):
        """Scénario « Missing file »."""
        b = self.banc()
        b.uv_donne(sortie=str(b.faux / "inexistant"))
        refuse(self, b.lancer())

    def test_pas_executable(self):
        """Scénario « Not executable »."""
        b = self.banc()
        sans_x = ecrire(b.faux / "python-sans-x", "#!/bin/sh\necho " + MAJEUR_MINEUR + "\n", mode=0o644)
        for nom, sortie in (("dossier", str(b.faux)), ("sans bit x", str(sans_x))):
            with self.subTest(cas=nom):
                b.uv_donne(sortie=sortie)
                refuse(self, b.lancer())

    def test_interpreteur_sous_une_racine_refusee(self):
        """Scénario « Interpreter under a refused root » : la racine du système réécrite, la racine du dépôt, et un lien qui y mène."""
        b = self.banc()
        sous_racine = faux_interpreteur(b.refuse / "bin" / "python3.14", journal=b.journal_interp)
        b.uv_donne(sortie=str(sous_racine))
        refuse(self, b.lancer())
        sous_depot = faux_interpreteur(b.depot / ".venv" / "bin" / "python3.14", journal=b.journal_interp)
        b.uv_donne(sortie=str(sous_depot))
        refuse(self, b.lancer())
        lien = b.faux / "lien-vers-refuse"
        lien.symlink_to(sous_racine)
        b.uv_donne(sortie=str(lien))
        refuse(self, b.lancer())
        self.assertEqual(b.journal(b.journal_interp), "", "un interpréteur refusé ne doit jamais être lancé pour la preuve d'identité")

    def test_executable_qui_n_est_pas_python(self):
        """Scénario « Non-Python executable »."""
        b = self.banc()
        b.uv_donne(sortie="/bin/true")
        refuse(self, b.lancer())

    def test_mauvaise_version(self):
        """Scénario « Wrong version »."""
        b = self.banc()
        autre = faux_interpreteur(b.faux / "python-autre", version="3.13")
        b.uv_donne(sortie=str(autre))
        refuse(self, b.lancer())

    def test_preuve_d_identite_stricte(self):
        for nom, kw in (("deux lignes", {"lignes": [MAJEUR_MINEUR, MAJEUR_MINEUR]}), ("sortie vide", {"lignes": []}), ("code non nul", {"code": 2}),
                        ("version complète", {"version": VERSION_PINEE + ".1"})):
            with self.subTest(cas=nom):
                b = self.banc()
                faux = faux_interpreteur(b.faux / "python-douteux", **kw)
                b.uv_donne(sortie=str(faux))
                refuse(self, b.lancer())

    def test_la_version_epinglee_se_lit_dans_le_depot_major_minor(self):
        b = self.banc(version_pinee="3.13.2")
        autre = faux_interpreteur(b.faux / "python-3-13", version="3.13")
        b.uv_donne(sortie=str(autre))
        p = b.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, str(autre) + "\n"), p.stderr)
        b2 = self.banc(version_pinee="3.13.2")
        b2.uv_donne()   # le faux interpréteur répond le major.minor épinglé du dépôt réel
        if MAJEUR_MINEUR != "3.13":
            refuse(self, b2.lancer())

    def test_version_epinglee_absente_ou_vide_jamais_lue_chez_l_appelant(self):
        """Argus P1 : l'appelant exporte « epinglee » ; sans .python-version lisible, le résolveur refuse (échec fermé)."""
        for nom in ("absent", "vide"):
            with self.subTest(cas=nom):
                b = self.banc()
                if nom == "absent":
                    (b.depot / ".python-version").unlink()
                else:
                    (b.depot / ".python-version").write_text("", encoding="utf-8")
                b.uv_donne()
                refuse(self, b.lancer(env={"PATH": PATH_REDUIT, "epinglee": MAJEUR_MINEUR}))

    def test_uv_sous_une_racine_refusee(self):
        """Scénario « uv under a refused root » : le premier emplacement qui porte uv est un lien qui résout sous une racine refusée ; il n'est jamais lancé."""
        b = self.banc()
        reel = faux_uv(b.refuse / "bin" / "uv", str(b.interp), b.journal_uv)
        (b.faux / "uv-lien").symlink_to(reel)
        b.poser(UV_SYSTEME=[str(b.faux / "uv-lien"), str(b.uv)])
        b.uv_donne()   # le suivant est bon : jamais essayé
        refuse(self, b.lancer())
        self.assertEqual(b.journal(b.journal_uv), "", "le gestionnaire sous une racine refusée a été lancé")

    # --- l'appelant ne choisit rien -------------------------------------------------------------------------------------------------

    def test_variables_de_l_appelant_retirees_pour_uv_et_home_du_compte(self):
        b = self.banc()
        b.uv_donne()
        env = {"PATH": PATH_REDUIT, "UV_PYTHON": "/bin/true", "UV_PYTHON_INSTALL_DIR": "/tmp/pmz-x", "UV_PYTHON_PREFERENCE": "system", "VIRTUAL_ENV": "/tmp/pmz-venv",
               "XDG_DATA_HOME": "/tmp/pmz-xdg", "HOME": "/var/empty/pmz-autre", "PYTHONPATH": "/tmp/pmz-pp"}
        p = b.lancer(env=env)
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)
        j = b.journal(b.journal_uv)
        for nom in ("UV_PYTHON=", "UV_PYTHON_INSTALL_DIR=", "UV_PYTHON_PREFERENCE=", "VIRTUAL_ENV=", "XDG_DATA_HOME="):
            self.assertNotIn("\n" + nom, "\n" + j, f"{nom} transmise à uv")
        homes = [l[5:] for l in j.splitlines() if l.startswith("HOME=")]
        self.assertEqual([os.path.realpath(h) for h in homes], [os.path.realpath(maison_du_compte())], "HOME de uv : le dossier du compte, jamais celui de l'appelant")

    def test_python3_et_uv_du_path_jamais_lances(self):
        b = self.banc()
        b.uv_donne()
        d = b.base / "path-faux"
        journal = b.base / "lancements-path"
        for nom in ("python3", "python", "uv", "python3.14"):
            ecrire(d / nom, f'#!/bin/sh\necho "{nom}" >> "{journal}"\necho /bin/false\n')
        p = b.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"})
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)
        self.assertFalse(journal.exists())

    def test_sans_uv_connu_un_uv_du_path_ne_sauve_rien(self):
        b = self.banc()   # aucun uv aux emplacements du banc
        d = b.base / "path-uv"
        journal = b.base / "lancements-path-uv"
        ecrire(d / "uv", f'#!/bin/sh\necho uv >> "{journal}"\necho "{b.interp}"\n')
        refuse(self, b.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"}))
        self.assertFalse(journal.exists())

    def test_faux_uname_du_path_jamais_lance(self):
        b = self.banc()
        b.uv_donne()
        d = b.base / "path-uname"
        journal = b.base / "lancements-uname"
        ecrire(d / "uname", f'#!/bin/sh\necho uname >> "{journal}"\necho Linux\n')
        p = b.lancer(env={"PATH": f"{d}:{PATH_REDUIT}"})
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)
        self.assertFalse(journal.exists())


class RacinesCompteResolues(unittest.TestCase):
    """Les racines du compte refusées, vérifiées par leur valeur résolue : le dossier du lab est calculé par le résolveur depuis son emplacement (aucun littéral du nom du lab)."""

    def interprete_sous(self, b, chemin: Path):
        faux_interpreteur(chemin)
        b.uv_donne(sortie=str(chemin))
        return b.lancer()

    def test_chaque_racine_du_lab_est_refusee_depuis_l_espace_de_travail_et_depuis_un_worktree(self):
        for place in ("workspace", "worktree"):
            for nom in ATTENDUES_COMPTE:
                with self.subTest(place=place, racine=nom):
                    b = Banc(self, place=place)
                    refuse(self, self.interprete_sous(b, b.lab / nom / "sous" / "python3.14"))

    def test_chaque_racine_du_lab_est_refusee_depuis_l_arbre_d_execution_et_depuis_la_copie_epinglee(self):
        for place in ("run", "run-sous", "copie"):
            for nom in ATTENDUES_COMPTE:
                with self.subTest(place=place, racine=nom):
                    b = Banc(self, place=place)
                    refuse(self, self.interprete_sous(b, b.lab / nom / "sous" / "python3.14"))

    def test_un_interpreteur_hors_des_racines_du_lab_reste_admis(self):
        for place in ("workspace", "worktree"):
            with self.subTest(place=place):
                b = Banc(self, place=place)
                (b.lab / "autre").mkdir()
                p = self.interprete_sous(b, b.lab / "autre" / "python3.14")
                self.assertEqual((p.returncode, p.stdout), (0, str(b.lab / "autre" / "python3.14") + "\n"), p.stderr)

    def test_un_depot_hors_disposition_n_ajoute_aucune_racine_du_compte(self):
        b = Banc(self)
        b.uv_donne()
        p = b.lancer()
        self.assertEqual((p.returncode, p.stdout), (0, str(b.interp) + "\n"), p.stderr)


class ResolveurLu(unittest.TestCase):
    """Le texte du vrai tools/python_projet.sh, jamais une copie de banc (N1 de la revue d'Argus, tour 2)."""

    def test_racines_refusees_du_vrai_resolveur(self):
        """Scénario « Refused roots of the real resolver »."""
        self.assertEqual(racines_ecart(RESOLVEUR.read_text(encoding="utf-8")), [])

    def test_le_banc_echoue_quand_une_racine_manque_ou_s_ajoute(self):
        texte = RESOLVEUR.read_text(encoding="utf-8")
        self.assertEqual(racines_ecart(texte), [])
        for retiree in ATTENDUES_SYSTEME:
            with self.subTest(retiree=retiree):
                mutee = reecrire(texte, {"RACINES_SYSTEME": [r for r in ATTENDUES_SYSTEME if r != retiree]})
                self.assertNotEqual(racines_ecart(mutee), [])
        for retiree in ATTENDUES_COMPTE:
            with self.subTest(retiree=retiree):
                mutee = reecrire(texte, {"RACINES_COMPTE": [r for r in ATTENDUES_COMPTE if r != retiree]})
                self.assertNotEqual(racines_ecart(mutee), [])
        self.assertNotEqual(racines_ecart(reecrire(texte, {"RACINES_SYSTEME": list(ATTENDUES_SYSTEME) + ["/var/tmp"]})), [])

    def test_emplacements_de_uv_et_utilitaires_litteraux(self):
        lues = lire_litterales(RESOLVEUR.read_text(encoding="utf-8"))
        self.assertEqual(lues["UV_COMPTE"] + lues["UV_SYSTEME"], list(EMPLACEMENTS_UV_ATTENDUS), "ordre et liste fermée de la décision DN1")
        self.assertEqual(lues["UNAME"], ["/usr/bin/uname"])
        self.assertEqual(lues["IMAGE_PYTHON"], ["/usr/local/bin/python3"])

    def test_la_copie_du_banc_ne_differe_que_par_les_lignes_declarees(self):
        """Scénario « Bench copy rewrites only declared lines » : la copie du banc passe, une copie modifiée ailleurs échoue."""
        texte = RESOLVEUR.read_text(encoding="utf-8")
        copie = reecrire(texte, {"UV_SYSTEME": ["/x/uv"], "RACINES_SYSTEME": ["/x/refuse"], "UNAME": ["/x/uname"], "UV_COMPTE": [".x/uv"], "IMAGE_PYTHON": ["/x/py"]})
        self.assertEqual(ecarts_de_copie(texte, copie), [])
        lignes = texte.split("\n")
        numero = next(i for i, l in enumerate(lignes) if l.strip() and not MOTIF_LITTERAL.fullmatch(l))
        mutee = lignes[:]
        mutee[numero] = mutee[numero] + " #"
        self.assertNotEqual(ecarts_de_copie(texte, "\n".join(mutee)), [], f"ligne {numero + 1} modifiée sans être vue")
        self.assertNotEqual(ecarts_de_copie(texte, texte + "\nexec /bin/true"), [])

    def test_aucune_variable_de_l_appelant_n_est_lue(self):
        interdit = re.compile(r"\$\{?(HOME|PATH|TMPDIR|UV_(?!COMPTE\b|SYSTEME\b)[A-Z_]*|VIRTUAL_ENV|XDG_[A-Z_]*|PYTHON[A-Z_]*|DEVELOPER_DIR|RUN_ALL\w*|PMZILLA\w*|LAB\w*)\b")
        for numero, ligne in enumerate(RESOLVEUR.read_text(encoding="utf-8").split("\n"), 1):
            if ligne.lstrip().startswith("#"):
                continue
            self.assertIsNone(interdit.search(ligne), f"ligne {numero} : lit une variable de l'appelant : {ligne.strip()}")

    def test_aucun_python3_ni_relais_hors_commentaire(self):
        for numero, ligne in enumerate(RESOLVEUR.read_text(encoding="utf-8").split("\n"), 1):
            if ligne.lstrip().startswith("#") or ligne.startswith("IMAGE_PYTHON="):
                continue
            self.assertNotIn("python3", ligne, f"ligne {numero}")
            self.assertNotIn("CommandLineTools", ligne, f"ligne {numero}")

    def test_utilitaires_par_chemin_absolu(self):
        """S3 de la revue d'Argus : jamais un utilitaire externe par le PATH ; les six chemins du design D1 sont écrits."""
        texte = RESOLVEUR.read_text(encoding="utf-8")
        chemins = ("/usr/bin/uname", "/usr/bin/id", "/usr/bin/env", "/usr/bin/dirname", "/bin/pwd", "/bin/realpath")
        for chemin in chemins:
            self.assertIn(chemin, texte, chemin)
            self.assertTrue(os.path.exists(chemin), f"{chemin} absent sur ce système")
        for faux in ("/usr/bin/pwd", "/usr/bin/realpath"):
            self.assertNotIn(faux, texte, f"{faux} n'existe pas sur le Mac (N2 de la revue d'Argus, tour 2)")


if __name__ == "__main__":
    unittest.main()
