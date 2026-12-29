#!/usr/bin/env python3
"""Le relais de session : une session dont le contexte approche de sa limite termine le point en cours, écrit un relais comme filet, puis continue.
Le compactage automatique de la session suit. Le relais n'est repris que si l'utilisateur ouvre une session neuve (ligne fixe « reprends le relais »).

    python3 -I tools/relais_session.py rappel --hook            crochet UserPromptSubmit et PostToolUse : rappel au-delà du seuil
    python3 -I tools/relais_session.py ecrire --notes <fichier>  écrit le relais depuis les notes de la session (quatre sections)
    python3 -I tools/relais_session.py reprendre [--hook]        dit le dernier relais non lu (le mode crochet, SessionStart, ne le marque pas lu)

Réglages : hooks/session_relay.json, à côté de l'outil (liens de l'outil suivis), écrit par le projet :
    {"folder": "<dossier sous le dossier du lab>", "time_zone": "<fuseau>"}
`folder` : des noms de lettres sans accent, chiffres, `_`, `-` et `.` (jamais en tête), séparés par `/`, hors du dossier de contenu (liens résolus) ;
`time_zone` : lettres sans accent, chiffres, `_`, `-`, `+` et `/` ; un fuseau que la machine ne sait pas charger donne l'heure locale. `ecrire` et
`reprendre` les lisent avant toute écriture ; un refus donne « relais : réglages refusés (session_relay.json) : <raison> » et le code 78
(avec --hook : rien, code 0). `rappel` ne les lit pas.

Rappel : l'entrée standard est le JSON du crochet (session_id, hook_event_name ; un agent_id : rien). Le pourcentage de contexte est lu dans
<dossier de données>/sessions/contexte-<session> (un entier de 0 à 100, écrit par la ligne d'état) et comparé au seuil du fichier
<dossier de données>/sessions/seuil (entier de 1 à 99 ; absent ou invalide : 80). Au seuil ou au-delà : à chaque message (UserPromptSubmit),
une seule fois par session après un appel d'outil (PostToolUse, repère sessions/rappel-<session>) ; la ligne est donnée en JSON additionalContext.
Sinon, fichier illisible, identifiant de session hors de [A-Za-z0-9_-]{1,128}, entrée illisible : rien. Le mode crochet sort toujours en 0 et ne bloque jamais.

Écrire : les notes tiennent les sections « ## Travail en cours », « ## File », « ## Questions en attente », « ## Prochaine étape » ; une section absente :
code 2 « relais refusé : section absente : <titre> ». Le relais est <dossier du lab>/<folder>/<AAAA-MM-JJ-HHMM>.md (heure du fuseau réglé ; -2, -3… quand
le nom existe, jamais d'écrasement) : titre daté, section « ## Worktrees » (git worktree list de l'espace de travail), puis les notes. Écriture
impossible : code 4, aucun fichier à moitié écrit (fichier temporaire lié puis retiré). Dossiers du lab inconnus : code 78. `ecrire` et `reprendre`
retirent les fichiers de <dossier de données>/sessions/ vieux de plus de sept jours (jamais `seuil`).

Reprendre : « relais à reprendre : <chemin> » pour le relais le plus récent absent de <folder>/lus.txt, qu'il y ajoute, code 0 ; sinon « aucun relais à
reprendre », code 1. Avec --hook : la même ligne ou rien, rien de marqué, toujours 0.

Variable pour les tests : SESSION_RELAY_CLOCK (date et heure du fuseau réglé, AAAA-MM-JJTHH:MM:SS) fixe l'heure du nom du relais. Bibliothèque standard
seule, aucun bloc de script uv : le crochet lance python3 -I, jamais uv. Python 3.9 suffit. Remplace : la nouvelle session ouverte à la main avec un
contexte reconstruit de mémoire. Retrait : avec le relais.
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
SETTINGS_NAME = "session_relay.json"
SETTINGS_PATTERNS = {
    "folder": re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*"),
    "time_zone": re.compile(r"[A-Za-z0-9_+/-]+"),
}


class SettingsRefused(Exception):
    """The settings file is missing or wrong; the text is the reason shown."""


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


def lab_folders():
    """(data folder, lab folder, content folder); LabPathsError when the content folder is not found."""
    lp = _lab_paths()
    content = lp.content_root()
    return lp.data_folder(), lp.lab_folder(content), content


def _without_duplicates(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise SettingsRefused(f"clé en double {key}")
        values[key] = value
    return values


def read_settings(lab: Path, content: Path) -> dict:
    """The accepted settings, read at one fixed place beside the tool; SettingsRefused otherwise."""
    path = Path(__file__).resolve().parent / "hooks" / SETTINGS_NAME
    if path.is_symlink():
        raise SettingsRefused("lien")
    try:
        values = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_without_duplicates)
    except FileNotFoundError:
        raise SettingsRefused("absent") from None
    except (OSError, ValueError, RecursionError):
        raise SettingsRefused("illisible") from None
    if not isinstance(values, dict):
        raise SettingsRefused("illisible")
    for key in SETTINGS_PATTERNS:
        if key not in values:
            raise SettingsRefused(f"réglage {key} absent")
    for key in values:
        if key not in SETTINGS_PATTERNS:
            raise SettingsRefused(f"réglage {key} inconnu")
    for key, pattern in SETTINGS_PATTERNS.items():
        if not isinstance(values[key], str) or not pattern.fullmatch(values[key]):
            raise SettingsRefused(f"réglage {key} inattendu")
    folder, inside = Path(os.path.realpath(lab / values["folder"])), Path(os.path.realpath(content))
    if folder == inside or inside in folder.parents:
        raise SettingsRefused("réglage folder inattendu")
    return values


def _refusal_line(reason) -> str:
    return f"relais : réglages refusés ({SETTINGS_NAME}) : {reason}"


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
    except (Exception, SystemExit):   # un crochet n'informe jamais au prix d'une panne : rien, code 0
        pass
    return 0


# --- ecrire -----------------------------------------------------------------------------------------------------------------------------

def _now_in(time_zone: str) -> datetime:
    wanted = os.environ.get("SESSION_RELAY_CLOCK")
    if wanted:
        return datetime.strptime(wanted, FORMAT_HEURE)
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(time_zone)).replace(tzinfo=None)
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
        donnees, lab, espace = lab_folders()
    except Exception:
        print("relais : dossiers du lab introuvables")
        return EXIT_CONFIG, None, None
    try:
        settings = read_settings(lab, espace)
    except SettingsRefused as refused:
        print(_refusal_line(refused))
        return EXIT_CONFIG, None, None
    dossier = lab / settings["folder"]
    nettoyer(donnees / "sessions")
    maintenant = _now_in(settings["time_zone"])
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
        donnees, lab, content = lab_folders()
        dossier = lab / read_settings(lab, content)["folder"]
    except SettingsRefused as refused:
        if not hook:
            print(_refusal_line(refused))
        return 0 if hook else EXIT_CONFIG
    except SystemExit:
        if not hook:
            raise
        return 0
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