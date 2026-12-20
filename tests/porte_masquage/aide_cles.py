"""Aides des tests du compte croisé par clé (change masking-cross-measure, tâche 1.2 et 1.3) : clés, lignes de mesure et mesure en mémoire aux formes du design D1 et D3.

Formes supposées (à confirmer par la revue ; la spec ne nomme pas les structures de tools/porte_masquage.py) :
  - une clé de cellule est le triplet `(colonne, empreinte, etat)` avec `etat` `"masquee"` ou `"publiee"` ; l'identité de la clé est `(colonne, empreinte)` ;
  - `analyser_lignes(texte)` rend `{vue: {"cellules": int, "masquees": int, "cles": [triplets]}}` (lignes de compte puis lignes `ci_passage : cle masquage : ...`) ;
  - `assembler_mesure(sur_main, sur_sommet)` rend la liste des vues de la mesure, une entrée `{"vue", "cellules", "masquees_main", "masquees_branche", "cles_main", "cles_branche", "dans_contrat"}` ;
    une vue du sommet absente de main a `masquees_main` et `cles_main` à `None` (jamais 0) ; une vue de main absente du sommet a `masquees_branche` et `cles_branche` à `None` ;
  - `comparer(prediction, mesure)` accepte `prediction=None` (invariant par défaut) ; le résultat porte `mode` (`"invariant"` ou `"prediction"`) et, par vue, `demasquees` et `inconnues` (entiers).
"""
from aide_porte import prediction  # noqa: F401  (ré-exporté pour les tests)


def empreinte(n):
    """Une empreinte de 64 hexadécimaux minuscules, distincte pour chaque entier."""
    return f"{n:064x}"


def cle(n, etat, colonne="tickets"):
    return (colonne, empreinte(n), etat)


def masquees(*numeros, colonne="tickets"):
    return [cle(n, "masquee", colonne) for n in numeros]


def publiees(*numeros, colonne="tickets"):
    return [cle(n, "publiee", colonne) for n in numeros]


def vue_mesure(vue="v_demo", main=None, branche=None, cellules=100, dans_contrat=True):
    """Une entrée de la mesure à partir des listes de clés ; `None` pour main (ou la branche) = vue absente de cet arbre."""
    def compte(cles):
        return None if cles is None else sum(1 for c in cles if c[2] == "masquee")
    return {"vue": vue, "cellules": cellules, "masquees_main": compte(main), "masquees_branche": compte(branche), "cles_main": main, "cles_branche": branche, "dans_contrat": dans_contrat}


def mesure_cles(*vues):
    return {"format": 1, "sommet": "0" * 40, "arbre": "1" * 40, "main": "2" * 40, "donnees": "synthetiques", "vues": list(vues)}


def texte_arbre(vues):
    """Le texte de la sortie standard d'un arbre : `vues` = {vue: (cellules, [clés])} ; le compte de masquées est celui des clés `masquee`."""
    lignes = []
    for vue, (cellules, cles) in vues.items():
        lignes.append(f"ci_passage : mesure masquage : {vue} : {cellules} {sum(1 for c in cles if c[2] == 'masquee')}")
        lignes += [f"ci_passage : cle masquage : {vue} : {c[0]} : {c[1]} : {c[2]}" for c in cles]
    return "\n".join(lignes) + "\n"
