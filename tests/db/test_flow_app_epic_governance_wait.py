"""La fonction des séjours et la vue de l'attente de gouvernance des epics de l'application (flow_app), contre une base jetable (conviction 2, tranche 0, tâche 3.1 ;
conceptions D3, D5, D6, D21 et D22 ; change masking-optional, conception D9 : les calculs de la vue de flow, retirée, sont joués sur flow_app, sans masquage).

    bash tools/dbtest.sh db

  - flow.status_stays rend les séjours d'un ticket dans un ensemble de statuts (entrée, sortie, retours, statut identique, séjour initial, séjour sans fin) ;
  - la vue ne calcule aucun point d'engagement sans date de validation, ni sans exactement une colonne d'engagement des epics (D3) ;
  - la vue compte, par trimestre du point d'engagement, les epics à séjour de gouvernance, sans séjour et à l'historique tronqué (D5), et la médiane et le P85.
Les droits sont dans test_flow_app_views.py et test_matrice_droits.py. Données inventées : statuts, colonnes et clés de la lettre S ; aucune équipe.
Retrait : permanent tant que la vue existe.
"""
import re
import unittest
from datetime import datetime, timedelta, timezone

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402

VUE = "flow_app.v_epic_governance_wait"
COLONNES = ["period", "epics_n", "skipped_governance_n", "truncated_history_n", "median_days", "p85_days", "median_share_pct", "p85_share_pct"]
ROLE_APP = "pmzilla_mothra_views"

# Statuts et colonnes inventés. Colonne A (départ) : un statut de départ, un statut de gouvernance ; colonne B : un statut du milieu, un statut de gouvernance ;
# colonne C (engagement des epics) : un statut d'engagement. Le statut de départ d'un historique complet est dans la première colonne (position la plus petite).
INI, GOV1, MID, GOV2, ENG = "S-ini", "S-gouv-1", "S-milieu", "S-gouv-2", "S-engage"
JOUR = timedelta(days=1)
# R-20261126-19 : la limite de l'historique est la plus ancienne transition de la base ; l'ancre est un epic sans engagement (hors de tout compte) qui la fixe, et les epics
# tronqués sont créés avant elle. Aucune durée d'un an : un epic tronqué n'est jamais déduit de son statut de départ.
ANCRE = datetime(2000, 1, 2, tzinfo=timezone.utc)
NON_FAIT = "S-rejet"             # une résolution inventée « non faite » ; la comparaison ne tient compte ni de la casse ni des blancs autour


class AvecBase(unittest.TestCase):
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie

    def referentiel(self, c, valide=True, engagement=True):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_dw_columns (name, position, is_start, is_review_passed, is_ready, is_active, is_epic_commitment) VALUES "
                  "('S-col-a', 1, true, false, false, true, false), ('S-col-b', 2, false, false, false, true, false), "
                  "('S-col-c', 3, false, false, false, true, %s)", (engagement,))
        c.execute("INSERT INTO flow.ref_dw_statuses (status, column_name, is_governance) VALUES (%s, 'S-col-a', false), (%s, 'S-col-a', true), (%s, 'S-col-b', false), "
                  "(%s, 'S-col-b', true), (%s, 'S-col-c', false)", (INI, GOV1, MID, GOV2, ENG))
        c.execute("INSERT INTO flow.ref_state (id, mapping_validated_on) VALUES (1, %s)", (datetime.now(timezone.utc).date() if valide else None,))
        c.execute("RESET ROLE")

    def debuts_de_trimestre(self, c) -> list:
        """Les débuts des trois derniers trimestres clos (flow.closed_quarter_starts), du plus récent au plus ancien : la fenêtre de la vue."""
        return [r[0] for r in c.execute("SELECT q FROM unnest(flow.closed_quarter_starts(now())) WITH ORDINALITY AS t(q, n) ORDER BY n")]

    def non_faites(self, c, resolutions):
        """La liste des résolutions « non faites » du référentiel, écrite sous le rôle d'import (le chargeur la copie depuis les réglages de flux)."""
        c.execute("SET ROLE pmzilla_flow")
        for resolution in resolutions:
            c.execute("INSERT INTO flow.ref_not_done_resolutions (resolution) VALUES (%s)", (resolution,))
        c.execute("RESET ROLE")
        c.commit()

    def epic(self, c, cle, cree, pas, resolution=None):
        """Un epic : créé à `cree`, final dans le statut d'engagement ; `pas` : (instant, départ, arrivée) ; `resolution` : un epic résolu avec cette résolution."""
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, resolved_at, resolution) "
                  "VALUES (%s, 'SYN', 'Epic', %s, 'In Progress', %s, %s, %s, %s)",
                  (cle, ENG, cree, cree, pas[-1][0] if resolution is not None else None, resolution))
        for instant, depart, arrivee in pas:
            c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, %s, %s)", (cle, instant, depart, arrivee))
        c.execute("RESET ROLE")

    def jeu(self, c, par_trimestre=None):
        """Par trimestre, dans l'ordre de debuts_de_trimestre : (comptés, sans séjour, tronqués). Tous les comptés ont trois jours de gouvernance, créés trente jours avant le
        point d'engagement, de trois formes : deux séjours (1 + 2 jours), une transition vers le même statut, un séjour initial dès la création."""
        par_trimestre = par_trimestre or [(6, 5, 5)] * 3
        self.epic(c, "S-ancre", ANCRE - JOUR, [(ANCRE, INI, MID)])           # fixe la limite de l'historique ; jamais engagé : hors de tout compte
        for k, (comptes, sans_sejour, tronques) in enumerate(par_trimestre):
            debut = datetime.combine(self.debuts_de_trimestre(c)[k], datetime.min.time(), tzinfo=timezone.utc)
            t = debut + 5 * JOUR
            cree = t - 30 * JOUR
            for i in range(comptes):
                cle = f"S-{k}-c{i}"
                forme = i % 3
                if forme == 0:      # deux séjours : un jour, puis deux jours
                    pas = [(t - 20 * JOUR, INI, GOV1), (t - 19 * JOUR, GOV1, INI), (t - 10 * JOUR, INI, GOV2), (t - 8 * JOUR, GOV2, INI), (t, INI, ENG)]
                elif forme == 1:    # une transition vers le même statut ne coupe pas le séjour de trois jours
                    pas = [(t - 20 * JOUR, INI, GOV1), (t - 19 * JOUR, GOV1, GOV1), (t - 17 * JOUR, GOV1, INI), (t, INI, ENG)]
                else:               # créé dans un statut de gouvernance : le séjour initial compte (D21)
                    pas = [(t - 27 * JOUR, GOV1, INI), (t, INI, ENG)]
                self.epic(c, cle, cree, pas)
            for i in range(sans_sejour):
                self.epic(c, f"S-{k}-s{i}", cree, [(t, INI, ENG)])
            for i in range(tronques):      # créé avant la plus ancienne transition de la base : historique tronqué, même quand le premier départ connu est le statut de départ
                self.epic(c, f"S-{k}-t{i}", ANCRE - 2 * JOUR, [(t - 20 * JOUR, INI, GOV1), (t - 15 * JOUR, GOV1, INI), (t - 10 * JOUR, INI, MID), (t, MID, ENG)])
        c.commit()

    def lire(self, c, role=ROLE_APP):
        c.commit()
        c.execute(f"SET ROLE {role}")
        try:
            return c.execute(f"SELECT {', '.join(COLONNES)} FROM {VUE} ORDER BY period").fetchall()
        finally:
            c.execute("RESET ROLE")


class LaFonctionDesSejours(AvecBase):
    T0 = datetime(2000, 1, 3, tzinfo=timezone.utc)

    def stays(self, c, cree, premier, pas, ensemble):
        return c.execute("SELECT entered_at, left_at, stay_days FROM flow.status_stays(%s::timestamptz, %s::text, %s::timestamptz[], %s::text[], %s::text[]) ORDER BY entered_at",
                         (cree, premier, [p[0] for p in pas], [p[1] for p in pas], ensemble)).fetchall()

    def test_un_sejour_va_de_l_entree_a_la_sortie_vers_un_statut_hors_de_l_ensemble(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, INI, [(t + 2 * JOUR, GOV1), (t + 5 * JOUR, INI)], [GOV1, GOV2])
        self.assertEqual(lignes, [(t + 2 * JOUR, t + 5 * JOUR, 3.0)])

    def test_deux_statuts_de_gouvernance_qui_se_suivent_font_un_seul_sejour(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, INI, [(t + 1 * JOUR, GOV1), (t + 3 * JOUR, GOV2), (t + 4 * JOUR, INI)], [GOV1, GOV2])
        self.assertEqual(lignes, [(t + 1 * JOUR, t + 4 * JOUR, 3.0)])

    def test_une_transition_vers_le_meme_statut_ne_coupe_pas_le_sejour(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, INI, [(t + 1 * JOUR, GOV1), (t + 2 * JOUR, GOV1), (t + 4 * JOUR, INI)], [GOV1])
        self.assertEqual(lignes, [(t + 1 * JOUR, t + 4 * JOUR, 3.0)])

    def test_chaque_retour_ajoute_un_sejour(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, INI, [(t + 1 * JOUR, GOV1), (t + 2 * JOUR, INI), (t + 5 * JOUR, GOV1), (t + 7 * JOUR, INI)], [GOV1])
        self.assertEqual(lignes, [(t + 1 * JOUR, t + 2 * JOUR, 1.0), (t + 5 * JOUR, t + 7 * JOUR, 2.0)])

    def test_le_statut_tenu_de_la_creation_a_la_premiere_transition_est_un_sejour(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, GOV1, [(t + 3 * JOUR, INI)], [GOV1])
        self.assertEqual(lignes, [(t, t + 3 * JOUR, 3.0)])

    def test_un_sejour_sans_sortie_n_a_pas_de_fin_et_pas_de_duree(self):
        c = self.conn()
        t = self.T0
        lignes = self.stays(c, t, INI, [(t + 1 * JOUR, GOV1)], [GOV1])
        self.assertEqual(lignes, [(t + 1 * JOUR, None, None)])

    def test_l_ordre_des_tableaux_recus_n_importe_pas_et_un_ensemble_vide_ne_donne_aucun_sejour(self):
        c = self.conn()
        t = self.T0
        desordre = [(t + 4 * JOUR, INI), (t + 1 * JOUR, GOV1)]
        self.assertEqual(self.stays(c, t, INI, desordre, [GOV1]), [(t + 1 * JOUR, t + 4 * JOUR, 3.0)])
        self.assertEqual(self.stays(c, t, INI, desordre, []), [])
        self.assertEqual(self.stays(c, t, None, [], [GOV1]), [])

    def test_aucun_statut_n_est_connu_de_la_fonction_et_son_corps_ne_lit_aucune_table(self):
        c = self.conn()
        corps = c.execute("SELECT prosrc FROM pg_catalog.pg_proc WHERE oid = to_regproc('flow.status_stays')").fetchone()[0]
        self.assertEqual(re.findall(r"'[^']*'", corps), [])
        self.assertFalse(re.search(r"\b(flow|quality|public)\.\w+", corps))


class LaVue(AvecBase):
    def test_le_role_des_vues_de_flow_ne_lit_pas_la_vue_et_les_deux_roles_executent_la_fonction_des_sejours(self):
        c = self.conn()
        c.commit()
        self.assertFalse(self.essaie(c, "pmzilla_flow_views", f"SELECT * FROM {VUE}"))
        appel = "SELECT * FROM flow.status_stays(now(), NULL, ARRAY[]::timestamptz[], ARRAY[]::text[], ARRAY[]::text[])"
        for role in ("pmzilla_flow_views", ROLE_APP):
            self.assertTrue(self.essaie(c, role, appel), role)
        for role in ("pmzilla_flow", "pmzilla_flow_ro", "pmzilla_quality_views", "pmzilla_mothra"):
            self.assertFalse(self.essaie(c, role, appel), role)

    def test_les_colonnes_sont_exactement_celles_de_d6(self):
        c = self.conn()
        colonnes = [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'flow_app' AND table_name = 'v_epic_governance_wait' "
                                            "ORDER BY ordinal_position")]
        self.assertEqual(colonnes, COLONNES)

    def test_sans_date_de_validation_aucun_point_d_engagement_n_est_calcule(self):
        c = self.conn()
        self.referentiel(c, valide=False)
        self.jeu(c)
        self.assertEqual(self.lire(c), [])

    def test_sans_colonne_d_engagement_aucun_point_d_engagement_n_est_calcule(self):
        c = self.conn()
        self.referentiel(c, engagement=False)
        self.jeu(c)
        self.assertEqual(self.lire(c), [])

    def test_sans_referentiel_aucune_ligne(self):
        c = self.conn()
        self.assertEqual(self.lire(c), [])

    def test_les_trois_comptes_les_sommes_par_epic_et_l_annee_groupee(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        lignes = self.lire(c)
        self.assertEqual(len(lignes), 4)                                       # trois trimestres clos et l'année groupée
        periodes = [ligne[0] for ligne in lignes]
        self.assertIn("pooled_year", periodes)
        for ligne in lignes:
            ligne = dict(zip(COLONNES, ligne))
            if ligne["period"] == "pooled_year":
                self.assertEqual((ligne["epics_n"], ligne["skipped_governance_n"], ligne["truncated_history_n"]), (18, 15, 15))
            else:
                self.assertRegex(ligne["period"], r"^\d{4}-Q[1-4]$")
                self.assertEqual((ligne["epics_n"], ligne["skipped_governance_n"], ligne["truncated_history_n"]), (6, 5, 5))
            for stat in ("median_days", "p85_days"):
                self.assertAlmostEqual(float(ligne[stat]), 3.0, places=6, msg=ligne["period"])        # 1 + 2, 3 et 3 jours : la somme des séjours de chaque epic
            for stat in ("median_share_pct", "p85_share_pct"):
                self.assertAlmostEqual(float(ligne[stat]), 10.0, places=6, msg=ligne["period"])       # trois jours sur les trente de la création au point d'engagement

    def test_le_trimestre_est_celui_du_point_d_engagement_et_les_epics_sans_engagement_ne_comptent_pas(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        for i in range(8):           # créés dans un statut de gouvernance, jamais engagés : aucun point d'engagement, hors de tout compte
            self.epic(c, f"S-0-n{i}", debut - 40 * JOUR, [(debut + 2 * JOUR, GOV1, INI)])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["epics_n"], 18)

    def test_un_epic_qui_saute_la_colonne_d_engagement_a_son_point_d_engagement_dans_la_colonne_posterieure_et_est_compte(self):
        """D4 : le point d'engagement est la première entrée dans la colonne d'engagement ou dans toute colonne postérieure dans l'ordre de position."""
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_dw_columns (name, position, is_start, is_review_passed, is_ready, is_active, is_epic_commitment) "
                  "VALUES ('S-col-d', 4, false, false, false, true, false)")
        c.execute("INSERT INTO flow.ref_dw_statuses (status, column_name, is_governance) VALUES ('S-apres', 'S-col-d', false)")
        c.execute("RESET ROLE")
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        t = debut + 5 * JOUR
        for i in range(6):          # un séjour de trois jours, puis directement dans la colonne D : la colonne d'engagement est sautée
            self.epic(c, f"S-0-j{i}", t - 30 * JOUR, [(t - 20 * JOUR, INI, GOV1), (t - 17 * JOUR, GOV1, INI), (t, INI, "S-apres")])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["epics_n"], 24)
        debut_q = self.debuts_de_trimestre(c)[0]
        self.assertEqual(courant[f"{debut_q.year}-Q{(debut_q.month - 1) // 3 + 1}"]["epics_n"], 12)

    def test_un_sejour_de_gouvernance_qui_chevauche_le_point_d_engagement_est_coupe_a_ce_point_et_sa_part_d_avant_est_comptee(self):
        """R-20261126-32 (3) : un statut de gouvernance peut se trouver dans la colonne d'engagement ; le séjour commencé avant le point et fini après compte jusqu'au point."""
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_dw_statuses (status, column_name, is_governance) VALUES ('S-gouv-c', 'S-col-c', true)")
        c.execute("RESET ROLE")
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        t = debut + 5 * JOUR
        for i in range(6):          # vingt jours de gouvernance avant le point d'engagement (entrée dans S-gouv-c), le séjour continue quatre jours après
            self.epic(c, f"S-0-o{i}", t - 30 * JOUR, [(t - 20 * JOUR, INI, GOV1), (t, GOV1, "S-gouv-c"), (t + 4 * JOUR, "S-gouv-c", INI)])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["epics_n"], 24)
        self.assertAlmostEqual(float(courant["pooled_year"]["p85_days"]), 20.0, places=6)        # 18 epics à trois jours, 6 à vingt jours : le P85 est dans les vingt jours

    def test_un_epic_sans_transition_cree_avant_le_debut_de_l_historique_n_entre_dans_aucun_compte(self):
        """R-20261126-32 (2), R-20261126-33, premier cas : la règle de la date le classe tronqué, mais sans engagement connu il n'a ni trimestre ni ligne."""
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        for i in range(8):
            self.epic(c, f"S-0-y{i}", ANCRE - 2 * JOUR, [])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        for ligne in courant.values():
            self.assertEqual((ligne["epics_n"], ligne["skipped_governance_n"], ligne["truncated_history_n"]),
                             (18, 15, 15) if ligne["period"] == "pooled_year" else (6, 5, 5))

    def test_un_epic_sans_transition_cree_apres_le_debut_de_l_historique_n_est_jamais_engage_et_reste_hors_de_la_population(self):
        """R-20261126-32 (2), second cas : créé après la plus ancienne transition de la base, sans transition, il n'entre dans aucun compte."""
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        for i in range(8):
            self.epic(c, f"S-0-z{i}", debut + 2 * JOUR, [])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual((courant["pooled_year"]["epics_n"], courant["pooled_year"]["skipped_governance_n"], courant["pooled_year"]["truncated_history_n"]), (18, 15, 15))

    def test_un_epic_est_tronque_quand_sa_creation_precede_la_plus_ancienne_transition_de_la_base_pas_selon_son_statut_de_depart(self):
        """R-20261126-19 : les epics tronqués du jeu partent du statut de la première colonne ; seule leur création, avant la limite, les tronque."""
        c = self.conn()
        self.referentiel(c)
        self.jeu(c, [(3, 3, 6), (0, 0, 0), (0, 0, 0)])
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["truncated_history_n"], 6)
        self.assertEqual(courant["pooled_year"]["epics_n"], 3)                        # flow_app : aucun masquage

    def test_un_epic_cree_a_la_limite_n_est_pas_tronque(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c, [(0, 3, 3), (0, 0, 0), (0, 0, 0)])
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        t = debut + 5 * JOUR
        for i in range(6):          # créés à la plus ancienne transition de la base : complets, un séjour de trois jours chacun
            self.epic(c, f"S-0-l{i}", ANCRE, [(t - 20 * JOUR, INI, GOV1), (t - 17 * JOUR, GOV1, INI), (t, INI, ENG)])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["epics_n"], 6)
        self.assertEqual(courant["pooled_year"]["truncated_history_n"], 3)            # flow_app : aucun masquage

    def test_un_epic_resolu_non_fait_est_ecarte_de_la_vue_par_la_table_du_referentiel(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        t = debut + 5 * JOUR
        for i in range(6):          # six epics de plus, résolus avec la résolution inventée (blancs et casse autres que dans la table)
            self.epic(c, f"S-0-x{i}", t - 30 * JOUR, [(t - 20 * JOUR, INI, GOV1), (t - 17 * JOUR, GOV1, INI), (t, INI, ENG)], resolution="  S-REJET ")
        c.commit()
        avant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(avant["pooled_year"]["epics_n"], 24)                       # liste vide : aucun epic n'est écarté
        self.non_faites(c, [NON_FAIT])
        apres = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(apres["pooled_year"]["epics_n"], 18)

    def test_aucune_cellule_ne_porte_un_statut_une_cle_ou_un_nom(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        for ligne in self.lire(c):
            for cellule in ligne:
                self.assertNotRegex(str(cellule), r"S-ini|S-gouv|S-milieu|S-engage|S-col|S-\d")


if __name__ == "__main__":
    unittest.main()
