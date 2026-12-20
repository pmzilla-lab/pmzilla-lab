"""Jeu et référentiel synthétiques : plus de cycle (change mothra-cycle-preparation-removal, tâche 5.2, design D1 et D5 ; R-20261205-02).

    bash tests/run_all.sh mothra_donnees

Constate l'ABSENCE de ce qui est retiré (les quatre cycles synthétiques, les étiquettes de cycle, le rôle de colonne du référentiel synthétique, le jeu de la page « préparation d'un
cycle » `preparation_cycle.py`) et la PRÉSENCE de ce qui reste (le référentiel synthétique valide contre l'ensemble déclaré par le jeu, déterministe, ses deux variantes, ses
drapeaux de colonne et de statut, les étiquettes des autres rôles). Rouge attendu avant la tâche 5.2. Données inventées ; aucune base.
"""
from __future__ import annotations

import dataclasses
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
RACINE = DOSSIER.parents[1]
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(RACINE / "tools"))
import flow_referential as fr  # noqa: E402
import referentiel_synthetique as rs  # noqa: E402

JOUR = date(2026, 1, 15)
JOURS = [JOUR + timedelta(days=i) for i in range(0, 400, 7)]
ROLES_RESTANTS = {"up_merge", "epic_review", "pilot_domain", "ready", "confirmation"}


class LesCyclesSynthetiquesSontRetires(unittest.TestCase):
    def test_le_referentiel_n_a_plus_de_cycle_ni_d_etiquette_de_cycle(self):
        for jour in JOURS:
            ref = rs.construire(jour)
            self.assertFalse(hasattr(ref, "cycles"), jour)
            self.assertFalse(any(e.role == "cycle" for e in ref.etiquettes), jour)
            self.assertEqual({e.role for e in ref.etiquettes}, ROLES_RESTANTS, jour)

    def test_l_ensemble_declare_ne_porte_plus_d_etiquette_de_cycle(self):
        for jour in JOURS:
            declarees = rs.etiquettes_declarees(jour)
            self.assertEqual(declarees, {e.etiquette for e in rs.construire(jour).etiquettes}, jour)
            self.assertFalse(any("cycle" in e for e in declarees), jour)

    def test_aucune_colonne_ne_porte_de_role(self):
        for variante in rs.VARIANTES:
            ref = rs.construire(JOUR, variante)
            self.assertFalse(any(hasattr(c, "role") for c in ref.colonnes), variante)

    def test_la_source_du_referentiel_synthetique_ne_nomme_plus_le_cycle(self):
        source = (DOSSIER / "referentiel_synthetique.py").read_text(encoding="utf-8")
        for motif in ("_cycles", "fr.Cycle", "_etiquette_de_cycle", "cycle_cle", "ref_cycles"):
            self.assertFalse(motif in source, motif)

    def test_le_jeu_de_la_page_n_existe_plus(self):
        self.assertFalse((DOSSIER / "preparation_cycle.py").exists())
        self.assertFalse((DOSSIER / "test_preparation_cycle.py").exists())


class CeQuiResteDuReferentielSynthetique(unittest.TestCase):
    def test_valide_contre_l_ensemble_declare_du_jeu_dans_les_deux_variantes(self):
        for jour in JOURS:
            for variante in rs.VARIANTES:
                ref = rs.construire(jour, variante)
                self.assertEqual(list(fr.valider(ref, rs.etiquettes_declarees(jour))), [], (jour, variante))

    def test_deterministe_et_independant_de_l_horloge(self):
        self.assertEqual(rs.construire(JOUR), rs.construire(JOUR))
        self.assertEqual(rs.construire(JOUR, "validated"), rs.construire(JOUR, "validated"))

    def test_les_deux_variantes_ne_different_que_par_la_date_de_validation(self):
        sans, avec = rs.construire(JOUR), rs.construire(JOUR, "validated")
        self.assertIsNone(sans.valide_le)
        self.assertLess(avec.valide_le, JOUR)
        self.assertEqual(dataclasses.replace(avec, valide_le=None), sans)

    def test_composition_des_etiquettes_sans_cycle(self):
        roles = [e.role for e in rs.construire(JOUR).etiquettes]
        self.assertEqual((roles.count("up_merge"), roles.count("pilot_domain"), roles.count("ready"), roles.count("epic_review"), roles.count("confirmation")),
                         (2, 1, 1, 1, 2))

    def test_les_drapeaux_de_colonne_et_de_statut_restent(self):
        ref = rs.construire(JOUR)
        self.assertEqual(sum(1 for c in ref.colonnes if c.engagement_epic), 1)
        self.assertGreaterEqual(sum(1 for s in ref.statuts if s.gouvernance), 2)
        self.assertEqual(sum(1 for c in ref.colonnes if c.depart), 1)
        self.assertEqual(sum(1 for c in ref.colonnes if c.pret), 1)


if __name__ == "__main__":
    unittest.main()
