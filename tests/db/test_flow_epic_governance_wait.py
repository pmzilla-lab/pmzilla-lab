"""La fonction des séjours et la vue de l'attente de gouvernance des epics contre une base jetable (conviction 2, tranche 0, tâche 3.1 ; conceptions D3, D5, D6, D21 et D22).

    bash tools/ci_local.sh run --index db        (la CI locale démarre sa propre base jetable ; le dbtest de l'auteur passe les mêmes modules)

La lecture statique de la migration est dans tests/flow_views/test_vue_gouvernance_migration_statique.py. Ici, sur la base jetable migrée (toutes les migrations du dépôt) :
  - flow.status_stays rend les séjours d'un ticket dans un ensemble de statuts : un séjour va de l'entrée dans un statut de l'ensemble à la sortie vers un statut hors de
    l'ensemble ; une transition vers le même statut ne le coupe pas ; chaque retour ajoute un séjour ; le statut tenu de la création à la première transition est un séjour ;
    un séjour sans sortie n'a pas de fin ; l'ordre des tableaux reçus n'importe pas ;
  - la vue ne calcule aucun point d'engagement sans date de validation, ni sans exactement une colonne d'engagement des epics (D3) ;
  - la vue compte, par trimestre du point d'engagement, les epics à séjour de gouvernance (epics_n), ceux qui n'en ont aucun (skipped_governance_n) et ceux dont l'historique
    est tronqué (truncated_history_n, jugés avant les séjours, jamais dans les autres comptes ; D5) ; la somme des séjours par epic, les retours, les transitions vers le même
    statut et le séjour initial d'un epic créé dans un statut de gouvernance entrent dans la médiane et le P85 ;
  - le masquage : une partie de la relation sous le seuil masque aussi une autre partie (règle a1n, D6) ; une statistique est nulle quand epics_n est masqué ;
  - les droits (D22) : le rôle des vues de Mothra lit la vue, exécute flow.d2_a1n et flow.status_stays, et ne reçoit rien d'autre ; aucun autre rôle ne lit la vue.
Données inventées : statuts, colonnes et clés de la lettre S ; aucune équipe. Remplace : rien. Retrait : permanent tant que la vue existe.
"""
import re
import unittest
from datetime import datetime, timedelta, timezone

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402

VUE = "flow.v_epic_governance_wait"
COLONNES = ["period", "epics_n", "skipped_governance_n", "truncated_history_n", "median_days", "p85_days", "median_share_pct", "p85_share_pct"]
ROLES = ("pmzilla_flow", "pmzilla_flow_ro", "pmzilla_quality", "pmzilla_quality_ro", "pmzilla_quality_views", "pmzilla_knowledge", "pmzilla_knowledge_ro",
         "pmzilla_cases", "pmzilla_cases_ro", "pmzilla_mothra")
AUTRES_FONCTIONS_MOTHRA = {"mask_count", "mask_count_zero", "fuite_serie", "closed_quarter_starts", "d2_a1n", "propager_bornes"}
PRIVILEGES_TABLE = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")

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

    def lire(self, c, role="pmzilla_flow_views"):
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
    def test_les_colonnes_sont_exactement_celles_de_d6(self):
        c = self.conn()
        colonnes = [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'flow' AND table_name = 'v_epic_governance_wait' "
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
        # Trois comptés et trois sans séjour : le reste masqué est de six sur deux cellules, la règle a1n publie les six tronqués (avec zéro et zéro elle les masquerait).
        self.jeu(c, [(3, 3, 6), (0, 0, 0), (0, 0, 0)])
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["truncated_history_n"], 6)
        self.assertIsNone(courant["pooled_year"]["epics_n"])                         # trois epics comptés : sous le seuil, masqué

    def test_un_epic_cree_a_la_limite_n_est_pas_tronque(self):
        c = self.conn()
        self.referentiel(c)
        # Trois sans séjour et trois tronqués : avec zéro et zéro, la règle a1n masquerait aussi les six comptés ; ici le reste masqué est de six sur deux cellules.
        self.jeu(c, [(0, 3, 3), (0, 0, 0), (0, 0, 0)])
        debut = datetime.combine(self.debuts_de_trimestre(c)[0], datetime.min.time(), tzinfo=timezone.utc)
        t = debut + 5 * JOUR
        for i in range(6):          # créés à la plus ancienne transition de la base : complets, un séjour de trois jours chacun
            self.epic(c, f"S-0-l{i}", ANCRE, [(t - 20 * JOUR, INI, GOV1), (t - 17 * JOUR, GOV1, INI), (t, INI, ENG)])
        c.commit()
        courant = {ligne[0]: dict(zip(COLONNES, ligne)) for ligne in self.lire(c)}
        self.assertEqual(courant["pooled_year"]["epics_n"], 6)
        self.assertIsNone(courant["pooled_year"]["truncated_history_n"])             # trois tronqués : sous le seuil, masqué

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

    def test_une_partie_de_la_relation_sous_le_seuil_masque_aussi_une_autre_partie_et_les_statistiques(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c, [(6, 5, 3), (6, 5, 5), (6, 5, 5)])
        lignes = [dict(zip(COLONNES, ligne)) for ligne in self.lire(c)]
        courant = [ligne for ligne in lignes if ligne["period"] != "pooled_year"][-1]          # le trimestre clos le plus récent : le plus grand libellé
        self.assertIsNone(courant["truncated_history_n"])
        self.assertTrue(courant["epics_n"] is None or courant["skipped_governance_n"] is None, "une autre partie de la relation est masquée avec elle")
        if courant["epics_n"] is None:
            for stat in ("median_days", "p85_days", "median_share_pct", "p85_share_pct"):
                self.assertIsNone(courant[stat], stat)

    def test_aucune_cellule_ne_porte_un_statut_une_cle_ou_un_nom(self):
        c = self.conn()
        self.referentiel(c)
        self.jeu(c)
        for ligne in self.lire(c):
            for cellule in ligne:
                self.assertNotRegex(str(cellule), r"S-ini|S-gouv|S-milieu|S-engage|S-col|S-\d")


class LesDroits(AvecBase):
    def test_le_role_des_vues_lit_la_vue_et_aucun_autre_role_n_a_de_droit(self):
        c = self.conn()
        c.commit()
        self.assertTrue(self.essaie(c, "pmzilla_flow_views", f"SELECT * FROM {VUE}"))
        self.assertTrue(self.essaie(c, "pmzilla_mothra_views", f"SELECT * FROM {VUE}"))
        for role in ROLES:
            self.assertFalse(self.essaie(c, role, f"SELECT * FROM {VUE}"), role)

    def test_le_role_des_vues_de_mothra_lit_la_vue_execute_les_deux_fonctions_et_ne_recoit_rien_d_autre(self):
        """D22, R-20261124-58 D1 (a) : SELECT seul sur la vue ; EXECUTE sur flow.d2_a1n et flow.status_stays ; aucune table de flow, aucune table du référentiel ; aucune fonction
        de flow de plus que celles qu'il avait ; PUBLIC n'a EXECUTE sur aucune des deux fonctions."""
        c = self.conn()
        c.commit()
        role = "pmzilla_mothra_views"
        accordes = {p for p in PRIVILEGES_TABLE if c.execute("SELECT has_table_privilege(%s, 'flow.v_epic_governance_wait', %s)", (role, p)).fetchone()[0]}
        self.assertEqual(accordes, {"SELECT"})
        for fonction in ("flow.d2_a1n", "flow.status_stays"):
            self.assertTrue(c.execute("SELECT has_function_privilege(%s, to_regproc(%s), 'EXECUTE')", (role, fonction)).fetchone()[0], fonction)
            self.assertFalse(c.execute("SELECT EXISTS (SELECT 1 FROM pg_proc p, aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a "
                                       "WHERE p.oid = to_regproc(%s) AND a.grantee = 0 AND a.privilege_type = 'EXECUTE')", (fonction,)).fetchone()[0], f"PUBLIC : {fonction}")
        executables = {r[0] for r in c.execute("SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                                               "WHERE n.nspname = 'flow' AND has_function_privilege(%s, p.oid, 'EXECUTE')", (role,))}
        self.assertEqual(executables, AUTRES_FONCTIONS_MOTHRA | {"status_stays"})
        tables = [r[0] for r in c.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                                          "WHERE n.nspname = 'flow' AND c.relkind IN ('r', 'p', 'f') AND has_table_privilege(%s, c.oid, 'SELECT')", (role,))]
        self.assertEqual(tables, [])
        for table in ("ref_dw_statuses", "ref_dw_columns", "ref_state"):
            self.assertFalse(self.essaie(c, role, f"SELECT * FROM flow.{table}"), table)

    def test_la_fonction_des_sejours_est_executable_par_le_role_des_vues_de_flow_et_par_aucun_autre(self):
        c = self.conn()
        c.commit()
        appel = "SELECT * FROM flow.status_stays(now(), NULL, ARRAY[]::timestamptz[], ARRAY[]::text[], ARRAY[]::text[])"
        self.assertTrue(self.essaie(c, "pmzilla_flow_views", appel))
        self.assertTrue(self.essaie(c, "pmzilla_mothra_views", appel))
        for role in ROLES:
            self.assertFalse(self.essaie(c, role, appel), role)


if __name__ == "__main__":
    unittest.main()
