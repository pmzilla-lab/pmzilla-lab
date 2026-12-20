"""
Aide commune de tests/run_all : lecture de la déclaration des suites découpées, tests/run_all/suites_decoupees.txt.

Une ligne par découpage : `<ancienne> <nouvelle> [<nouvelle> …]  # <décision ou raison>`, noms `[a-z0-9_]+`, suites Python seulement,
`#` ouvre un commentaire, lignes vides permises. Aucune règle ne dit si un nouveau nom existe déjà : la déclaration vit entre son écriture et le
déplacement des tests, et `annonce_perimee` décide de sa fin.
"""
import re
from pathlib import Path

DECLARATION = Path(__file__).resolve().parent / "suites_decoupees.txt"
_LIGNE = re.compile(r"^\s*([a-z0-9_]+)((?:\s+[a-z0-9_]+)+)\s*(?:#.*)?$")


def suite_python_existe(nom: str, racine: Path) -> bool:
    """Un dossier tests/<nom> avec au moins un fichier de test."""
    return bool(list((racine / "tests" / nom).glob("test_*.py")))


def lire_declaration(texte: str, racine: Path):
    """(annonces, défauts) : annonces = [(ancienne, [nouvelles])] des lignes bien formées ; défauts = phrases des règles de la déclaration."""
    annonces, defauts, vus = [], [], set()
    for numero, ligne in enumerate(texte.splitlines(), 1):
        if not ligne.strip() or ligne.strip().startswith("#"):
            continue
        m = _LIGNE.match(ligne)
        if m is None or m.group(1) in m.group(2).split():
            defauts.append(f"suites_decoupees.txt, ligne {numero} mal formée : « {ligne.strip()} »")
            continue
        ancienne, nouvelles = m.group(1), m.group(2).split()
        for nom in nouvelles:
            if nom in vus:
                defauts.append(f"suites_decoupees.txt : suite annoncée deux fois : {nom}")
            vus.add(nom)
        if not suite_python_existe(ancienne, racine):
            defauts.append(f"suites_decoupees.txt : suite d'origine absente : {ancienne}")
        annonces.append((ancienne, nouvelles))
    return annonces, defauts


def annonces_du_depot(racine: Path):
    """Les annonces bien formées du fichier de la racine dont la suite d'origine existe ; liste vide quand le fichier est absent."""
    fichier = racine / "tests" / "run_all" / "suites_decoupees.txt"
    if not fichier.is_file():
        return []
    return [(a, n) for a, n in lire_declaration(fichier.read_text(encoding="utf-8"), racine)[0] if suite_python_existe(a, racine)]


def annonce_perimee(racine: Path):
    """La phrase de défaut quand le fichier existe et que toutes les suites annoncées ont un dossier avec un fichier de test ; None sinon."""
    fichier = racine / "tests" / "run_all" / "suites_decoupees.txt"
    if not fichier.is_file():
        return None
    annoncees = [nom for _, nouvelles in lire_declaration(fichier.read_text(encoding="utf-8"), racine)[0] for nom in nouvelles]
    if annoncees and all(suite_python_existe(nom, racine) for nom in annoncees):
        return "suites_decoupees.txt : annonce périmée : toutes les suites annoncées existent ; supprimer le fichier"
    return None
