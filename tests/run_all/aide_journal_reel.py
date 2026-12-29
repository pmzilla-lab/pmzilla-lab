"""
Aide des tests du lanceur : aucun test de test_run_all.py n'écrit dans le vrai dossier du journal du compte (macOS).

Chaque processus lancé par ces tests passe par lancer_sous_profil : sous macOS, sandbox-exec avec le profil journal_reel.sb refuse toute écriture
sous le dossier du journal réel (liens physiques compris), hérité par les descendants. Le canari prouve le profil actif avant le premier test ;
verdict_garde juge l'empreinte du journal en fin de module. Ailleurs, le lancement est inchangé (le choix se fait par sys.platform seul).
"""
import inspect
import os
import pwd
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROFIL = Path(__file__).resolve().parent / "journal_reel.sb"
SANDBOX_EXEC = "/usr/bin/sandbox-exec"
LIGNE_PANNE = "run_all : journaux de session non écrits (écriture impossible)"
INFORMATION = "run_all (information) : journal de session du compte modifié pendant la suite par un autre lancement"
PREFIXE_CANARI = "run_all : profil du journal réel inactif : "


def chemin_journal_reel():
    """Le seul calcul du dossier du journal réel du compte : le répertoire de pwd (jamais HOME), résolu (le profil compare des chemins résolus)."""
    return os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir + "/.pmzilla-lab/journal")


def _identifiant_du_test():
    for cadre in inspect.stack():
        moi = cadre.frame.f_locals.get("self")
        if isinstance(moi, unittest.TestCase):
            return moi.id()
    return "inconnu"


def _lanceur_avec_faux_home(argv):
    """Vrai si la commande lance un lanceur .sh existant dont aucun ne lit le home du compte (getpwuid) : copie de test, faux home."""
    scripts = [a for a in argv if isinstance(a, (str, os.PathLike)) and str(a).endswith(".sh") and os.path.isfile(a)]
    if not scripts:
        return False
    for s in scripts:
        try:
            if "getpwuid($<)" in Path(s).read_text(errors="replace"):
                return False
        except OSError:
            return False
    return True


def _lire_tentative(argv, resultat):
    morceaux = []
    for flux in (resultat.stdout, resultat.stderr):
        if isinstance(flux, bytes):
            flux = flux.decode(errors="replace")
        morceaux.append(flux or "")
    if any(LIGNE_PANNE in m for m in morceaux) and not _lanceur_avec_faux_home(argv):
        raise AssertionError("run_all : écriture tentée dans le journal réel : " + _identifiant_du_test())


def lancer_sous_profil(argv, *, popen=False, journal=None, binaire=None, profil=None, systeme=None, **options):
    """Lance argv ; sous macOS derrière sandbox-exec et le profil du journal réel (exec : le fils garde le pid). Seule la plateforme décide."""
    argv = list(argv)
    if (systeme or sys.platform) == "darwin":
        commande = [binaire or SANDBOX_EXEC, "-f", str(profil or PROFIL), "-D", "JOURNAL=" + str(journal or chemin_journal_reel()), *argv]
    else:
        commande = argv
    if popen:
        return subprocess.Popen(commande, **options)
    resultat = subprocess.run(commande, **options)
    if options.get("capture_output") or options.get("stdout") == subprocess.PIPE:
        _lire_tentative(argv, resultat)
    return resultat


def canari_du_profil(*, binaire=None, profil=None, systeme=None, dossiers=None):
    """Prouve le profil actif avant le premier test (macOS) : écriture refusée dans A, y compris par lien physique, permise dans B."""
    if (systeme or sys.platform) != "darwin":
        return
    if dossiers is None:
        with tempfile.TemporaryDirectory() as ta, tempfile.TemporaryDirectory() as tb:
            return canari_du_profil(binaire=binaire, profil=profil, systeme=systeme, dossiers=(os.path.realpath(ta), os.path.realpath(tb)))
    a, b = (str(Path(d)) for d in dossiers)
    if not os.path.isfile(binaire or SANDBOX_EXEC):
        raise AssertionError(PREFIXE_CANARI + "sandbox-exec introuvable")
    Path(a, "cible").write_text("c")
    interne = ('{ printf x > %(a)s/canari; } 2>/dev/null || true; '
               '{ ln %(a)s/cible %(b)s/lien && printf y >> %(b)s/lien; } 2>/dev/null || true; '
               '{ printf x > %(b)s/canari; } 2>/dev/null || true; exit 0') % {"a": shlex.quote(a), "b": shlex.quote(b)}
    script = "/bin/bash -c " + shlex.quote(interne) + "; exit 0"
    r = lancer_sous_profil(["/bin/bash", "-c", script], journal=a, binaire=binaire, profil=profil, systeme="darwin",
                           capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(PREFIXE_CANARI + "sandbox-exec en échec (code %d)" % r.returncode)
    if Path(a, "canari").exists():
        raise AssertionError(PREFIXE_CANARI + "écriture permise dans le dossier refusé")
    if Path(a, "cible").read_text() != "c":
        raise AssertionError(PREFIXE_CANARI + "écriture permise par un lien physique")
    if not Path(b, "canari").exists():
        raise AssertionError(PREFIXE_CANARI + "écriture refusée hors du dossier refusé")


def empreinte_du_journal_reel():
    """((taille, date, inode, liens) du journal de session, noms des entrées de présence dont le pid est un ENFANT de ce module) ; None pour
    ce qui n'existe pas : stat et liste de noms seulement, jamais lu."""
    reel = Path(chemin_journal_reel())
    try:
        etat = (reel / "run-all-session.tsv").stat()
        session = (etat.st_size, etat.st_mtime_ns, etat.st_ino, etat.st_nlink)
    except OSError:
        session = None
    try:
        noms = [p.name for p in (reel / "run-all-presence").iterdir() if p.name.isdigit()]
    except OSError:
        noms = []
    enfants = []
    for nom in sorted(noms):
        parent = subprocess.run(["ps", "-o", "ppid=", "-p", nom], capture_output=True, text=True).stdout.strip()
        if parent == str(os.getpid()):
            enfants.append(nom)
    return (session, tuple(enfants))


def verdict_garde(avant, apres, systeme):
    """Juge l'empreinte du journal réel (design D5). Contrat : lève AssertionError (message de main) ; renvoie la ligne d'information à écrire
    sur stderr quand un autre lancement a réécrit le journal du compte (macOS, inode changé) ; renvoie None quand rien n'a changé.

    Cas, dans l'ordre : entrées de présence enfants différentes -> échec (toute plateforme) ; hors macOS toute autre différence -> échec ;
    macOS : journal présent avant et absent après, ou après avec liens différents de 1 ou différents d'avant, ou même inode avec taille ou
    date différentes -> échec ; inode différent, ou absent avant et présent après -> information, pas d'échec ; égal -> rien."""
    message = "le journal de session du vrai dossier de données a changé pendant la suite (avant %s, après %s)" % (avant, apres)
    if avant == apres:
        return None
    session_avant, presence_avant = avant
    session_apres, presence_apres = apres
    if presence_avant != presence_apres or systeme != "darwin":
        raise AssertionError(message)
    if session_avant is not None and session_apres is None:
        raise AssertionError(message)
    if session_apres is not None:
        if session_apres[3] != 1 or (session_avant is not None and session_apres[3] != session_avant[3]):
            raise AssertionError(message)
        if session_avant is not None and session_avant[2] == session_apres[2] and session_avant != session_apres:
            raise AssertionError(message)
    return INFORMATION
