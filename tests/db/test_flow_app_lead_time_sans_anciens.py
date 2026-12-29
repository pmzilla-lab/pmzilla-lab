"""Les statistiques « sans les anciens » de flow_app.v_team_lead_time_throughput contre la base (change masking-sums, tâche 22.1, conception D16 ; change
masking-optional, conception D9 : les calculs de la vue de flow, retirée, sont joués sur flow_app, sans masquage).

    bash tools/dbtest.sh db

Données inventées (équipes Alpha, Beta, Gamma). Les droits sont dans test_flow_app_views.py. Retrait : permanent tant que la vue publie ces colonnes.
"""
import unittest

import test_flow_slice1_views as s1   # noqa: E402
from test_flow_slice1_views import VUE_LT  # noqa: E402
import test_flow_schema as fs   # noqa: E402

EXISTANTES = ("team, period, quarter_start, throughput, items_lt, lead_median_days, lead_p85_days, items_ct, cycle_median_days, cycle_p85_days, "
              "items_old, items_without_commitment")
NOUVELLES = ("lead_median_days_excl_old", "lead_p85_days_excl_old", "cycle_median_days_excl_old", "cycle_p85_days_excl_old")
TOUTES_NOUVELLES = ", ".join(NOUVELLES)


class AvecBase(unittest.TestCase):
    """Même base jetable que SchemaFlow, avec les aides de tests/db/test_flow_slice1_views.py (cohorte, passage, trimestre) sans ses tests."""
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie
    equipes = s1.AvecBase.equipes
    ticket = s1.AvecBase.ticket
    lignes = s1.AvecBase.lignes
    quarter = s1.AvecBase.quarter
    remplir = s1.AvecBase.remplir
    definitions = s1.AvecBase.definitions
    passage = s1.AvecBase.passage
    cohorte = s1.AvecBase.cohorte
    annee = s1.AvecBase.annee
    trimestre = s1.AvecBase.trimestre
    STATUT_PRET = s1.AvecBase.STATUT_PRET

    def jeu(self, c):
        """Alpha : X39 (huit éléments dont trois anciens, trimestre -3) et un trimestre de 20 sans ancien (-6). Beta : trois trimestres de 5, quatre anciens chacun (X40).
        Gamma : trois trimestres de 20 dont un de 4 éléments (-3), sans ancien, et un trimestre de 20 dont six anciens (-9). R-20261114-58 : trois trimestres, le
        décalage -12 est hors vue."""
        self.equipes(c)
        self.definitions(c, statuts=[self.STATUT_PRET])
        self.cohorte(c, 1, -3, "A", 8, 0, anciens=3)
        self.cohorte(c, 1, -6, "A", 20, 0)
        for decalage in (-3, -6, -9):
            self.cohorte(c, 2, decalage, "B", 5, 0, anciens=4)
        self.cohorte(c, 3, -3, "G", 4, 0)
        self.cohorte(c, 3, -6, "G", 20, 0)
        self.cohorte(c, 3, -9, "G", 20, 0, anciens=6)

    def ligne(self, c, equipe, decalage):
        """(items_old, quatre statistiques) du trimestre décalé d'une équipe, ou de l'année groupée (decalage None)."""
        colonnes = f"team, quarter_start, period, items_old, {TOUTES_NOUVELLES}"
        for l in self.lignes(c, VUE_LT, colonnes):
            if l[0] == equipe and ((decalage is None and l[2] == "pooled_year") or (decalage is not None and l[1] == self.quarter(c, decalage))):
                return l[3:]
        self.fail(f"ligne absente : {equipe} {decalage}")

    def test_les_colonnes_sont_les_douze_puis_les_quatre(self):
        c = self.conn()
        colonnes = [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'flow_app' "
                                            "AND table_name = 'v_team_lead_time_throughput' ORDER BY ordinal_position")]
        self.assertEqual(colonnes, [x.strip() for x in EXISTANTES.split(",")] + list(NOUVELLES))

    def stats(self, c, equipe, decalage):
        o, *valeurs = self.ligne(c, equipe, decalage)
        return (o, *[None if v is None else float(v) for v in valeurs])

    def test_les_statistiques_sans_les_anciens_sont_celles_des_elements_recents(self):
        c = self.conn()
        self.jeu(c)
        attendu = (20.0, 20.0, 5.0, 5.0)
        for equipe, decalage, anciens in (("Alpha", -3, 3), ("Alpha", -6, 0), ("Beta", -3, 4), ("Beta", -6, 4), ("Beta", -9, 4), ("Beta", None, 12),
                                          ("Gamma", -3, 0), ("Gamma", -9, 6), ("Gamma", None, 6)):
            with self.subTest(equipe=equipe, decalage=decalage):
                self.assertEqual(self.stats(c, equipe, decalage), (anciens, *attendu))

    def test_une_statistique_exclut_les_anciens_du_calcul(self):
        c = self.conn()
        self.jeu(c)
        pour_gamma = [l for l in self.lignes(c, VUE_LT, "team, quarter_start, lead_p85_days") if l[0] == "Gamma" and l[1] == self.quarter(c, -9)][0]
        self.assertEqual(float(pour_gamma[2]), 500.0)           # la statistique existante compte les anciens (500 jours), la nouvelle non (20)


if __name__ == "__main__":
    unittest.main()
