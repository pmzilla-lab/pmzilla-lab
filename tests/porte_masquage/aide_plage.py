"""Aides des tests du change masking-gate-simple-flow : un depot jetable (aide_porte.py) ou la porte lit les changes de la plage, jamais le nom de la branche.

Formes supposees (H-6, H-7, a confirmer par la revue) : le nom des fonctions de lecture n'est pas suppose ; les tests lisent le resultat de porte(...) (cles changes, prediction_appliquee,
impossible, raisons, comparaison). Un change est « propre » quand deux changes propres donnent impossible == "prediction" : chaque test d'appartenance ajoute a la branche un change propre
de reference (masking-ref) et lit si le candidat change l'etape. La liste des raisons est comparee triee : chaque code exactement une fois, sans supposer l'ordre.
"""
from unittest import mock

from aide_porte import AvecDepot, mesure, outil, prediction, texte

FICHIER = "prediction-masquage.json"
PRED0 = texte(prediction())
PRED1 = texte(prediction([{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 60}, "demasquees": "aucune"}]))
PERMISES = texte(prediction([{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "permises"}], decision="R-20261130-12"))
LIBRE = "feat/correctif-nuit"
ABSENTE, MODIFIEE = "masquage-prediction-absente", "masquage-prediction-modifiee"


def ch(nom, fichier="spec.md"):
    return f"openspec/changes/{nom}/{fichier}"


def ar(nom, date, fichier="spec.md"):
    return f"openspec/changes/archive/{date}-{nom}/{fichier}"


REF = {ch("masking-ref"): "spec de reference\n"}   # un change propre (ajoute) de reference


class AvecPlage(AvecDepot):
    def poser(self, fichiers):
        """Un commit de plus sur main (pousse)."""
        self.depot.main(fichiers, "etat de main du test")

    def branche(self, fichiers, nom=LIBRE):
        return self.depot.branche(nom, fichiers)

    def lire(self, sommet, nom=LIBRE):
        """Le resultat de la porte, sans mesure (revue fournie)."""
        return self.porte(sommet, branche=nom, mesure=False, dossier_revues=self.depot.revue(sommet))

    def lire_avec_mesure(self, sommet, nom=LIBRE, **options):
        """Le resultat de la porte avec la mesure remplacee par une mesure en memoire (27 masquees sur main, 30 au sommet par defaut)."""
        with mock.patch.object(outil(), "mesurer", return_value=mesure(**dict({"main": 27, "branche": 30}, **options))):
            return self.porte(sommet, branche=nom, dossier_revues=self.depot.revue(sommet))

    def raisons(self, sommet, nom=LIBRE):
        return sorted(self.lire(sommet, nom)["raisons"])

    def est_propre(self, fichiers):
        """Le candidat est un change propre quand, a cote du change propre de reference, l'etape de prediction devient impossible."""
        sommet = self.branche(dict(fichiers, **REF))
        r = self.lire(sommet)
        self.assertIn("changes", r, "le resultat de la porte ne dit pas les changes de la plage")
        return r["impossible"] == "prediction"
