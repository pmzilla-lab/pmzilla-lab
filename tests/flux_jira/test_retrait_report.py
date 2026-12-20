"""Rapport de flux des épics : le cycle planifié et le report n'existent plus (change mothra-cycle-preparation-removal, tâche 6.4, design D7 ;
R-20261205-02, R-20261205-07).

    bash tests/run_all.sh flux_jira

Constate l'ABSENCE de ce que retire le commit unique « retrait(epics) : calculer_report et cycle_planifie (R-20261205-07) » : `calculer_report`, `cycle_planifie`,
les compartiments du report et la lecture de confirmation qu'ils seuls appellent, la section `planned_cycle` du rapport, leurs clés de message ; et la PRÉSENCE de ce qui
reste (de l'idée à Ready, les passages en Epic Review, les épics par colonne, l'âge, les épics par statut). Le commit doit être une source complète : il ne dépend pas de la
tâche 6.3. Rouge attendu avant la tâche 6.4. Données inventées ; aucune base, aucune connexion.
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from aide_epics import contexte, epic, periode  # noqa: E402
from aide_espace import fj  # noqa: E402

NOMS_RETIRES = ("calculer_report", "cycle_planifie", "COMPARTIMENTS_REPORT", "confirmation_a")
CLES_DE_MESSAGE_RETIREES = (
    "epics_sec_report", "epics_no_cycle_label", "epics_c_planifies", "epics_c_dans_le_cycle", "epics_c_reportes", "epics_c_report_provisoire", "epics_c_rejetes",
    "epics_c_planifies_tard", "epics_c_replanifies_avant_demarrage", "epics_c_decalage_declare_reporte", "epics_c_decalage_declare_non_reporte",
    "epics_c_reporte_sans_decalage_declare", "epics_c_confirmation_pris", "epics_c_confirmation_non_pris", "epics_c_confirmation_sans", "epics_c_non_planifies",
    "epics_c_non_planifies_rejetes")
CLES_QUI_RESTENT = ("epics_sec_ready", "epics_sec_passages", "epics_sec_columns", "epics_sec_age", "epics_sec_status", "epics_no_review_label",
                    "epics_c_atteints", "epics_c_p50", "epics_c_p85", "epics_c_sans_entree", "epics_c_repartition_1", "epics_c_en_cours",
                    "epics_c_plus_vieux_que_reference")


class LeCyclePlanifieEtLeReportSontRetires(unittest.TestCase):
    def test_aucune_fonction_du_report_ne_reste(self):
        for nom in NOMS_RETIRES:
            self.assertFalse(hasattr(fj, nom), nom)

    def test_la_source_ne_nomme_plus_la_section_planned_cycle(self):
        source = (ICI.parents[1] / "tools" / "flux_jira.py").read_text(encoding="utf-8")
        for motif in ("planned_cycle", "calculer_report", "cycle_planifie", "no_cycle_label"):
            self.assertFalse(motif in source, motif)

    def test_le_rapport_n_a_plus_de_section_du_cycle_planifie_et_garde_les_autres(self):
        epics = [epic(a_historique=True) for _ in range(6)]
        r = fj.construire_rapport_epics(epics, epics, contexte(), True, "colonne", "serie", dt.date(2026, 7, 1))
        self.assertFalse("planned_cycle" in r["sections"])
        self.assertEqual(set(r["sections"]), {"idea_to_ready", "epic_review_passages", "epics_per_column", "age"})

    def test_le_rapport_reduit_garde_ses_comptes_par_statut_sans_section_de_cycle(self):
        epics = [epic(a_historique=True) for _ in range(6)]
        r = fj.construire_rapport_epics(epics, epics, contexte(), False, "colonne", "serie", dt.date(2026, 7, 1))
        self.assertEqual(set(r["sections"]), {"idea_to_ready", "epic_review_passages", "epics_per_column", "age", "epics_per_status"})

    def test_le_rapport_lit_un_epic_a_periode_de_domaine_sans_section_de_cycle(self):
        e = epic(periodes=[periode("pilot_domain", "2026-02-20")], a_historique=True)
        r = fj.construire_rapport_epics([e], [e], contexte(), True, "colonne", "serie", dt.date(2026, 7, 1))
        self.assertFalse("planned_cycle" in r["sections"])

    def test_les_cles_de_message_du_report_sont_retirees_dans_les_deux_langues_et_les_autres_restent(self):
        from flux_jira_messages import CATALOGS
        for langue, catalogue in CATALOGS.items():
            for cle in CLES_DE_MESSAGE_RETIREES:
                self.assertFalse(cle in catalogue, f"{cle} {langue}")
            for cle in CLES_QUI_RESTENT:
                self.assertTrue(cle in catalogue, f"{cle} {langue}")

    def test_le_libelle_du_report_ne_figure_plus_dans_la_table_des_libelles(self):
        for cle in ("planifies", "dans_le_cycle", "reportes", "report_provisoire", "rejetes", "planifies_tard", "replanifies_avant_demarrage",
                    "decalage_declare_reporte", "decalage_declare_non_reporte", "reporte_sans_decalage_declare", "confirmation.pris",
                    "confirmation.non_pris", "confirmation.sans", "non_planifies", "non_planifies_rejetes"):
            self.assertFalse(cle in fj.LIBELLES_EPICS, cle)
        for cle in ("atteints", "p50", "p85", "sans_entree", "repartition.1", "en_cours", "plus_vieux_que_reference"):
            self.assertTrue(cle in fj.LIBELLES_EPICS, cle)


if __name__ == "__main__":
    unittest.main()
