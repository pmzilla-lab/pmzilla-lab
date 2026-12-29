"""Change mothra-slice-2, tâches 26.1 et 65.1 : les deux vues de la tranche 2 sur base jetable (données inventées, rôle des vues).
Colonnes supposées par le testeur : v_team_backlog_age (team, kind, quarter_start, items, age_mean_days, age_median_days, items_over_year,
share_percent) ; v_team_unplanned_share (team, quarter_start, done, unplanned, share_percent, coverage_percent ; team nulle sur la ligne du produit).
Lancé par le dbtest (gestes.sh dbtest), jamais sur la vraie base.
"""
import unittest

import test_db as base          # noqa: E402,F401
import test_flow_slice1_views as s1  # noqa: E402

AGE = "flow.v_team_backlog_age"
NP = "flow.v_team_unplanned_share"
COLS_AGE = "team, kind, quarter_start, items, age_mean_days, age_median_days, items_over_year, share_percent"
COLS_NP = "team, quarter_start, done, unplanned, share_percent, coverage_percent"


class AvecBase(unittest.TestCase):
    def setUp(self):
        s1.AvecBase.setUp(self)
        c = self.conn()                     # le référentiel est vide après les migrations : sans type non planifié, aucun défaut n'est lu
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_unplanned_types (type, kind) VALUES ('Bug', 'defect')")
        c.execute("RESET ROLE")
        c.commit()

    _supprimer = s1.AvecBase._supprimer
    conn = s1.AvecBase.conn
    essaie = s1.AvecBase.essaie
    equipes = s1.AvecBase.equipes
    ticket = s1.AvecBase.ticket
    lignes = s1.AvecBase.lignes
    quarter = s1.AvecBase.quarter

    def ouvert(self, c, cle, n, decalage=-3, type_="Story", jours=10, equipe=1):
        """n éléments créés 'jours' jours avant le 40e jour du trimestre décalé, jamais engagés ni finis."""
        for i in range(n):
            self.ticket(c, f"{cle}-{i}", equipe, decalage=decalage, type_=type_, jours=jours, categorie="To Do", resolu=False)

    def age(self, c, equipe="Alpha", kind="backlog"):
        return {l[2]: l for l in self.lignes(c, AGE, COLS_AGE) if l[0] == equipe and l[1] == kind}

    def test_portfolio_item_on_its_own_row_and_item_open_over_a_year(self):
        c = self.conn()
        self.equipes(c)
        self.ouvert(c, "S", 24, decalage=-3, jours=10)
        self.ouvert(c, "V", 6, decalage=-3, jours=500)
        self.ouvert(c, "P", 7, decalage=-3, type_="Epic")
        t = self.quarter(c, -3)
        self.assertEqual((self.age(c)[t][3], self.age(c)[t][6]), (30, 6))
        self.assertEqual(self.age(c, kind="portfolio")[t][3], 7)

    def assert_no_team_row(self, c, quarter):
        """Every team cell of the quarter is hidden: the view gives no team row for it, only the product row (Argus, 563d82c51)."""
        rows = [l for l in self.lignes(c, NP, COLS_NP) if l[1] == quarter]
        self.assertEqual([l for l in rows if l[0] is not None], [])
        self.assertEqual(len(rows), 1, rows)
        return rows[0]

    def teams_with(self, figures):
        """figures: (planned, unplanned) per team, the first one is Alpha (team 1). Returns the connection and the quarter."""
        c = self.conn()
        self.equipes(c)
        c.execute("SET ROLE pmzilla_flow")
        ids = [1] + [c.execute("INSERT INTO flow.teams (name) VALUES (%s) RETURNING id", (f"Team {i}",)).fetchone()[0] for i in range(1, len(figures))]
        c.execute("RESET ROLE")
        for team, (planned, unplanned) in zip(ids, figures):
            for i in range(planned):
                self.ticket(c, f"S{team}-{i}", team)
            for i in range(unplanned):
                self.ticket(c, f"B{team}-{i}", team, type_="Bug")
        return c, self.quarter(c, -3)

    def test_done_remainder_equal_to_the_minimums_of_the_blocked_share_view(self):
        c, t = self.teams_with([(10, 10), (10, 0)] + [(0, 1)] * 5)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (35, 15))

    def test_unplanned_remainder_equal_to_the_teams_with_no_planned_item(self):
        c, t = self.teams_with([(10, 10), (4, 0), (4, 0)] + [(0, 1)] * 5)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (33, 15))

    def test_team_rows_of_a_fully_hidden_quarter_would_give_the_counts_so_none_is_published(self):
        c, t = self.teams_with([(10, 0)] + [(0, 1)] * 5)
        self.assert_no_team_row(c, t)

    def test_a_quarter_with_a_shown_team_cell_keeps_every_team_row(self):
        # Two hidden teams hold planned items: with only one, the planned remainder would be its own planned count (rule of 77d47e991, invented figures).
        c, t = self.teams_with([(10, 10), (10, 1), (1, 1)] + [(0, 1)] * 4)
        rows = [l for l in self.lignes(c, NP, COLS_NP) if l[1] == t and l[0] is not None]
        self.assertEqual(len(rows), 7)
        self.assertEqual([(l[2], l[3]) for l in rows if l[0] == "Alpha"], [(20, 10)])
        self.assertEqual([tuple(l[2:5]) for l in rows if l[0] != "Alpha"], [(None, None, None)] * 6)     # a hidden cell is null on a published row

    def no_team_items(self, c, planned, unplanned):
        for i in range(planned):
            self.ticket(c, f"NS-{i}", None)
        for i in range(unplanned):
            self.ticket(c, f"NB-{i}", None, type_="Bug")

    def test_a_single_hidden_team_is_not_covered_by_the_items_without_a_team(self):
        """Argus review of ce7429179, example A: the product minus the shown team and the planned items pins the hidden team to 4 unplanned items (invented figures)."""
        c, t = self.teams_with([(5, 4), (5, 5)])
        self.no_team_items(c, 1, 3)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (23, 12))

    def test_a_single_hidden_team_leaves_no_row_that_would_reveal_a_shown_team(self):
        """Argus review of ce7429179, example B: the presence of the rows says one team is shown, which pins the other one (invented figures)."""
        c, t = self.teams_with([(4, 4), (5, 5)])
        self.no_team_items(c, 3, 1)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (22, 10))

    def test_a_team_with_no_planned_item_does_not_hide_the_planned_count_of_another(self):
        """Argus review of 77d47e991: the zero of the team with no planned item is readable, so the planned remainder pins the other hidden team to 4 (invented figures)."""
        c, t = self.teams_with([(5, 5), (0, 1), (4, 1)])
        self.no_team_items(c, 4, 3)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (23, 10))

    def assert_two_worlds_reading(self, c, quarter):
        """The one reading both worlds of the Argus review of 70a9f7458 must give: Alpha shown, the three other teams hidden."""
        rows = [l for l in self.lignes(c, NP, COLS_NP) if l[1] == quarter]
        read = {l[0]: (l[2], l[3], None if l[4] is None else float(l[4]), l[5]) for l in rows}
        hidden = (None, None, None, None)
        self.assertEqual(len(rows), 5, rows)
        self.assertEqual(read, {None: (36, 15, 41.7, None), "Alpha": (20, 10, 50.0, None), "Team 1": hidden, "Team 2": hidden, "Team 3": hidden})

    def test_done_cap_of_hidden_terms_ignored_when_a_hidden_team_shows_five_planned_items(self):
        """Argus review of 70a9f7458, the example: team C has 2 planned and 2 unplanned items, nothing without a team (invented figures)."""
        c, t = self.teams_with([(10, 10), (9, 2), (0, 1), (2, 2)])
        self.assert_two_worlds_reading(c, t)

    def test_done_cap_variant_with_items_without_a_team_reads_like_the_example(self):
        """Same published product, team C has (1, 1) and the items without a team are (1, 1): it must read like the example (invented figures)."""
        c, t = self.teams_with([(10, 10), (9, 2), (0, 1), (1, 1)])
        self.no_team_items(c, 1, 1)
        self.assert_two_worlds_reading(c, t)

    def test_small_backlog_masked(self):
        c = self.conn()
        self.equipes(c)
        self.ouvert(c, "M", 4)
        ligne = self.age(c)[self.quarter(c, -3)]
        self.assertEqual(ligne[3:], (None, None, None, None, None))

    def test_item_committed_during_the_quarter(self):
        c = self.conn()
        self.equipes(c)
        self.ouvert(c, "R", 6, decalage=-6)
        for i in range(6):                      # résolus au trimestre -3 : ouverts à la fin du trimestre -6, plus à celle du -3
            self.ticket(c, f"D-{i}", 1, decalage=-3, jours=120)
        par = self.age(c)
        self.assertEqual(par[self.quarter(c, -6)][3], 12)
        fin = par.get(self.quarter(c, -3))
        self.assertTrue(fin is None or fin[3] != 12, fin)

    def test_started_stories_are_not_backlog(self):
        """R-1117: the backlog is the open items before the commitment point (mothra-hypotheses, backlog requirement); a story past it is not.
        The commitment flag marks the commitment segment alone, so the later segments carry none (invented statuses and figures)."""
        c = self.conn()
        self.equipes(c)
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_flow_statuses (status, segment, is_committed, is_ready_queue) VALUES "
                  "('To Do', 'todo', false, false), ('Specification', 'definition', false, false), ('Ready', 'ready', true, true), "
                  "('In Progress', 'implementation', false, false), ('Review', 'review_verification', false, false), "
                  "('Acceptance', 'acceptance', false, false)")
        c.execute("RESET ROLE")
        for prefix, status, n in (("T", "To Do", 10), ("D", "Specification", 6), ("R", "Ready", 5), ("I", "In Progress", 8),
                                  ("V", "Review", 7), ("A", "Acceptance", 6)):
            self.ouvert(c, prefix, n)
            c.execute("SET ROLE pmzilla_flow")
            c.execute("UPDATE flow.issues SET status = %s WHERE key LIKE %s", (status, prefix + "-%"))
            c.execute("RESET ROLE")
        t = self.quarter(c, -3)
        for view in (AGE, "flow_app.v_team_backlog_age"):
            items = [l[3] for l in self.lignes(c, view, COLS_AGE) if l[:3] == ("Alpha", "backlog", t)]
            self.assertEqual(items, [16], view)       # 10 To Do and 6 in definition; nothing from the commitment point on

    def test_share_over_a_year_masked_while_the_count_is_shown(self):
        c = self.conn()
        self.equipes(c)
        self.ouvert(c, "S", 26, jours=10)
        self.ouvert(c, "V", 4, jours=500)        # 4 éléments de plus d'un an : part sous le plancher
        ligne = self.age(c)[self.quarter(c, -3)]
        self.assertEqual((ligne[3], ligne[6], ligne[7]), (30, None, None))
        self.assertEqual((ligne[4], ligne[5]), (None, None))      # âges masqués avec la part

    def ligne_backlog_apres(self, recents, vieux):
        c = self.conn()
        self.equipes(c)
        self.ouvert(c, "S", recents, jours=10)
        self.ouvert(c, "V", vieux, jours=500)
        return self.age(c)[self.quarter(c, -3)]

    def test_rest_of_the_backlog_under_the_threshold(self):
        ligne = self.ligne_backlog_apres(3, 27)
        self.assertEqual((ligne[3], ligne[6], ligne[7]), (30, None, None))

    def test_no_item_over_a_year(self):
        ligne = self.ligne_backlog_apres(30, 0)
        self.assertEqual((ligne[3], ligne[6], ligne[7]), (30, None, None))

    def test_every_done_item_unplanned(self):
        c = self.conn()
        self.equipes(c)
        for i in range(60):
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        t = self.quarter(c, -3)
        self.assert_no_team_row(c, t)

    def test_every_done_defect_carrying_a_team(self):
        c = self.conn()
        self.equipes(c)
        for i in range(80):
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        t = self.quarter(c, -3)
        produit = [l for l in self.lignes(c, NP, COLS_NP) if l[1] == t and l[0] is None][0]
        self.assertIsNone(produit[5])

    def test_team_share_masked_when_one_part_is_under_the_floor(self):
        c = self.conn()
        self.equipes(c)
        for i in range(20):
            self.ticket(c, f"S-{i}", 1)
        for i in range(4):                       # 4 non planifiés sur 24 : le compte et la part sont masqués, le total reste
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        t = self.quarter(c, -3)
        self.assert_no_team_row(c, t)

    def croiser(self, planifies, non_planifies):
        """Argus 1cae7b2a6 : terminés moins blocked_n (stories et tâches terminées) ne redonne pas un compte non planifié masqué."""
        c = self.conn()
        self.equipes(c)
        for i in range(planifies):
            self.ticket(c, f"S-{i}", 1)
        for i in range(non_planifies):
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        t = self.quarter(c, -3)
        self.assert_no_team_row(c, t)

    def test_no_difference_with_the_blocked_share_view_unplanned_under_the_floor(self):
        self.croiser(20, 4)

    def test_no_difference_with_the_blocked_share_view_no_unplanned_item(self):
        self.croiser(20, 0)

    def test_no_difference_with_the_blocked_share_view_planned_under_the_floor(self):
        self.croiser(3, 20)

    def test_every_team_count_masked_when_the_remainder_equals_the_number_of_hidden_teams(self):
        """Argus review of ba34f1297: ten teams with one done item each and a remainder of ten would be known exactly (invented figures)."""
        c = self.conn()
        self.equipes(c)                          # Alpha is team 1: the large one
        c.execute("SET ROLE pmzilla_flow")
        ids = [c.execute("INSERT INTO flow.teams (name) VALUES (%s) RETURNING id", (f"Team {i}",)).fetchone()[0] for i in range(10)]
        c.execute("RESET ROLE")
        for i in range(10):
            self.ticket(c, f"S-{i}", 1)
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        for i, team in enumerate(ids):           # five teams with one story, five with one defect, nothing without a team
            self.ticket(c, f"T-{i}", team, type_="Story" if i < 5 else "Bug")
        t = self.quarter(c, -3)
        product = self.assert_no_team_row(c, t)
        self.assertEqual((product[2], product[3]), (30, 15))

    def test_defect_with_team_without_team_and_coverage(self):
        c = self.conn()
        self.equipes(c)
        for i in range(60):
            self.ticket(c, f"B-{i}", 1, type_="Bug")
        for i in range(5):                      # au moins 5 éléments planifiés : aucune des deux parts n'est sous le plancher
            self.ticket(c, f"S-{i}", 1)
        for i in range(20):
            self.ticket(c, f"N-{i}", None, type_="Bug", parent="S-PARENT")
        t = self.quarter(c, -3)
        lignes = [l for l in self.lignes(c, NP, COLS_NP) if l[1] == t]
        alpha = [l for l in lignes if l[0] == "Alpha"][0]
        produit = [l for l in lignes if l[0] is None][0]
        self.assertEqual((alpha[2], alpha[3]), (65, 60))
        self.assertEqual(float(produit[5]), 75.0)
        self.assertEqual([l for l in lignes if l[0] not in (None, "Alpha")], [])


if __name__ == "__main__":
    unittest.main()
