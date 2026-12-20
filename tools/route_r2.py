#!/usr/bin/env python3
"""Les causes de retour à la route R2 d'une plage (change test-strategy-trunk-push, design D2 étape 8) : une mince enveloppe de tools/causes_r2.py, fonction causes_de_retour (module autonome, design D9).

    python3 -I tools/route_r2.py <base>...<tip> --json      le dépôt est le dossier courant
    python3 -I tools/route_r2.py <base>...<tip> --json --listes-depuis <dépôt du produit>      forme atelier (design D7) : le dépôt du produit doit être un dépôt Git lisible, sinon code 4

Exemple (le point de la plage est écrit avec une paire de guillemets vides, que le shell retire : trois points consécutifs sont un marqueur de gabarit pour le manuel) :

    python3 -I tools/route_r2.py origin/main.''..HEAD --json

La sortie JSON est {"format": 1, "causes": [...], "raison": null, "chemins_r2": [...]} ; les causes sont celles de la fonction, sans leur préfixe « renvoi au train R2 : » ; chemins_r2 liste les chemins de la route R2 (chemin_r2) et les fichiers évalués
des postures (contrôle 6), null quand le calcul est impossible. Codes de sortie : 0 ni cause ni chemin, 1 au moins
une cause ou un chemin (un calcul que la fonction ne peut pas faire est lui-même une cause), 2 usage, 4 calcul impossible (le module tools/causes_r2.py est absent de ce dossier, une révision est inconnue, git échoue ;
les causes sont null). Le module est cherché dans le dossier de ce fichier, jamais ailleurs : tools/finish_checks.py n'est pas requis. Absent de la copie figée, l'enveloppe du tronc renvoie en route R2 (échec fermé).
Remplace : rien (outil neuf). Retrait : avec le tronc direct.
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # sous `python3 -I` le dossier du script n'est pas dans le chemin
try:
    import causes_r2 as controles
except ImportError:   # module absent de ce dossier : le calcul est impossible (code 4), jamais un traceback
    controles = None

FORMAT = 1
OPTION_LISTES = "--listes-depuis"
USAGE = "usage : route_r2.py <base>...<tip> --json [--listes-depuis <dépôt du produit>]"


def _executer(repo, *args: str) -> subprocess.CompletedProcess:
    """Un appel de Git sans les variables qui changent ce que Git lit (dépôt, arbre, index, lecture des chemins) : tous les appels de cet outil passent par ici."""
    env = {k: v for k, v in os.environ.items() if k not in getattr(controles, "_GIT_RETIREES", ())}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)


def _git(*args: str) -> str:
    fait = _executer(Path.cwd(), *args)
    if fait.returncode != 0:
        raise RuntimeError("git en échec")
    return os.fsdecode(fait.stdout).strip()


def _revs_du_produit(produit: Path) -> list[str]:
    """Les commits d'origin/main et du main local du produit (ceux qui existent) ; aucun : calcul impossible."""
    revs = []
    for nom in ("origin/main", "main"):
        fait = _executer(produit, "rev-parse", "--verify", "-q", f"refs/remotes/{nom}^{{commit}}" if nom.startswith("origin/") else f"refs/heads/{nom}^{{commit}}")
        if fait.returncode == 0 and fait.stdout.strip() and fait.stdout.decode().strip() not in revs:
            revs.append(fait.stdout.decode().strip())
    if not revs:
        raise RuntimeError("main du produit illisible")
    return revs


def _causes_du_produit(produit: Path, tip_c: str, chemins: list[str]) -> list[str]:
    """Les listes des gardes viennent du main du produit (origin/main et main local, union des deux lectures) : une règle deny du produit absente au sommet de la branche est une cause ; un réglage du produit
    touché par la différence et illisible aux deux lectures rend le calcul impossible."""
    revs = _revs_du_produit(produit)
    trouvees = set()
    if any(c.startswith(".claude/deny/") for c in chemins):
        fin = controles._regles_deny(Path.cwd(), tip_c)
        for rev in revs:
            for regle in controles._regles_deny(produit, rev) - fin:
                trouvees.add(f"règle deny retirée : {regle}")
    for chemin in (".claude/settings.base.json", ".claude/settings.json"):
        if chemin not in chemins:
            continue
        lisibles = 0
        for rev in revs:
            texte = controles._afficher(produit, rev, chemin)
            if texte is None:
                lisibles += 1
                continue
            try:
                if isinstance(json.loads(texte), dict):
                    lisibles += 1
            except ValueError:
                pass
        if lisibles == 0:
            raise RuntimeError(f"{chemin} du produit illisible")
    return sorted(trouvees)


LISTE_EVALUES = "tests/postures/fichiers-evalues.txt"
FICHIER_CONTROLES = "tools/finish_checks.py"


def _revs_de_lecture(origine: str, tip_c: str) -> list[str]:
    """Les révisions où les listes se lisent : le sommet, la base commune, origin/main et le main local (ceux qui existent) ; l'union des lectures s'applique."""
    revs = [tip_c, origine]
    for ref in ("refs/remotes/origin/main", "refs/heads/main"):
        fait = _executer(Path.cwd(), "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
        valeur = fait.stdout.decode().strip()
        if fait.returncode == 0 and valeur and valeur not in revs:
            revs.append(valeur)
    return revs


def _symboles(texte, noms) -> dict | None:
    """{symbole : texte normalisé de ses liaisons de tête} lu par `ast` (jamais exécuté) ; None quand le texte ne s'analyse pas ; un symbole absent n'est pas dans le résultat."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    trouves: dict = {}
    for noeud in arbre.body:
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            cibles = [noeud.name]
        elif isinstance(noeud, ast.Assign):
            cibles = [c.id for c in noeud.targets if isinstance(c, ast.Name)]
        elif isinstance(noeud, ast.AnnAssign) and isinstance(noeud.target, ast.Name):
            cibles = [noeud.target.id]
        else:
            continue
        for nom in cibles:
            if nom in noms:
                trouves[nom] = trouves.get(nom, "") + ast.dump(noeud)
    return trouves


def _causes_de_chemins(origine: str, tip_c: str, chemins: list[str]) -> tuple[list[str], list[str]]:
    """Les causes que la différence porte par ses chemins : un chemin de la route R2, un fichier évalué des postures (contrôle 6), un symbole de GARDE_ROUTES dont le texte change, un fichier de la garantie du masquage.
    Les règles viennent de tools/causes_r2.py (chemin_r2, GARDE_ROUTES, GARANTIE_MASQUAGE) ; seule la liste des fichiers évalués se lit dans le dépôt, à chaque révision de lecture.
    Rend aussi `chemins_r2` (change test-strategy-protected-merge) : les chemins de la route R2 (chemin_r2, une seule source) et les fichiers évalués des postures (contrôle 6), triés, sans doublon."""
    trouvees = []
    chemins_r2 = set()
    for chemin in chemins:
        if controles.chemin_r2(chemin):
            trouvees.append(f"chemin de la route R2 : {chemin}")
            chemins_r2.add(chemin)
    evalues: list[str] = []
    for rev in _revs_de_lecture(origine, tip_c):
        texte = controles._afficher(Path.cwd(), rev, LISTE_EVALUES)
        if texte is not None:
            evalues += [l.strip() for l in texte.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    motifs_evalues = evalues + [e.rstrip("/") + "/" for e in evalues if not e.endswith("/")]   # une entrée est un pathspec Git : un dossier sans « / » final couvre ce qu'il contient (comme le contrôle 6)
    for chemin in chemins:
        if controles.couvert(chemin, motifs_evalues):
            trouvees.append(f"fichier évalué des postures (contrôle 6) : {chemin}")
            chemins_r2.add(chemin)
        if controles.couvert(chemin, list(controles.GARANTIE_MASQUAGE)):
            trouvees.append(f"garantie du masquage touchée : {chemin}")
    if FICHIER_CONTROLES in chemins:   # une liaison, dans ce module, d'un nom que causes_r2.py porte affaiblit la route R2 sans toucher un symbole listé (revue d'Argus tour 3, G2)
        avant, apres = controles._afficher(Path.cwd(), origine, FICHIER_CONTROLES), controles._afficher(Path.cwd(), tip_c, FICHIER_CONTROLES)
        if apres is not None:
            partages = controles.noms_partages()
            nouvelles = controles.liaisons_etrangeres(apres, partages) - (controles.liaisons_etrangeres(avant, partages) if avant is not None else set())
            trouvees += [f"garde des routes touchée : {FICHIER_CONTROLES}::{nom}" for nom in sorted(nouvelles)]
    for fichier in sorted({e.split("::", 1)[0] for e in controles.GARDE_ROUTES}):
        if fichier not in chemins:
            continue
        noms = {e.split("::", 1)[1] for e in controles.GARDE_ROUTES if e.split("::", 1)[0] == fichier}
        avant, apres = controles._afficher(Path.cwd(), origine, fichier), controles._afficher(Path.cwd(), tip_c, fichier)
        lus_avant = _symboles(avant, noms) if avant is not None else {}
        lus_apres = _symboles(apres, noms) if apres is not None else {}
        for nom in sorted(noms):
            if lus_avant is None or lus_apres is None or lus_avant.get(nom) != lus_apres.get(nom):   # un fichier illisible : le doute refuse
                trouvees.append(f"garde des routes touchée : {fichier}::{nom}")
    return trouvees, sorted(chemins_r2)


def causes(base: str, tip: str, listes_depuis=None):
    """(causes, None) | (None, raison) : les causes de retour de la plage base...tip, ou la raison d'un calcul impossible."""
    trouvees, raison, _ = calculer(base, tip, listes_depuis)
    return trouvees, raison


def calculer(base: str, tip: str, listes_depuis=None):
    """(causes, None, chemins_r2) | (None, raison, None) : les causes de la plage et le champ structuré `chemins_r2` (les chemins de la route R2 et les fichiers évalués du contrôle 6)."""
    try:
        if listes_depuis is not None:
            fait = _executer(listes_depuis, "rev-parse", "--git-dir")
            if fait.returncode != 0:
                return None, "calcul impossible : dépôt du produit illisible", None
        if controles is None:
            return None, "calcul impossible : module des causes absent", None
        base_c = _git("rev-parse", "--verify", "-q", f"{base}^{{commit}}")
        tip_c = _git("rev-parse", "--verify", "-q", f"{tip}^{{commit}}")
        origine = _git("merge-base", base_c, tip_c)
        chemins = _git("diff", "--name-only", "--no-renames", "-z", origine, tip_c).split("\0")
        chemins = [c for c in chemins if c]
        prefixe = controles.PREFIXE_RETOUR
        trouvees = controles.causes_de_retour(Path.cwd(), [origine], tip_c, chemins)
        trouvees = [c[len(prefixe):] if c.startswith(prefixe) else c for c in trouvees]
        if listes_depuis is not None:
            trouvees = sorted(set(trouvees) | set(_causes_du_produit(Path(listes_depuis), tip_c, chemins)))
        autres, chemins_r2 = _causes_de_chemins(origine, tip_c, chemins)
        if trouvees:   # une cause déjà calculée (règle retirée, réglage touché) dit pourquoi : le chemin de la route R2 seul n'ajoute rien
            autres = [c for c in autres if not c.startswith("chemin de la route R2 : ")]
        return sorted(set(trouvees) | set(autres)), None, chemins_r2
    except Exception as e:   # le doute est un refus : l'enveloppe du tronc traite le code 4 comme un renvoi
        return None, f"calcul impossible : {type(e).__name__}", None


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    listes = None
    if len(args) == 4 and args[2] == OPTION_LISTES and args[3] and not args[3].startswith("-"):
        listes = args[3]
        args = args[:2]
    if len(args) != 2 or "--json" not in args:
        print(USAGE, file=sys.stderr)
        return 2
    plage = args[0] if args[1] == "--json" else args[1]
    base, separateur, tip = plage.partition("...")
    if not separateur or not base or not tip or "..." in tip or base.startswith("-") or tip.startswith("-") or plage == "--json":
        print(USAGE, file=sys.stderr)
        return 2
    trouvees, raison, chemins = calculer(base, tip, listes)
    print(json.dumps({"format": FORMAT, "causes": trouvees, "raison": raison, "chemins_r2": chemins}))
    if trouvees is None:
        return 4
    return 1 if trouvees or chemins else 0


if __name__ == "__main__":
    sys.exit(main())
