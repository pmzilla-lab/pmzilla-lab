"""
Aide des tests de `story_quality.py report` (change story-quality-audit, tâches 3.10, 3.18, 3.21 et 3.24). Aucune base, aucun Jira,
aucune clé : le lecteur des vues, les réglages, la date, les identifiants personnels et le dossier des rapports sont remplacés. La
surcouche de l'essai est écrite dans le dossier de contexte temporaire (`ecrire`). L'outil réel est appelé dans le processus.
"""
from __future__ import annotations

import copy
import datetime as dt
import functools
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_story_quality import IDENTIFIANT_FICTIF, Espace  # noqa: E402  (pose aussi tools/ dans sys.path)
import flow_views as fv  # noqa: E402
import story_quality_report as sr  # noqa: E402
from test_donnees_rapport import ALPHA, BETA, VUE_COUVERTURE, VUE_EQUIPE, VUE_PRODUIT  # noqa: E402,F401

def vider_refus(test):
    """Sort le test du refus du masquage (code 5) : listes des vues refusées vidées et liste lisible, jusqu'à la fin du test. Le code 5 passe avant la grille
    (socle, surcouche) : un test du code 3 du rapport doit l'appeler, hors de @bascule_refus, pour que ses assertions s'exécutent (T4)."""
    for cible, valeur in (("VUES_MASQUAGE_NON_GARANTI", tuple()), ("SIGNATURES_REFUSEES", {}), ("LISTE_ILLISIBLE", False)):
        patch = mock.patch.object(fv, cible, valeur)
        patch.start()
        test.addCleanup(patch.stop)


class _RefusVerifie(Exception):
    """Le refus a été vérifié ; le reste du corps du test (assertions d'origine) n'est pas exécuté pendant le refus."""


def bascule_refus(classe):
    """R-20261116-47 : bascule vers le refus des tests du rapport de qualité d'une classe (quality_by_team et quality_by_product sont refusées,
    R-20261116-35, -40). Décorateur de classe : chaque `test_*` est enveloppé. À son premier appel de `lancer("report", …)` le test vérifie le refus de
    bout en bout, avec ses propres arguments : code 5, phrase du catalogue dans la langue demandée sur la sortie d'erreur, rien sur la sortie standard,
    aucune lecture de vue, aucun fichier écrit. Le corps d'origine de chaque test reste intact ; ses assertions ne s'exécutent pas pendant le refus.
    Un appel qui sort aux codes 1 ou 2 (usage : nom de série absent ou invalide ; réglages illisibles ou seuil de récurrence absent) précède le refus
    par construction : il suit son chemin et le test garde ses assertions. Le code 3 (socle ou surcouche refusés) vient APRÈS le refus : un test du code 3
    n'est jamais sous ce décorateur, il appelle `vider_refus` (sinon le code 5 court-circuite ses assertions). À la levée du refus (correction de D2, R-20261116-36) : retirer le décorateur de la classe ; les tests retrouvent leurs assertions
    d'origine (liste : brouillons/plan-hydra-2026-11-15/tests-bascules-refus.md)."""
    for nom, test in list(vars(classe).items()):
        if nom.startswith("test_") and callable(test):
            setattr(classe, nom, _envelopper(test))
    return classe


def _envelopper(test):
    @functools.wraps(test)
    def enveloppe(self, *args, **kwargs):
        reel = self.lancer

        def lancer(*argv, **options):
            code, sortie, erreur = reel(*argv, **options)
            if argv and argv[0] == "report" and code not in (1, 2, 3):
                langue = argv[argv.index("--language") + 1] if "--language" in argv else "fr"
                phrase = {"fr": "vue quality_by_product : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
                          "en": "view quality_by_product: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]
                self.assertEqual(code, 5)
                self.assertEqual(sortie, "")
                self.assertEqual(erreur.splitlines(), [phrase])
                self.assertEqual(self.vues_lues, [])
                self.assertEqual(self.fichiers(), [])
                raise _RefusVerifie()
            return code, sortie, erreur
        self.lancer = lancer
        try:
            return test(self, *args, **kwargs)
        except _RefusVerifie:
            return None
        finally:
            self.lancer = reel
    return enveloppe


DATE = dt.date(2026, 10, 20)
SEUIL_RECURRENCE = 0.45        # M4 (b) : 9 non satisfaits sur 20 audités pour story-un d'Alpha
SEUIL_MASQUAGE = 5


class EspaceRapport(Espace):
    """Espace de l'aide commune + trois vues de fixture, un dossier de rapports temporaire et des réglages fixes."""

    def setUp(self):
        super().setUp()
        self.rapports = Path(self.temp.name) / "rapports"
        self.environ[sr.REPORTS_VARIABLE] = str(self.rapports)
        self.vues = {"quality_by_team": VUE_EQUIPE, "quality_coverage_by_team": VUE_COUVERTURE, "quality_by_product": VUE_PRODUIT}
        self.vues_lues = []
        self.reglages = (SEUIL_RECURRENCE, SEUIL_MASQUAGE)

        def lire(vue):
            self.vues_lues.append(vue)
            return copy.deepcopy(self.vues[vue])

        for cible, remplacement in (("lire_vue", lire), ("reglages_rapport", lambda t: self.reglages), ("aujourdhui", lambda: DATE),
                                    ("identifiants", lambda: [IDENTIFIANT_FICTIF])):
            patch = mock.patch.object(sr, cible, remplacement)
            patch.start()
            self.addCleanup(patch.stop)

    def fichiers(self):
        return sorted(p.name for p in self.rapports.glob("*")) if self.rapports.exists() else []

    def rapport(self, nom="serie"):
        return (self.rapports / f"qualite-stories-{nom}-2026-10-20.md").read_text(encoding="utf-8")
