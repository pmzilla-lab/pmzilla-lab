"""Messages de tools/porte_masquage.py par langue (change trains-sans-auteur, tranche 2, design D14). Le français est la langue de référence.

Les libellés des raisons de la porte (RAISONS_FR, RAISONS_EN) sont aussi ceux du passage automatique (tools/train_auto_messages.py les importe : une seule source).
Un libellé changé ici change la sortie de ces deux outils : il se décide avec sa raison, jamais en passant.
"""

RAISONS_FR = {
    "masquage-prediction-absente": "masquage : prédiction de mesure absente du change",
    "masquage-prediction-modifiee": "masquage : prédiction modifiée par la branche : train de l'auteur",
    "masquage-revue-absente": "masquage : revue Opus complète absente au sommet",
    "masquage-mesure-ecart": "masquage : mesure recalculée hors de la prédiction",
}

RAISONS_EN = {
    "masquage-prediction-absente": "masking: no measure prediction in the change",
    "masquage-prediction-modifiee": "masking: prediction changed by the branch: author's train",
    "masquage-revue-absente": "masking: no full Opus review at the tip",
    "masquage-mesure-ecart": "masking: recomputed measure outside the prediction",
}

_FR = {
    "change_read": "porte_masquage : change lu : {change}",
    "change_none": "porte_masquage : change lu : aucun",
    "applied": "porte_masquage : prédiction appliquée : {change}",
    "applied_none": "porte_masquage : prédiction appliquée : aucune (invariant par défaut)",
    "several_own": "porte_masquage : plusieurs changes propres dans la plage : {changes} ; aucune prédiction n'est choisie",
    "path_read": "porte_masquage : prédiction lue à origin/main seulement : {path} ; créée par la branche, elle n'est jamais lue (sans elle, l'invariant par défaut s'applique ; une baisse du masquage reste le geste de l'auteur)",
    "conforming": "porte_masquage : conforme : {branch} (sommet {tip})",
    "refused": "porte_masquage : refusée : {branch} : {label}",
    "view": "porte_masquage : vue {view} : écart {gap} % (bande {min} à {max}) : {cause}",
    "mode_invariant": "porte_masquage : mode : invariant par défaut (aucune prédiction dans le change)",
    "mode_prediction": "porte_masquage : mode : prédiction du change",
    "new_view": "porte_masquage : vue nouvelle {view} : {masked} cellules masquées sur {cells}",
    "view_invariant": "porte_masquage : vue {view} : {unmasked} clé(s) masquée(s) sur main publiée(s), {unknown} inconnue(s) : {cause}",
    "recomputed": "porte_masquage : mesure recalculée sur le jeu synthétique : {n} vue(s) en {s} s",
    "impossible": "porte_masquage : recalcul impossible ({step})",
    "unknown_branch": "porte_masquage : branche introuvable : {branch}",
}

_EN = {
    "change_read": "masking_gate: change read: {change}",
    "change_none": "masking_gate: change read: none",
    "applied": "masking_gate: prediction applied: {change}",
    "applied_none": "masking_gate: prediction applied: none (default invariant)",
    "several_own": "masking_gate: several own changes in the range: {changes}; no prediction is chosen",
    "path_read": "masking_gate: prediction read at origin/main only: {path}; created by the branch, it is never read (without it the default invariant applies; a lowering of the masking stays the author's gesture)",
    "conforming": "masking_gate: conforming: {branch} (tip {tip})",
    "refused": "masking_gate: refused: {branch}: {label}",
    "view": "masking_gate: view {view}: gap {gap} % (band {min} to {max}): {cause}",
    "mode_invariant": "masking_gate: mode: default invariant (no prediction in the change)",
    "mode_prediction": "masking_gate: mode: change prediction",
    "new_view": "masking_gate: new view {view}: {masked} masked cells out of {cells}",
    "view_invariant": "masking_gate: view {view}: {unmasked} key(s) masked on main published, {unknown} unknown: {cause}",
    "recomputed": "masking_gate: measure recomputed on the synthetic dataset: {n} view(s) in {s} s",
    "impossible": "masking_gate: recalculation impossible ({step})",
    "unknown_branch": "masking_gate: branch not found: {branch}",
}


def _avec_raisons(base, raisons):
    texte = dict(base)
    for code, libelle in raisons.items():
        texte["reason:" + code] = libelle
    return texte


CATALOGS = {"fr": _avec_raisons(_FR, RAISONS_FR), "en": _avec_raisons(_EN, RAISONS_EN)}
