# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2,<3", "pyyaml", "httpx", "numpy", "psycopg[binary]"]
# ///
"""
PMZilla Lab : résumé du matin (change morning-summary, R-50).

    uv run tools/morning_summary.py [--language fr|en] [--json] [--notify] [--failed-steps "<étapes>"]

Imprime un titre, puis la ligne de l'arrêt du train automatique (en tête, s'il y a lieu), puis une ligne par partie, dans cet ordre : la veille
du jour, les bilans dus, les travaux prêts de la file, le dernier contrôle du doctor, les quatre parties de mesure (fusions de la nuit, délai spec -> production sur 14 jours, gestes de l'auteur de la veille, bloc à coller),
les sources en erreur et les rappels dus, puis les copies figées en retard (s'il y a lieu). Des nombres et des dates seulement : jamais un titre d'article, un texte de problème, un titre de travail, un chemin,
un nom ni un secret ; seules exceptions, dans le Terminal et le JSON et jamais dans la notification : les noms des branches fusionnées et la commande du bloc à coller, comme la commande des copies figées
(change reduire-gestes-auteur-mesure, D4, R-20261205-47 Q1). Sans `--notify`, le script n'écrit rien : la session peut le lancer pour lire le résumé dans le Terminal.

Sources (chacune lue en lecture seule, jamais le réseau) :
  - la veille : le repère du passage du jour `veille-du-jour.json` (état « termine » ou « echoue », déclencheur « rattrapage ») et le
    décompte `veille-retenus.json` écrit par la liste à lire classée, retenu seulement s'il porte la date du repère ;
  - les bilans dus : la règle commune de tools/cases_store.py (`due_reviews`), sous le rôle de lecture seule, délai de connexion court ;
    sans auteur configuré, la ligne est omise et aucune connexion n'est ouverte ; si le mot de passe ne se lit pas (Trousseau fermé),
    la ligne dit « indisponible » ; si la base ne répond pas, « base injoignable » ;
  - la file : l'instantané du lecteur (tools/roadmap.py), compté comme le rappel de début de séance (Status Ready) ;
  - le doctor : `doctor-etat.json` (date du contrôle et nombre de problèmes) ;
  - les copies figées : la note `outils-figes-en-retard` (écrite par la fin d'un train quand les copies ne sont pas rafraîchies), signalée
    avec la commande exacte de rafraîchissement qu'elle contient dans la sortie texte et dans --json, seule exception à « jamais un chemin »
    (la notification, elle, porte une phrase sans chemin) ; rien quand la note est absente.
  - les trois parties de mesure (change reduire-gestes-auteur-mesure, D4) : lues par `mesures_auteur.bilan_matin` seul, pour la nuit qui suit la veille du jour, sans rattrapage ni écriture ;
    clés JSON `merges`, `delay`, `gestures` ; une source illisible dit `inconnu` sans changer le code de sortie ; la notification porte les trois lignes de comptes.
    Remplace : le comptage à la main de ces mesures. Retrait : avec le résumé du matin.
  - les rappels de cadence (retrait du tableau de bord, R-147, D4) : synthèse de veille, suivi des flux, miroir de Critic, une ligne chacun, seulement
    quand elle est due, après la ligne du doctor et avant celle des copies figées ; lus dans les NOMS et les dates de modification des fichiers
    seulement, jamais un contenu ni la série d'un rapport ; la clé JSON `reminders` n'existe que si un rappel est dû ;
  - les sources de veille en erreur (D5) : le compte `veille-sources-en-erreur.json` écrit par la collecte, lu seulement s'il porte la date du jour
    et un compte d'au moins un ; clé JSON `source_errors`. Aucun nom de source.
    Remplace : les blocs « À faire : cadence » et « sources en erreur » de la page retirée. Retrait : avec le résumé du matin.
Les dossiers viennent des réglages (PMZILLA_LAB_DATA, PMZILLA_LAB_WORKSPACE), jamais de l'emplacement du script ; PMZILLA_LAB_TODAY
(AAAA-MM-JJ) fixe le jour dans les tests, sinon c'est le jour d'Europe/Paris.

Notification : seulement avec `--notify` ET la variable PMZILLA_SUMMARY_NOTIFY=1 (posée par watch.sh), une fois par jour au plus
(`resume-du-matin.json`, écrit après une notification réussie), sauf si le marqueur `resume-du-matin-coupe` du dossier de données existe.
Le titre et le corps passent à osascript comme arguments, jamais dans le texte de son script.

Codes de sortie :
  0  résumé imprimé (notification envoyée si elle était demandée ; une partie inconnue ne change rien)
  1  notification demandée et permise, mais osascript a échoué
  2  erreur d'usage
  3  notification demandée et permise, mais déjà envoyée aujourd'hui
  4  notification demandée et permise, mais le résumé est coupé par le réglage local (le résumé est imprimé quand même)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_paths  # noqa: E402
import mesures_auteur  # noqa: E402
from messages import Messages, add_language_option  # noqa: E402
from mesures_auteur_messages import CATALOGS as CATALOGS_MESURES  # noqa: E402
from morning_summary_messages import CATALOGS as CATALOGS_RESUME  # noqa: E402

CATALOGS = {langue: {**CATALOGS_RESUME[langue], **CATALOGS_MESURES[langue]} for langue in CATALOGS_RESUME}   # les phrases des quatre parties de mesure sont celles de mesures_auteur_messages

FUSEAU = "Europe/Paris"
DELAI_BASE = 2            # secondes : le délai court du crochet de début de séance
VARIABLE_PLANIFIE = "PMZILLA_SUMMARY_NOTIFY"
MEMOIRE = "resume-du-matin.json"
INTERRUPTEUR = "resume-du-matin-coupe"
SCRIPT_OSASCRIPT = ("on run argv", "display notification (item 2 of argv) with title (item 1 of argv)", "end run")


class Injoignable(Exception):
    """La base des cas ne répond pas (le texte de l'erreur d'origine n'est jamais gardé)."""


class Indisponible(Exception):
    """Le mot de passe du rôle de lecture ne se lit pas (Trousseau fermé, par exemple)."""


def aujourdhui() -> dt.date:
    force = os.environ.get("PMZILLA_LAB_TODAY", "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", force):
        try:
            return dt.date.fromisoformat(force)
        except ValueError:
            pass
    return dt.datetime.now(ZoneInfo(FUSEAU)).date()


def dossier_donnees() -> Path:
    return Path(os.environ.get("PMZILLA_LAB_DATA") or "~/.pmzilla-lab").expanduser()


def dossier_contenu(code: Path | None = None) -> Path | None:
    """Dossier de contenu par le module partagé tools/lab_paths.py (R-77, D1) : PMZILLA_LAB_WORKSPACE s'il est posé, sinon le parent du
    dossier Git commun du dossier du code. None quand il est introuvable (variable sur un dossier absent, pas un dépôt Git, Git absent,
    délai) : le résumé ne s'arrête jamais (D7), la partie qui en a besoin est inconnue ; jamais le dossier du code en repli."""
    try:
        return lab_paths.content_root(os.environ, code)
    except lab_paths.LabPathsError:
        return None


def lire_objet(chemin: Path):
    """Objet JSON du fichier, ou None s'il manque, est illisible ou n'est pas un objet."""
    try:
        valeur = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return valeur if isinstance(valeur, dict) else None


# --- les quatre parties : un dictionnaire d'état, des nombres et des dates ------------------------------------------------------

def partie_veille(jour: dt.date, etapes: list[str]) -> dict:
    donnees = dossier_donnees()
    repere = lire_objet(donnees / "veille-du-jour.json")
    if repere is None or repere.get("date") != jour.isoformat() or repere.get("etat") not in ("termine", "echoue"):
        return {"state": "unknown"}
    if repere["etat"] == "echoue":
        return {"state": "failed", "failed_steps": etapes}
    retenus = lire_objet(donnees / "veille-retenus.json")
    compte = None
    if retenus is not None and retenus.get("date") == repere["date"] and isinstance(retenus.get("retained"), int) \
            and not isinstance(retenus.get("retained"), bool):
        compte = retenus["retained"]
    return {"state": "done", "catch_up": repere.get("declencheur") == "rattrapage", "retained": compte}


def bilans_de_la_base(auteur: str, jour: dt.date) -> list:
    """La vraie lecture : mot de passe (module db), connexion courte sous le rôle de lecture, règle commune des bilans dus."""
    import cases_store
    import db
    role = cases_store.ROLE_READ
    try:
        secret = db.lire_mot_de_passe(role=role)
    except (Exception, SystemExit):
        raise Indisponible() from None
    if not secret:
        raise Indisponible()
    try:
        connexion = db.connect(role=role, password=secret, dbname=os.environ.get(cases_store.DBNAME_VARIABLE) or None, timeout=DELAI_BASE)
    except (Exception, SystemExit):
        raise Injoignable() from None
    try:
        return cases_store.due_reviews(connexion, auteur, jour)
    except (Exception, SystemExit):
        raise Injoignable() from None
    finally:
        try:
            connexion.close()
        except (Exception, SystemExit):
            pass


def partie_bilans(jour: dt.date, bilans) -> dict:
    import cases_store
    contenu = dossier_contenu()
    if contenu is None:      # dossier de contenu introuvable : la partie est inconnue, sans arrêt (R-77, D7)
        return {"state": "content_unknown"}
    auteur = cases_store.resolve_author(contenu)
    if not auteur:
        return {"state": "no_author"}
    try:
        dus = bilans(auteur, jour)
    except Indisponible:
        return {"state": "unavailable"}
    except (Exception, SystemExit):      # Injoignable et toute autre erreur : jamais son texte
        return {"state": "unreachable"}
    return {"state": "ok", "due": len(dus), "decision_required": sum(1 for b in dus if b.get("decision_required"))}


def partie_file(jour: dt.date) -> dict:
    try:
        import roadmap
        cache = roadmap.lit_cache()
        if cache is None:
            return {"state": "no_cache"}
        fonctionnalites = roadmap.analyse_github(cache[0])[0]
        pretes = sum(1 for f in fonctionnalites if f["open"] and f["status"] == "Ready")
        date = str(cache[1])
    except Exception:
        return {"state": "no_cache"}
    return {"state": "ok", "ready": pretes, "cache_date": date if date != jour.isoformat() else None}


def parties_mesures(jour: dt.date, mesures) -> dict:
    """reduire-gestes-auteur-mesure (D4) : les trois parties (merges, delay, gestures) lues par `mesures_auteur.bilan_matin` seul, pour la nuit qui suit la veille de `jour`,
    sans rattrapage ni écriture. Une erreur inattendue rend les trois parties `unknown`, jamais un arrêt. Remplace : rien. Retrait : avec le résumé du matin."""
    veille = jour - dt.timedelta(days=1)
    try:
        bilan = (mesures or (lambda j: mesures_auteur.bilan_matin(j, rattraper=False)))(veille)
        return {k: bilan[k] for k in ("merges", "delay", "gestures")}
    except (Exception, SystemExit):
        return {"merges": {"state": "unknown"}, "delay": {"state": "unknown"}, "gestures": {"state": "unknown", "day": veille.isoformat()}}


def partie_doctor() -> dict:
    chemin = dossier_donnees() / "doctor-etat.json"
    if not chemin.exists():
        return {"state": "absent"}
    etat = lire_objet(chemin)
    try:
        date = dt.date.fromisoformat(str(etat["checked_at"])[:10]).isoformat()
        problemes = etat["counts"]["problem"]
        if not isinstance(problemes, int) or isinstance(problemes, bool):
            raise TypeError
    except (TypeError, KeyError, ValueError):
        return {"state": "unreadable"}
    return {"state": "problems" if problemes else "ok", "date": date, "problems": problemes}


# --- les rappels de cadence et le compte des sources en erreur (retrait du tableau de bord, R-147, design D4 et D5) -------------

SEUIL_ANCIENNETE_JOURS = 31
FICHIER_SOURCES_EN_ERREUR = "veille-sources-en-erreur.json"


def dates_des_noms(dossier: Path, motif: str, regex: str) -> list[dt.date]:
    """Dates écrites dans les NOMS des fichiers du dossier (jamais un contenu, jamais la partie série d'un nom)."""
    trouvees = []
    try:
        chemins = list(dossier.glob(motif)) if dossier.is_dir() else []
    except OSError:
        return []
    for chemin in chemins:
        m = re.search(regex, chemin.name)
        if m:
            try:
                trouvees.append(dt.date.fromisoformat(m.group(1)))
            except ValueError:
                pass
    return sorted(trouvees)


def rappel_synthese(jour: dt.date, contenu: Path) -> dict:
    """Synthèse de veille due : aucune ; ou le lundi avec une synthèse plus ancienne que le jour ; ou la dernière a plus de sept jours."""
    dates = dates_des_noms(contenu / "_bmad-output" / "pmzilla" / "veille", "synthese-*.md", r"synthese-(\d{4}-\d{2}-\d{2})")
    derniere = dates[-1] if dates else None
    due = derniere is None or (jour.weekday() == 0 and derniere < jour) or (jour - derniere).days > 7
    return {"kind": "digest", "due": due, "last": derniere.isoformat() if derniere else None}


def rappel_flux(jour: dt.date, contenu: Path) -> dict:
    """Suivi des flux dû : le dernier rapport (flux ou évolution) a plus de 31 jours ; aucun rapport : pas dû."""
    rapports = contenu / "Flux-Lab" / "rapports"
    dates = (dates_des_noms(rapports, "evolution-*.md", r"(\d{4}-\d{2}-\d{2})\.md$")
             + dates_des_noms(rapports, "flux-*.md", r"(\d{4}-\d{2}-\d{2})\.md$"))
    derniere = max(dates) if dates else None
    due = derniere is not None and (jour - derniere).days > SEUIL_ANCIENNETE_JOURS
    return {"kind": "flow", "due": due, "last": derniere.isoformat() if derniere else None}


def rappel_miroir(jour: dt.date, contenu: Path) -> dict:
    """Miroir de Critic dû : aucun miroir ; ou, dans les sept premiers jours du mois, le dernier (date de modification) a plus de 31 jours."""
    dossier = contenu / "_bmad-output" / "pmzilla" / "miroir"
    dates = []
    try:
        for chemin in (dossier.glob("miroir-*.md") if dossier.is_dir() else []):
            dates.append(dt.date.fromtimestamp(chemin.stat().st_mtime))
    except OSError:
        pass
    derniere = max(dates) if dates else None
    due = derniere is None or (jour.day <= 7 and (jour - derniere).days > SEUIL_ANCIENNETE_JOURS)
    return {"kind": "mirror", "due": due, "last": derniere.isoformat() if derniere else None}


def partie_rappels(jour: dt.date) -> list[dict]:
    """Les rappels dus, dans l'ordre veille, flux, miroir : une liste d'objets {kind, last}. Dossier de contenu introuvable : aucun rappel, sans arrêt.
    Remplace : le bloc « À faire : cadence » de la page retirée. Retrait : quand l'auteur abandonne une cadence (sa ligne part), ou avec le résumé."""
    contenu = dossier_contenu()
    if contenu is None:
        return []
    return [{"kind": r["kind"], "last": r["last"]} for r in (rappel_synthese(jour, contenu), rappel_flux(jour, contenu),
                                                              rappel_miroir(jour, contenu)) if r["due"]]


def partie_sources_en_erreur(jour: dt.date) -> dict:
    """Le compte écrit par la collecte (`veille-sources-en-erreur.json`), lu seulement s'il porte la date du jour et un compte d'au moins un.
    États : `errors` (count) ou `none`. Remplace : le tableau des sources en erreur de la page retirée. Retrait : avec le résumé du matin."""
    repere = lire_objet(dossier_donnees() / "veille-du-jour.json")      # D5 : la date du repère du passage du jour, comme le décompte des retenus
    objet = lire_objet(dossier_donnees() / FICHIER_SOURCES_EN_ERREUR)
    if repere is None or repere.get("date") != jour.isoformat() or objet is None or objet.get("date") != repere["date"]:
        return {"state": "none"}
    n = objet.get("count")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return {"state": "none"}
    return {"state": "errors", "count": n}


NOTE_FIGEES = "outils-figes-en-retard"


def partie_figees() -> dict:
    """R-20261110-03, -04 : la note du retard des copies figées (le sommet du train, un espace, la commande exacte à lancer par l'auteur).
    Absente : rien à dire. Illisible ou sans commande : l'état seul, jamais une trace.
    Remplace : rien. Retrait : avec le bac à sable (R-20261110-03, -04)."""
    chemin = dossier_donnees() / NOTE_FIGEES
    if not (chemin.exists() or chemin.is_symlink()):
        return {"state": "absent"}
    try:
        texte = chemin.read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return {"state": "unreadable"}
    commande = texte.partition(" ")[2].strip()
    if not commande or "\n" in commande:
        return {"state": "unreadable"}
    return {"state": "late", "command": commande}


def lignes(parties: dict, t: Messages, notification: bool = False) -> list[str]:
    """Les lignes du résumé. `notification` (R-20261110-04) : la ligne des copies figées en retard porte alors une phrase sans chemin (la commande exacte reste
    dans la sortie texte et dans --json). Remplace : rien. Retrait : avec le bac à sable."""
    sortie = []
    v = parties["watch"]
    if v["state"] == "done":
        base = t("watch_done", n=v["retained"]) if v["retained"] is not None else t("watch_done_no_triage")
        sortie.append(base + (t("catch_up") if v["catch_up"] else ""))
    elif v["state"] == "failed":
        etapes = v["failed_steps"]
        sortie.append(t("watch_failed", n=len(etapes), steps=", ".join(etapes)) if etapes else t("watch_failed_unknown"))
    else:
        sortie.append(t("watch_unknown"))
    b = parties["reviews"]
    if b["state"] == "ok":
        if not b["due"]:
            sortie.append(t("reviews_none"))
        elif b["decision_required"]:
            sortie.append(t("reviews_decision", n=b["due"], m=b["decision_required"]))
        else:
            sortie.append(t("reviews", n=b["due"]))
    elif b["state"] == "unreachable":
        sortie.append(t("reviews_unreachable"))
    elif b["state"] == "unavailable":
        sortie.append(t("reviews_unavailable"))
    elif b["state"] == "content_unknown":
        sortie.append(t("reviews_content_unknown"))
    f = parties["queue"]
    if f["state"] == "ok":
        sortie.append(t("queue_older", n=f["ready"], date=f["cache_date"]) if f["cache_date"] else t("queue", n=f["ready"]))
    else:
        sortie.append(t("queue_no_cache"))
    d = parties["doctor"]
    if d["state"] == "ok":
        sortie.append(t("doctor_ok", date=d["date"]))
    elif d["state"] == "problems":
        sortie.append(t("doctor_problems", date=d["date"], n=d["problems"]))
    elif d["state"] == "unreadable":
        sortie.append(t("doctor_unreadable"))
    else:
        sortie.append(t("doctor_absent"))
    if "merges" in parties:       # reduire-gestes-auteur-mesure (D4) : les trois parties de mesure, après le doctor et avant les sources en erreur
        sortie += mesures_auteur.lignes_bilan(parties, t, notification=notification)
    e = parties.get("source_errors", {"state": "none"})       # retrait de la page (R-147) : après le doctor, avant les rappels
    if e["state"] == "errors":
        sortie.append(t("source_errors", n=e["count"]))
    for rappel in parties.get("reminders", []):
        cle = {"digest": "digest_due", "flow": "flow_due", "mirror": "mirror_due"}[rappel["kind"]]
        sortie.append(t(cle, date=rappel["last"]) if rappel["last"] else t(cle + "_none"))
    g = parties.get("frozen", {"state": "absent"})
    if g["state"] == "late":
        sortie.append(t("frozen_late_notify") if notification else t("frozen_late", command=g["command"]))
    elif g["state"] == "unreadable":
        sortie.append(t("frozen_unreadable"))
    return sortie


# --- notification : une fois par jour, sous le planificateur seulement -------------------------------------------------------------

def notifier(titre: str, corps: str) -> bool:
    commande = ["osascript"]
    for ligne in SCRIPT_OSASCRIPT:
        commande += ["-e", ligne]
    try:
        return subprocess.run(commande + [titre, corps], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ecrire_memoire(jour: dt.date) -> bool:
    cible = dossier_donnees() / MEMOIRE
    temporaire = cible.with_name(f".{MEMOIRE}.{os.getpid()}.tmp")
    try:
        descripteur = os.open(temporaire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descripteur, "w", encoding="utf-8") as fichier:
            json.dump({"date": jour.isoformat()}, fichier)
        os.replace(temporaire, cible)
        return True
    except OSError:
        try:
            temporaire.unlink()
        except OSError:
            pass
        return False


def main(argv=None, reviews=None, mesures=None) -> int:
    """`reviews(auteur, jour)` remplace la lecture de la base, `mesures(jour)` celle de `mesures_auteur.bilan_matin` (tests)."""
    parser = argparse.ArgumentParser(prog="morning_summary.py", description="Résumé du matin de PMZilla Lab.")
    add_language_option(parser)
    parser.add_argument("--json", action="store_true", help="affiche les parties au format JSON")
    parser.add_argument("--notify", action="store_true", help="envoie le résumé en notification (avec PMZILLA_SUMMARY_NOTIFY=1)")
    parser.add_argument("--failed-steps", default="", help="étapes en échec de la veille, séparées par une virgule (watch.sh seulement)")
    args = parser.parse_args(argv)
    t = Messages(CATALOGS, args.language)
    jour = aujourdhui()
    etapes = [e.strip() for e in args.failed_steps.split(",") if e.strip()]
    parties = {"watch": partie_veille(jour, etapes), "reviews": partie_bilans(jour, reviews or bilans_de_la_base),
               "queue": partie_file(jour), "doctor": partie_doctor(), "frozen": partie_figees(),
               "reminders": partie_rappels(jour), "source_errors": partie_sources_en_erreur(jour), **parties_mesures(jour, mesures)}
    texte = lignes(parties, t)
    if args.json:
        if parties["frozen"]["state"] == "absent":   # R-20261110-04 : la clé n'existe que tant que la note existe
            parties = {k: v for k, v in parties.items() if k != "frozen"}
        if not parties["reminders"]:   # retrait de la page (R-147) : la clé n'existe que si un rappel est dû
            parties = {k: v for k, v in parties.items() if k != "reminders"}
        if parties["source_errors"]["state"] != "errors":   # idem : seulement avec un compte d'au moins un
            parties = {k: v for k, v in parties.items() if k != "source_errors"}
        else:
            parties = {**parties, "source_errors": {"count": parties["source_errors"]["count"]}}
        print(json.dumps(parties, ensure_ascii=False, indent=2))
    else:
        print(t("title"))
        for ligne in texte:
            print(ligne)
    if not (args.notify and os.environ.get(VARIABLE_PLANIFIE) == "1"):
        return 0
    donnees = dossier_donnees()
    if (donnees / INTERRUPTEUR).exists():
        print(t("switched_off"))
        return 4
    memoire = lire_objet(donnees / MEMOIRE)
    if memoire is not None and memoire.get("date") == jour.isoformat():
        print(t("already_sent"))
        return 3
    if not notifier(t("title"), " ; ".join(lignes(parties, t, notification=True))):
        print(t("notify_failed"))
        return 1
    if not ecrire_memoire(jour):
        print(t("memory_not_written"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
