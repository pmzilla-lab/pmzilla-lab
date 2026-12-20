#!/usr/bin/env python3
"""PMZilla Lab : le relais de session (change reduire-gestes-auteur-session, D3 à D5 ; R-20261205-36 (7), R-20261205-45 G7, R-20261205-41 Q5).

Une session dont le contexte approche de sa limite termine le point en cours, écrit un relais comme filet, puis continue : le compactage automatique de la session suit. Le relais
n'est repris que si l'auteur ouvre une session neuve (ligne fixe « reprends le relais ») ; la relance automatique de la session est supprimée (décision de l'auteur du 13/12).

    python3 -I tools/relais_session.py rappel --hook            crochet UserPromptSubmit et PostToolUse : rappel au-delà du seuil
    python3 -I tools/relais_session.py ecrire --notes <fichier>  écrit le relais depuis les notes de la session (quatre sections)
    python3 -I tools/relais_session.py reprendre [--hook]        dit le dernier relais non lu (le mode crochet, SessionStart, ne le marque pas lu)

Rappel (D3) : l'entrée standard est le JSON du crochet (session_id, hook_event_name ; un agent_id : rien). Le pourcentage de contexte est lu dans
<dossier de données>/sessions/contexte-<session> (écrit par la ligne d'état de l'auteur, un entier de 0 à 100) et comparé au seuil du fichier
<dossier de données>/sessions/seuil (entier de 1 à 99 ; absent ou invalide : 80, R-20261207-48). Au seuil ou au-delà : à chaque message de l'auteur (UserPromptSubmit),
une seule fois par session après un appel d'outil (PostToolUse, repère sessions/rappel-<session>) ; la ligne est donnée en JSON additionalContext.
Sinon, fichier illisible, identifiant de session hors de [A-Za-z0-9_-]{1,128}, entrée illisible : rien. Le mode crochet sort toujours en 0 et ne bloque jamais.

Écrire (D4) : les notes tiennent les sections « ## Travail en cours », « ## File », « ## Questions en attente », « ## Prochaine étape » ; une section absente :
code 2 « relais refusé : section absente : <titre> ». Le relais est <dossier du lab>/brouillons/relais/<AAAA-MM-JJ-HHMM>.md (heure de Paris ; -2, -3… quand le nom
existe, jamais d'écrasement), hors de tout dépôt Git : titre daté, section « ## Worktrees » (git worktree list de l'espace de travail), puis les notes. Écriture impossible : code 4,
aucun fichier à moitié écrit (fichier temporaire lié puis retiré). Dossiers du lab inconnus : code 78. `ecrire` et `reprendre` retirent les fichiers de
<dossier de données>/sessions/ vieux de plus de sept jours (jamais `seuil`).

Reprendre (D5) : « relais à reprendre : <chemin> » pour le relais le plus récent absent de brouillons/relais/lus.txt, qu'il y ajoute, code 0 ; sinon « aucun relais à reprendre »,
code 1. Avec --hook : la même ligne ou rien, rien de marqué, toujours 0.

Variable pour les tests : PMZILLA_RELAIS_HORLOGE (date et heure de Paris, AAAA-MM-JJTHH:MM:SS) fixe l'heure du nom du relais. Bibliothèque standard seule, aucun bloc de script uv :
le crochet lance python3 -I, jamais uv. Python 3.9 suffit. Remplace : la nouvelle session ouverte à la main avec un contexte reconstruit de mémoire. Retrait : avec le relais.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SEUIL_DEFAUT = 80
LIGNE_FIXE = "reprends le relais"
SECTIONS = ("Travail en cours", "File", "Questions en attente", "Prochaine étape")
AGE_MAX = 7 * 86400
SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")
NOM_RELAIS = re.compile(r"(\d{4}-\d{2}-\d{2}-\d{4})(?:-(\d+))?\.md")
EXIT_CONFIG = 78
FORMAT_HEURE = "%Y-%m-%dT%H:%M:%S"


# --- Fonctions pures --------------------------------------------------------------------------------------------------------------------

def session_valide(valeur) -> bool:
    return isinstance(valeur, str) and SESSION.fullmatch(valeur) is not None


def ligne_rappel(pourcentage: int, seuil: int) -> str:
    return (f"relais : contexte à {pourcentage} % (seuil {seuil} %) : termine le point en cours, écris le relais comme filet (relais_session.py ecrire), "
            f"puis continue ton travail : le compactage automatique de la session suit ; ne t'arrête pas")


def decision_rappel(evenement, pourcentage, seuil: int, deja_rappele: bool) -> bool:
    """Vrai quand le rappel est donné : au seuil ou au-delà, à chaque message ; une seule fois par session après un appel d'outil."""
    if not isinstance(pourcentage, int) or isinstance(pourcentage, bool) or pourcentage < seuil:
        return False
    if evenement == "UserPromptSubmit":
        return True
    if evenement == "PostToolUse":
        return not deja_rappele
    return False


def sections_absentes(texte: str) -> list:
    titres = {ligne.rstrip() for ligne in texte.splitlines()}
    return [titre for titre in SECTIONS if f"## {titre}" not in titres]


def _cle_relais(nom: str):
    m = NOM_RELAIS.fullmatch(nom)
    return (m.group(1), int(m.group(2) or 1)) if m else None


def relais_a_reprendre(noms, lus):
    """Le plus récent des relais (noms AAAA-MM-JJ-HHMM[-n].md) absent de `lus`, ou None."""
    candidats = sorted((n for n in noms if _cle_relais(n) and n not in lus), key=_cle_relais, reverse=True)
    return candidats[0] if candidats else None


# --- Lectures et écritures --------------------------------------------------------------------------------------------------------------

def _lab_paths():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_paths
    return lab_paths


def dossier_donnees() -> Path:
    return _lab_paths().data_folder()


def dossiers_lab():
    """(dossier de données, dossier du relais, espace de travail) ; LabPathsError quand le dossier de contenu est introuvable."""
    lp = _lab_paths()
    contenu = lp.content_root()
    return lp.data_folder(), lp.lab_folder(contenu) / "brouillons" / "relais", contenu


def _entier_du_fichier(chemin: Path, bas: int, haut: int):
    try:
        texte = chemin.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    if not re.fullmatch(r"[0-9]{1,3}", texte):
        return None
    valeur = int(texte)
    return valeur if bas <= valeur <= haut else None


def seuil_lu(sessions: Path) -> int:
    valeur = _entier_du_fichier(sessions / "seuil", 1, 99)
    return SEUIL_DEFAUT if valeur is None else valeur


def nettoyer(sessions: Path, maintenant: float = None) -> None:
    """Retire les fichiers de sessions/ de plus de sept jours, jamais `seuil` ; toute erreur est ignorée ."""
    maintenant = time.time() if maintenant is None else maintenant
    try:
        for entree in sessions.iterdir():
            if entree.name != "seuil" and entree.is_file() and not entree.is_symlink() and maintenant - entree.stat().st_mtime > AGE_MAX:
                try:
                    entree.unlink()
                except OSError:
                    pass
    except OSError:
        pass


# --- rappel -----------------------------------------------------------------------------------------------------------------------------

def _sortie_json(evenement: str, ligne: str) -> None:
    donnees = json.dumps({"hookSpecificOutput": {"hookEventName": evenement, "additionalContext": ligne}}, ensure_ascii=False)
    sys.stdout.buffer.write((donnees + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def rappel(hook: bool, entree: str) -> int:
    try:
        donnees = json.loads(entree)
        if not isinstance(donnees, dict) or "agent_id" in donnees:   # un appel de sous-agent ne lance jamais de relais
            return 0
        sid, evenement = donnees.get("session_id"), donnees.get("hook_event_name")
        if not session_valide(sid) or evenement not in ("UserPromptSubmit", "PostToolUse"):
            return 0
        sessions = dossier_donnees() / "sessions"
        pourcentage = _entier_du_fichier(sessions / f"contexte-{sid}", 0, 100)
        seuil = seuil_lu(sessions)
        repere = sessions / f"rappel-{sid}"
        if not decision_rappel(evenement, pourcentage, seuil, repere.exists()):
            return 0
        if evenement == "PostToolUse":   # le repère se pose avant de parler : une seule fois, même si deux appels arrivent ensemble
            try:
                os.close(os.open(repere, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            except FileExistsError:
                return 0
        ligne = ligne_rappel(pourcentage, seuil)
        if hook:
            _sortie_json(evenement, ligne)
        else:
            print(ligne)
    except Exception:   # un crochet n'informe jamais au prix d'une panne : rien, code 0
        pass
    return 0


# --- ecrire -----------------------------------------------------------------------------------------------------------------------------

def _maintenant_paris(variable: str = "PMZILLA_RELAIS_HORLOGE") -> datetime:
    voulu = os.environ.get(variable)
    if voulu:
        return datetime.strptime(voulu, FORMAT_HEURE)
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None)
    except Exception:
        return datetime.now()


def _worktrees(espace: Path) -> list:
    try:
        r = subprocess.run(["git", "-C", str(espace), "worktree", "list", "--porcelain"], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ["- (liste illisible)"]
    if r.returncode != 0:
        return ["- (liste illisible)"]
    lignes, dossier, branche = [], None, "(tête détachée)"
    for ligne in r.stdout.splitlines() + [""]:
        if ligne.startswith("worktree "):
            dossier, branche = Path(ligne[9:]).name, "(tête détachée)"
        elif ligne.startswith("branch "):
            branche = ligne[7:].removeprefix("refs/heads/") if hasattr(str, "removeprefix") else ligne[7:].replace("refs/heads/", "", 1)
        elif not ligne and dossier:
            lignes.append(f"- {branche} : {dossier}")
            dossier = None
    return lignes or ["- (aucun)"]


def _ecrire_sans_ecraser(dossier: Path, base: str, texte: str) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    temporaire = dossier / f".{base}.{os.getpid()}.tmp"
    try:
        temporaire.write_text(texte, encoding="utf-8")
        n = 1
        while True:
            final = dossier / (f"{base}.md" if n == 1 else f"{base}-{n}.md")
            try:
                os.link(temporaire, final)   # échoue si le nom existe : jamais d'écrasement
                return final
            except FileExistsError:
                n += 1
    finally:
        try:
            temporaire.unlink()
        except OSError:
            pass


def _produire_relais(notes: str):
    """Écrit le relais des notes : (code, chemin du relais, dossier de données) ; le code 0 seul porte un chemin. Les refus et les pannes sont dits sur la sortie standard."""
    try:
        texte = Path(notes).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("relais refusé : notes illisibles")
        return 2, None, None
    manquantes = sections_absentes(texte)
    if manquantes:
        print(f"relais refusé : section absente : {manquantes[0]}")
        return 2, None, None
    try:
        donnees, dossier, espace = dossiers_lab()
    except Exception:
        print("relais : dossiers du lab introuvables")
        return EXIT_CONFIG, None, None
    nettoyer(donnees / "sessions")
    maintenant = _maintenant_paris()
    corps = (f"# Relais de session du {maintenant.strftime('%Y-%m-%d')} à {maintenant.strftime('%H:%M')}\n\n## Worktrees\n" + "\n".join(_worktrees(espace)) + "\n\n" + texte.strip() + "\n")
    try:
        final = _ecrire_sans_ecraser(dossier, maintenant.strftime("%Y-%m-%d-%H%M"), corps)
    except OSError:
        print("relais non écrit : écriture impossible")
        return 4, None, None
    print(f"relais écrit : {final}")
    return 0, final, donnees


def ecrire(notes: str) -> int:
    code, final, _ = _produire_relais(notes)
    if code == 0:
        print(f"ligne à coller dans une nouvelle session : {LIGNE_FIXE}")
    return code


# --- reprendre --------------------------------------------------------------------------------------------------------------------------

def reprendre(hook: bool) -> int:
    try:
        donnees, dossier, _ = dossiers_lab()
    except Exception:
        if not hook:
            print("relais : dossiers du lab introuvables")
        return 0 if hook else EXIT_CONFIG
    try:
        if not hook:
            nettoyer(donnees / "sessions")
        lus_chemin = dossier / "lus.txt"
        lus = set(lus_chemin.read_text(encoding="utf-8").split()) if lus_chemin.is_file() else set()
        noms = [p.name for p in dossier.iterdir()] if dossier.is_dir() else []
        choisi = relais_a_reprendre(noms, lus)
        if choisi is None:
            if not hook:
                print("aucun relais à reprendre")
            return 0 if hook else 1
        print(f"relais à reprendre : {dossier / choisi}")
        if not hook:
            with open(lus_chemin, "a", encoding="utf-8") as f:
                f.write(choisi + "\n")
        return 0
    except Exception:
        return 0 if hook else 4


USAGE = "usage : relais_session.py rappel --hook | ecrire --notes <fichier> | reprendre [--hook]"


def main(argv=None, entree=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(USAGE)
        return 2
    sous, reste = argv[0], argv[1:]
    if sous == "rappel" and reste in ([], ["--hook"]):
        if entree is None:
            try:
                entree = sys.stdin.buffer.read().decode("utf-8", "replace")
            except Exception:
                entree = ""
        return rappel(bool(reste), entree)
    if sous == "ecrire" and len(reste) == 2 and reste[0] == "--notes":
        return ecrire(reste[1])
    if sous == "reprendre" and reste in ([], ["--hook"]):
        return reprendre(bool(reste))
    print(USAGE)
    return 2


if __name__ == "__main__":
    sys.exit(main())
