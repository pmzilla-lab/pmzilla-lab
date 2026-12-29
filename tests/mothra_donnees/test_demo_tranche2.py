"""Jeu de démo, tranche 2 (change mothra-slice-2, tâche 25.1 ; design, « Demo » ; spec "The demo walks slice 2"). Pur, sans base.
Cinq équipes témoins de l'hypothèse 2 (éléments ouverts non engagés à la fin du dernier trimestre clos) et les défauts terminés avec et sans équipe.
Bornes synthétiques de la graine : h2_size_lower 30, h2_size 50, taille fiable de la médiane 9, couverture des défauts 80. Données inventées.

    bash tests/run_all.sh mothra_donnees
"""
import unittest

import test_demo as base  # noqa: E402

lecture = base.lecture
INSTANT = base.INSTANT_B


def backlog(tickets, maintenant=INSTANT):
    """{équipe: (éléments, plus d'un an)} à la fin du dernier trimestre clos : éléments à faire sans transition, donc jamais engagés."""
    fin = lecture.t1.debut_trimestre(maintenant, 0)
    par = {}
    for t in tickets:
        if t["equipe"] and t["type"] == "Story" and t["categorie"] == "To Do" and not t["transitions"] and t["cree"] < fin:
            n, v = par.get(t["equipe"], (0, 0))
            par[t["equipe"]] = (n + 1, v + ((fin - t["cree"]).days > 365))
    return par


class Temoins(unittest.TestCase):
    def test_five_witness_teams_of_hypothesis_2(self):
        par = backlog(base.demo().construire(INSTANT))
        self.assertEqual(len(par), 5, par)
        classes = {
            "large and old": lambda n, v: n > 50 and v >= 5 and n - v >= 5 and 100 * v >= 25 * n,
            "small": lambda n, v: 10 <= n < 30,
            "under the reliability size": lambda n, v: 5 <= n < 9,
            "between the bounds": lambda n, v: 30 <= n <= 50,
            "masked": lambda n, v: 1 <= n < 5,
        }
        for nom, vrai in classes.items():
            self.assertEqual(sum(1 for n, v in par.values() if vrai(n, v)), 1, (nom, par))

    def test_the_witnesses_do_not_depend_on_the_load_day(self):
        self.assertTrue(backlog(base.demo().construire(INSTANT)))
        self.assertEqual(backlog(base.demo().construire(base.INSTANT_A), base.INSTANT_A), backlog(base.demo().construire(INSTANT)))


class Defauts(unittest.TestCase):
    def test_done_defects_with_and_without_a_team_each_closed_quarter(self):
        defauts = [t for t in base.demo().construire(INSTANT) if t["type"] == base.jeu.TYPE_DEFAUT and t["resolu"]]
        for k in (0, 1, 2):
            du_trimestre = [t for t in defauts if lecture.trimestre(t, INSTANT) == k]
            avec = [t for t in du_trimestre if t["equipe"]]
            sans = len(du_trimestre) - len(avec)
            self.assertGreaterEqual(len(avec), 5, k)
            self.assertGreaterEqual(sans, 5, k)
            self.assertGreaterEqual(100 * len(avec), 80 * len(du_trimestre), k)
            for equipe in {t["equipe"] for t in avec}:
                self.assertGreaterEqual(sum(1 for t in avec if t["equipe"] == equipe), 5, (k, equipe))


if __name__ == "__main__":
    unittest.main()
